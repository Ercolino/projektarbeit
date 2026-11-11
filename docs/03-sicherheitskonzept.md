# 03 – Sicherheitskonzept

## 3.1 Sicherheitsprinzipien

| Prinzip | Umsetzung im Projekt |
|---|---|
| Defense in Depth | Gateway-Limits + Schema-Validierung + Sanitizing + CSP; Netz + Token für Sentiment |
| Least Privilege | Rollenmodell, Managed Identity nur `AcrPull`/`Secrets User`, Container ohne Capabilities |
| Fail Secure | Fehlende Konfiguration → Start bricht ab; Sentiment-Ausfall → keine Veröffentlichung |
| Secure Defaults | Keine Default-Passwörter, API-Doku in Produktion deaktiviert, alle Netze `internal` |
| Separation of Duties | Moderator ≠ Autor; Analyst sieht nur Aggregate; Admin-Funktionen nur mit MFA |
| Privacy by Design | Pseudonymisierung, PII-Schwärzung, Identitätsdaten nur im IdP |

## 3.2 Authentifizierung

**Verfahren:** OpenID Connect, Authorization Code Flow mit PKCE (S256), Public Client `shop-frontend`.
Implicit Flow, Resource Owner Password Grant und Device Flow sind deaktiviert (RFC 9700).

| Anforderung | Wert | Quelle |
|---|---|---|
| Passwortlänge | 12–128 Zeichen, nicht = Benutzername/E-Mail, Historie 3 | NIST 800-63B, `realm-shop.json` |
| Passwort-Hashing | Argon2 (Keycloak) | BSI TR-02102 |
| Brute-Force-Schutz | 5 Fehlversuche → zunehmende Sperre bis 15 min | `realm-shop.json` |
| MFA | TOTP verpflichtend für `admin`, `moderator`; API prüft `amr`/`acr`-Claim | `security.py` |
| Access-Token-Lebensdauer | 5 min | `realm-shop.json` |
| Session | Idle 30 min, max. 10 h; Refresh-Token Rotation (einmalig nutzbar) | `realm-shop.json` |

**Token-Validierung in der Shop-API** (`services/shop-api/app/security.py`):

1. Längenprüfung (max. 8 KB) vor jeder Verarbeitung
2. Schlüssel aus JWKS des IdP (gecacht, 5 min)
3. Algorithmus-Allow-List: nur `RS*`/`PS*`/`ES*` – Konfiguration mit `HS*` wird beim Start abgelehnt
4. Pflicht-Claims `exp`, `iat`, `sub`, `iss`, `aud`; `aud` muss `shop-api` sein (Audience-Mapper)
5. Bei jedem Fehler: generische `401` ohne Details

**Service-zu-Service:** Shop-API → Sentiment mit 48-Zeichen-Zufallstoken im Header `X-Service-Token`,
Vergleich mit `hmac.compare_digest` (kein Timing-Leak). Ausbaustufe: mTLS über Service Mesh bzw.
Entra-Workload-Identity.

## 3.3 Autorisierung (RBAC)

| Endpunkt | anonym | customer | moderator | analyst | admin | MFA |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| `GET /products`, `GET /products/{id}/reviews` | ✔ | ✔ | ✔ | ✔ | ✔ | – |
| `POST /products` | | | | | ✔ | ✔ |
| `POST /orders`, `GET /orders/me` | | ✔ | | | | – |
| `POST /products/{id}/reviews` | | ✔ (nur Käufer) | | | | – |
| `GET /moderation/reviews` | | | ✔ | | ✔ | – |
| `POST /moderation/reviews/{id}/decision` | | | ✔ (nicht eigene) | | ✔ | ✔ |
| `GET /analytics/products/{id}/sentiment` | | | | ✔ (nur Aggregate) | ✔ | – |
| `GET /admin/audit/verify` | | | | | ✔ | ✔ |
| `GET/DELETE /me/data` | | ✔ (alle Angemeldeten) | ✔ | ✔ | ✔ | – |

Objektbezogene Autorisierung (OWASP API1 – BOLA): Bestellungen und Datenexporte werden immer
über das Pseudonym des angemeldeten Benutzers gefiltert, IDs aus der URL allein genügen nie.

## 3.4 Kryptographie

| Zweck | Verfahren | Schlüssel/Verwaltung |
|---|---|---|
| Transport extern | TLS 1.2/1.3, nur ECDHE + AEAD (AES-GCM, ChaCha20), keine Session-Tickets, HSTS 2 Jahre | Zertifikat: lokal selbstsigniert (ECDSA P-256), Cloud: verwaltet |
| Transport zur DB (Cloud) | TLS ≥ 1.2, `sslmode=verify-full` | Azure-CA |
| Token-Signatur | RS256 (Keycloak) | Schlüssel im IdP, Rotation über JWKS |
| Pseudonymisierung | HMAC-SHA-256 | `PSEUDONYM_KEY` (≥ 32 Zeichen) im Key Vault |
| Audit-Integrität | SHA-256-Hash-Kette | – |
| Passwörter | Argon2 | Keycloak |
| Ruhende Daten (Cloud) | AES-256 (Azure Storage Service Encryption) für DB, Backups, Key Vault | plattformverwaltet; Ausbaustufe: Customer-Managed Keys |
| Zufallszahlen | `secrets`-Modul (CSPRNG), Terraform `random_password` | – |

**Schlüsselrotation:** Secrets lokal mit `init_secrets.py --force`; Cloud über neue Key-Vault-Version
(Apps referenzieren `versionless_id`). Hinweis: Rotation des `PSEUDONYM_KEY` erfordert eine
Re-Pseudonymisierung (Migrationsjob) – siehe Restrisiken.

## 3.5 Anwendungssicherheit (OWASP Top 10 / API Top 10)

| Risiko | Maßnahme | Code |
|---|---|---|
| A01 / API1 Broken Access Control / BOLA | RBAC + Filter auf eigenes Pseudonym | `security.py`, Router |
| A02 Cryptographic Failures | s. 3.4 | – |
| A03 Injection / XSS | ORM-Parameter; HTML-Entfernung mit nh3; CSP | `privacy.py`, `nginx.conf` |
| A04 Insecure Design | Bedrohungsmodell, Verified Purchase, Fail-safe | [02](02-bedrohungsmodell.md) |
| A05 Security Misconfiguration | Keine API-Doku in Produktion, Security-Header, `server_tokens off` | `main.py`, `nginx.conf` |
| A06 Vulnerable Components | Gepinnte Versionen ohne bekannte CVEs, pip-audit, Trivy, Dependabot | CI |
| A07 Identification & Auth Failures | s. 3.2 | – |
| A08 Software & Data Integrity | SBOM, Image-Scan, Modell-Revision gepinnt, Audit-Hash-Kette | CI, `backends.py` |
| A09 Logging & Monitoring Failures | Strukturierte Logs, Audit-Log, Keycloak-Events, Log Analytics | [06](06-betriebskonzept.md) |
| A10 SSRF | Keine benutzergesteuerten URLs; Sentiment-URL fest konfiguriert, keine Redirects | `sentiment_client.py` |
| API3 Mass Assignment | `extra="forbid"` in allen Eingabe-Schemas | `schemas.py` |
| API4 Unrestricted Resource Consumption | Rate-Limits, Body-/Feld-/Paginierungs-Limits | `nginx.conf`, Router |

## 3.6 Netzwerksicherheit

- **Zonenmodell** (s. [01](01-architektur.md)): Edge, Anwendung, ML, Daten – Übergänge nur, wo fachlich nötig.
- **Lokal:** 5 von 6 Docker-Netzen `internal: true` (kein Routing nach außen).
- **Cloud:** NSG auf DB-Subnetz (nur 5432 aus App-Subnetz), PostgreSQL ohne öffentlichen Endpunkt,
  Key Vault mit `default_action = Deny` + Private Endpoint, Sentiment-App nur interner Ingress.
- **Gateway:** Pfad-Allow-List (`/api/`, `/auth/realms/`, `/auth/resources/`), alle anderen
  `/auth/*`-Pfade (Admin-Konsole, Metriken) → 404; nur Methoden GET/POST/DELETE/OPTIONS/HEAD.

## 3.7 Plattform- und Container-Härtung

| Maßnahme | Lokal | Cloud |
|---|---|---|
| Nicht-root-Benutzer | UID 10001/10002, nginx-unprivileged | identisch (gleiche Images) |
| Read-only Root-FS, `tmpfs` für `/tmp` | ✔ | – (Plattform) |
| `cap_drop: ALL`, `no-new-privileges` | ✔ | Plattform-Sandbox |
| Ressourcenlimits | CPU/RAM je Dienst | CPU/RAM + Autoscaling |
| Multi-Stage-Builds, schlanke Basis-Images | ✔ | ✔ |
| Healthchecks | ✔ | Liveness-/Readiness-Probes |

