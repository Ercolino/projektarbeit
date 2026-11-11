# 01 – Architektur

## 1.1 Komponenten

| Komponente | Technologie | Aufgabe | Code |
|---|---|---|---|
| Gateway | nginx (unprivileged) | TLS-Terminierung, Security-Header, Rate-Limiting, Pfad-Allow-List | `infra/gateway/nginx.conf` |
| Identity Provider | Keycloak 26 | OIDC-Login, MFA (TOTP), Rollen, Brute-Force-Schutz | `infra/keycloak/` |
| Shop-API | Python/FastAPI | Produkte, Bestellungen, Bewertungen, Moderation, Analytics, DSGVO-Endpunkte | `services/shop-api/` |
| Sentiment-Service | Python/FastAPI | Klassifikation positiv/neutral/negativ (austauschbare Backends) | `services/sentiment-service/` |
| Shop-DB | PostgreSQL | Fachdaten (pseudonymisiert) + Audit-Log | – |
| Keycloak-DB | PostgreSQL | Identitätsdaten (Name, E-Mail, Passwort-Hash, OTP-Secret) | – |

## 1.2 Datenflussdiagramm mit Vertrauensgrenzen

```mermaid
flowchart LR
    subgraph TB0[Internet - nicht vertrauenswürdig]
        U[Kunde / Browser]
        A[Angreifer / Bot]
    end
    subgraph TB1[DMZ / Edge]
        GW[Gateway<br/>TLS, WAF-Light, Rate-Limit]
    end
    subgraph TB2[Anwendungszone]
        API[Shop-API]
        KC[Keycloak]
    end
    subgraph TB3[ML-Zone - ohne Internet]
        SENT[Sentiment-Service]
    end
    subgraph TB4[Datenzone]
        DB[(Shop-DB<br/>pseudonymisiert)]
        KDB[(Keycloak-DB<br/>Identitäten)]
    end

    U -- "HTTPS (1)" --> GW
    A -. "HTTPS" .-> GW
    GW -- "/api (2)" --> API
    GW -- "/auth/realms (3)" --> KC
    API -- "JWKS (4)" --> KC
    API -- "PII-bereinigter Text + Service-Token (5)" --> SENT
    API -- "SQL (6)" --> DB
    KC -- "SQL (7)" --> KDB
```

| Nr. | Datenfluss | Daten | Schutz |
|---|---|---|---|
| 1 | Browser → Gateway | Tokens, Bewertungstexte | TLS 1.2/1.3, HSTS |
| 2 | Gateway → Shop-API | Bearer-JWT, JSON | internes Netz `backend`, Rate-Limit, max. 64 KB |
| 3 | Gateway → Keycloak | Login-Daten | nur `/auth/realms/*`, Admin-Pfade gesperrt |
| 4 | Shop-API → Keycloak | öffentliche Schlüssel | internes Netz `idp`, Cache 5 min |
| 5 | Shop-API → Sentiment | bereinigter Text | internes Netz `ml`, Service-Token, Timeout 5 s |
| 6 | Shop-API → Shop-DB | Pseudonyme, Reviews | internes Netz `data`, SCRAM-SHA-256, (Cloud: TLS verify-full) |
| 7 | Keycloak → Keycloak-DB | Identitäten | internes Netz `idp-data` |

**Kernprinzip der Datentrennung:** Identitätsdaten (Name, E-Mail) liegen **ausschließlich** im IdP.
Die Shop-Datenbank kennt nur ein HMAC-Pseudonym der Keycloak-Subject-ID.
Ein Angreifer mit Zugriff auf die Shop-DB kann Bewertungen ohne den Pseudonymisierungsschlüssel
(Key Vault) keiner Person zuordnen.

## 1.3 Ablauf „Bewertung abgeben“

```mermaid
sequenceDiagram
    participant B as Browser
    participant K as Keycloak
    participant G as Gateway
    participant S as Shop-API
    participant M as Sentiment
    participant D as Shop-DB
    B->>K: Login (Auth Code + PKCE, ggf. TOTP)
    K-->>B: Access Token (5 min, aud=shop-api)
    B->>G: POST /api/v1/products/{id}/reviews + Bearer
    G->>S: weiterleiten (Rate-Limit geprüft)
    S->>S: JWT prüfen (Signatur, iss, aud, exp), Rolle customer
    S->>D: Kauf vorhanden? (verified purchase)
    S->>S: HTML entfernen, PII schwärzen
    S->>M: Text (ohne Personenbezug)
    M-->>S: label, score
    S->>S: Plausibilitätsprüfung + Fraud-Score
    S->>D: Review speichern (published | pending) + Audit-Eintrag
    S-->>B: 201 Created
```

## 1.4 Bereitstellungsvarianten

| | Variante A: Docker Compose | Variante B: Azure (Terraform) |
|---|---|---|
| Einsatz | Entwicklung, Demo, einzelne VM | Cloud-Betrieb |
| Netztrennung | 6 Docker-Netze, 5 davon `internal` | VNet mit Subnetzen, NSG, Private Endpoints |
| Secrets | Docker-Secrets (Dateien) | Azure Key Vault + Managed Identity |
| TLS | nginx mit eigenem Zertifikat | Container-Apps-Ingress (verwaltete Zertifikate) |
| Logs | json-file, rotiert | Log Analytics (90 Tage) |
| Datenhaltung | lokale Volumes | PostgreSQL Flexible Server, privat, Backups 14 Tage |

## 1.5 Architekturentscheidungen (ADR-Kurzform)

| ID | Entscheidung | Begründung | Alternative |
|---|---|---|---|
| ADR-1 | Eigenentwicklung statt Shopsystem | Volle Kontrolle über Sicherheitsdesign, nachweisbar | Shopware/WooCommerce (Plugin-Risiko) |
| ADR-2 | Externer IdP (Keycloak, OIDC) | Bewährte Implementierung von MFA, Brute-Force-Schutz, Passwort-Hashing; Identitätsdaten getrennt | Eigene Benutzerverwaltung (fehleranfällig) |
| ADR-3 | Sentiment als separater Dienst | Isolation (ML-Bibliotheken haben große Angriffsfläche), unabhängige Skalierung, austauschbar | Bibliothek in Shop-API |
| ADR-4 | Standard-Backend lokal (Lexikon/BERT), LLM optional | Keine Datenübermittlung an Dritte, kein Prompt-Injection-Risiko im Standardfall | Externe LLM-API |
| ADR-5 | Keine echte Zahlungsabwicklung | Vermeidet PCI-DSS-Scope im Projekt | Payment-Provider-Integration |
| ADR-6 | EU-Region, Terraform | DSGVO (kein Drittlandtransfer), reproduzierbare und prüfbare Infrastruktur | Manuelles Portal-Setup |
| ADR-7 | Fail-safe-Moderation | Bei Ausfall/Unsicherheit wird nicht veröffentlicht, sondern geprüft | Fail-open (Veröffentlichung ungeprüft) |

