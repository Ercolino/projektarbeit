# 02 – Bedrohungsmodell (STRIDE)

## 2.1 Schutzbedarf

| Schutzgut | Vertraulichkeit | Integrität | Verfügbarkeit | Begründung |
|---|---|---|---|---|
| Identitätsdaten (IdP) | **hoch** | hoch | normal | Personenbezogen, Passwort-Hashes/OTP-Secrets |
| Bewertungen | normal | **hoch** | normal | Öffentlich, aber Manipulation schädigt Kunden/Händler (UWG) |
| Pseudonymisierungsschlüssel | **sehr hoch** | hoch | hoch | Schlüssel zur Re-Identifikation aller Daten |
| Sentiment-/Analyseergebnisse | normal | **hoch** | normal | Grundlage für Geschäftsentscheidungen |
| Audit-Log | normal | **sehr hoch** | normal | Nachweisführung, Rechenschaftspflicht (Art. 5 Abs. 2 DSGVO) |
| Shop-Verfügbarkeit | – | – | **hoch** | Umsatz, Reputation |

## 2.2 Angreifermodell

| Angreifer | Motivation | Fähigkeiten |
|---|---|---|
| A1 Externer anonymer Angreifer | Datendiebstahl, Defacement | Automatisierte Scanner, bekannte Exploits |
| A2 Review-Manipulator / Konkurrent | Produkte auf-/abwerten | Viele Accounts, Bots, Copy&Paste-Kampagnen |
| A3 Böswilliger Kunde | Fremde Daten einsehen, Rechte erweitern | Gültiger Account, manipulierte Requests |
| A4 Innentäter (Moderator/Admin) | Missbrauch von Rechten, Spuren verwischen | Privilegierter Zugang |
| A5 Supply-Chain-Angreifer | Code-Ausführung über Abhängigkeiten/Modelle | Kompromittierte Pakete, Modelle, Images |

## 2.3 Risikobewertung

Eintrittswahrscheinlichkeit (W) und Schadenshöhe (S) jeweils 1 (gering) – 3 (hoch); **Risiko = W × S**
(1–2 gering, 3–4 mittel, 6–9 hoch). Bewertet wird das Risiko **vor** Maßnahmen, das Restrisiko danach.

## 2.4 STRIDE-Analyse

### S – Spoofing (Identitätsvortäuschung)

| ID | Bedrohung | Element | W×S | Maßnahme | Umsetzung | Rest |
|---|---|---|---|---|---|---|
| S1 | Gefälschtes JWT (z. B. `alg=none`, HS256 mit Public Key) | Shop-API | 3×3=9 | Nur asymmetrische Algorithmen, Signatur über JWKS, Pflicht-Claims | `security.py`, `config.py` | gering |
| S2 | Credential Stuffing / Brute Force | Keycloak | 3×3=9 | Brute-Force-Sperre, Passwortrichtlinie (12+ Zeichen), Rate-Limit `/auth` | `realm-shop.json`, `nginx.conf` | gering |
| S3 | Übernahme privilegierter Konten | Keycloak | 2×3=6 | TOTP-Pflicht für admin/moderator, MFA-Prüfung in API | `require_roles(mfa=True)` | gering |
| S4 | Aufruf des Sentiment-Service durch Dritte | Sentiment | 2×2=4 | Internes Netz + Service-Token (konstante Vergleichszeit) | `sentiment-service/app/main.py` | gering |
| S5 | Token-Diebstahl (Auth-Code-Interception) | Browser | 2×3=6 | Authorization Code + PKCE S256, kein Implicit/ROPC-Flow | `realm-shop.json` | gering |

### T – Tampering (Manipulation)

| ID | Bedrohung | Element | W×S | Maßnahme | Umsetzung | Rest |
|---|---|---|---|---|---|---|
| T1 | Fake-/Bot-Reviews | Bewertungen | 3×3=9 | Nur verifizierte Käufer, 1 Review je Produkt, Fraud-Heuristik, Moderation | `reviews.py`, `fraud.py` | **mittel** |
| T2 | Mass Assignment (`status=published`) | Shop-API | 2×3=6 | Strikte Schemas (`extra="forbid"`) | `schemas.py` | gering |
| T3 | SQL-Injection | Shop-DB | 2×3=6 | ORM mit gebundenen Parametern, keine String-Konkatenation | SQLAlchemy | gering |
| T4 | Data Poisoning des Modells | Sentiment | 2×2=4 | Nur moderierte Daten für Training, Herkunft dokumentiert | [05](05-ki-sicherheit.md) | mittel |
| T5 | Manipulation des Audit-Logs | Audit-Log | 2×3=6 | SHA-256-Hash-Kette, Prüf-Endpunkt, Export ins SIEM | `audit.py` | gering |
| T6 | Kompromittierte Abhängigkeit / Modell | Build | 2×3=6 | Gepinnte Versionen, pip-audit, Trivy, SBOM, Modell-Revision gepinnt, nur safetensors | CI, `backends.py` | mittel |

### R – Repudiation (Abstreitbarkeit)

| ID | Bedrohung | W×S | Maßnahme | Umsetzung | Rest |
|---|---|---|---|---|---|
| R1 | Moderator bestreitet Löschung/Freigabe | 2×2=4 | Audit-Eintrag mit Akteur, Begründung (Pflichtfeld), Zeitstempel | `backoffice.py` | gering |
| R2 | Admin-Aktionen im IdP nicht nachvollziehbar | 2×2=4 | Keycloak Admin-Events + Login-Events | `realm-shop.json` | gering |

### I – Information Disclosure (Informationspreisgabe)

| ID | Bedrohung | Element | W×S | Maßnahme | Umsetzung | Rest |
|---|---|---|---|---|---|---|
| I1 | Re-Identifikation von Bewertenden | Reviews | 2×3=6 | HMAC-Pseudonym, öffentliche API ohne Pseudonym/Fraud-Daten | `privacy.py`, `ReviewPublic` | gering |
| I2 | PII Dritter in Freitext (E-Mail, Telefon, IBAN) | Reviews | 3×2=6 | Automatische Schwärzung vor Speicherung und Analyse | `redact_pii()` | mittel (Namen nicht erkannt) |
| I3 | BOLA – fremde Bestellungen lesen | Shop-API | 2×3=6 | Abfragen immer auf eigenes Pseudonym gefiltert | `shop.py`, `privacy.py` | gering |
| I4 | Fehlermeldungen mit Stacktraces | Shop-API | 2×2=4 | Generischer Exception-Handler, keine Eingabe-Reflexion | `main.py` | gering |
| I5 | Abhören des Datenverkehrs | Netz | 2×3=6 | TLS extern; Cloud: TLS zur DB (verify-full) | `nginx.conf`, Terraform | gering |
| I6 | Secrets im Repository | Repo | 2×3=6 | `.gitignore`, gitleaks in CI, Secrets nur in Key Vault/Docker-Secrets | CI | gering |
| I7 | Abfluss an externen LLM-Anbieter | Sentiment | 2×3=6 | Standard: lokales Backend; bei LLM nur PII-bereinigter Text, AVV, EU-Region | [05](05-ki-sicherheit.md) | mittel |
| I8 | Stored XSS über Bewertungstext | Frontend | 3×3=9 | HTML-Entfernung (nh3), CSP, `nosniff`; Frontend kodiert Ausgaben | `sanitize_text()`, `nginx.conf` | gering |

### D – Denial of Service

| ID | Bedrohung | W×S | Maßnahme | Umsetzung | Rest |
|---|---|---|---|---|---|
| D1 | Request-Flut | 3×2=6 | Rate-Limits je IP (allgemein, Login, Schreibzugriffe), Verbindungslimit | `nginx.conf` | mittel (verteilte Angriffe → WAF/CDN) |
| D2 | Große Payloads / lange Texte | 2×2=4 | 64 KB Body-Limit, Feldlängen, Token max. 8 KB | `nginx.conf`, `schemas.py`, `security.py` | gering |
| D3 | Ausfall Sentiment-Service blockiert Shop | 2×2=4 | Timeout 5 s, Fail-safe → Moderation | `sentiment_client.py` | gering |
| D4 | Teure Paginierung | 2×1=2 | `limit` max. 100/200 | Router | gering |
| D5 | Kostenexplosion LLM-API | 2×2=4 | `max_tokens`, Timeout, Text gekürzt | `backends.py` | gering |

### E – Elevation of Privilege (Rechteausweitung)

| ID | Bedrohung | W×S | Maßnahme | Umsetzung | Rest |
|---|---|---|---|---|---|
| E1 | Kunde ruft Moderations-/Admin-Endpunkte auf | 2×3=6 | RBAC je Endpunkt, Default: Ablehnung | `require_roles()` | gering |
| E2 | Moderator moderiert eigene Review | 2×2=4 | Selbstmoderation verboten | `backoffice.py` | gering |
| E3 | Container-Ausbruch | 1×3=3 | Non-root, `cap_drop: ALL`, `read_only`, `no-new-privileges` | `docker-compose.yml`, Dockerfiles | gering |
| E4 | Laterale Bewegung nach Kompromittierung | 2×3=6 | Netzsegmentierung, Sentiment ohne DB-/Internetzugang, Managed Identity mit minimalen Rechten | Compose-Netze, Terraform | gering |
| E5 | Zugriff auf IdP-Admin-Konsole | 2×3=6 | Lokal: nur 127.0.0.1; Gateway sperrt `/auth/*` außer Realm-Endpunkten | `docker-compose.yml`, `nginx.conf` | **mittel (Cloud)** |
| E6 | Prompt Injection steuert LLM-Ausgabe | 2×2=4 | Keine Tools, Allow-List-Ausgabe, Plausibilitätsprüfung doppelt | `backends.py`, `sentiment_client.py` | gering |

## 2.5 Zusammenfassung

| | hoch (6–9) | mittel (3–4) | gering (1–2) |
|---|---|---|---|
| vor Maßnahmen | 20 | 11 | 1 |
| Restrisiko | 0 | 7 | 25 |

Die verbleibenden mittleren Risiken (T1, T4, T6, I2, I7, D1, E5) werden in
[07 – Restrisiken](07-restrisiken-ausblick.md) behandelt.


