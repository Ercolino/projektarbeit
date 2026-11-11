---
name: infra-change
description: Sichere Änderungen an der Infrastruktur – docker-compose.yml, nginx-Gateway, Keycloak-Realm und Terraform (Azure). Enthält Härtungsvorgaben, Netzsegmentierung, Secret-Handling und Validierungsschritte.
---

# Skill: Infrastruktur ändern

## Docker Compose (`docker-compose.yml`)

Neuer Dienst – Pflichtangaben:

```yaml
  mein-dienst:
    <<: *hardening                     # read_only, cap_drop ALL, no-new-privileges, Log-Rotation
    image: <name>:<fester-tag>          # niemals latest
    tmpfs: ["/tmp:size=16m"]
    secrets: [<nur benötigte>]          # Datei-Secrets statt Umgebungsvariablen (*_FILE)
    networks: [<minimal nötige internal-Netze>]
    deploy: { resources: { limits: { cpus: "0.5", memory: 256M } } }
    healthcheck: ...
```

- Nur `gateway` darf im Netz `edge` sein und `ports` veröffentlichen (Ausnahme: Admin nur `127.0.0.1:`).
- Neue Netze mit `internal: true`.
- Neues Secret: in `scripts/init_secrets.py` erzeugen, unter `secrets:` deklarieren, `.gitignore` prüfen.

## Gateway (`infra/gateway/nginx.conf`)

- Neue öffentliche Pfade explizit als `location` freigeben; alles andere bleibt gesperrt.
- Security-Header mit `always`; CSP nicht lockern ohne Begründung.
- Rate-Limit-Zonen für neue schreibende oder teure Endpunkte.
- Keine Query-Strings/Tokens in Logs; IP bleibt gekürzt (`$ip_anon`).

## Keycloak (`infra/keycloak/realm-shop.json`)

- Neue Rolle ⇒ auch `ROLE_*` in `security.py`, Rechtematrix in `docs/03-sicherheitskonzept.md`.
- Neue Clients: Public Client nur mit PKCE S256; keine Implicit/Password-Grants; exakte Redirect-URIs.
- Privilegierte Rollen ⇒ `CONFIGURE_TOTP` als Required Action.
- Keine echten Benutzer/Passwörter im Export.

## Terraform (`infra/terraform/azure/`)

- Nur EU-Regionen (Validierung in `variables.tf` nicht entfernen).
- Neue Datendienste: `public_network_access_enabled = false`, Private Endpoint + Private-DNS-Zone.
- Secrets: `random_password` → `azurerm_key_vault_secret` → Container App über `key_vault_secret_id` + Managed Identity.
- Berechtigungen per `azurerm_role_assignment` mit kleinster passender Rolle.
- Diagnoseeinstellungen → Log Analytics.
- `tags = local.tags` setzen.

## Validierung

```powershell
.\.venv\Scripts\python -c "import yaml; yaml.safe_load(open('docker-compose.yml'))"
docker compose config -q                      # falls Docker vorhanden
cd infra\terraform\azure; terraform fmt -recursive; terraform init -backend=false; terraform validate
```

CI prüft zusätzlich Hadolint, Trivy (Config) und `terraform validate`.

## Doku

`docs/01-architektur.md` (DFD, Netz-/Variantentabelle), `docs/03-sicherheitskonzept.md` §3.6/3.7,
`docs/06-betriebskonzept.md` (Logs, Backup), README-Abschnitt Infrastruktur.

