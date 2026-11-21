# 08 – Testnachweis

Zuordnung von Sicherheitsanforderungen zu automatisierten Tests. Ausführung:

```powershell
cd services\shop-api;     ..\..\.venv\Scripts\python -m pytest -q   # 36 Tests
cd ..\sentiment-service;  ..\..\.venv\Scripts\python -m pytest -q   # 5 Tests
```

| Anforderung | Bedrohung | Test | Datei |
|---|---|---|---|
| Gültige Tokens werden akzeptiert | – | `test_valid_token` | `shop-api/tests/test_jwt.py` |
| Falsche Signatur / Audience / Issuer / abgelaufen → 401 | S1 | `test_invalid_tokens_rejected` (4 Fälle) | `test_jwt.py` |
| Algorithm Confusion (HS256) abgewehrt | S1 | `test_algorithm_confusion_hs256_with_public_key_rejected` | `test_jwt.py` |
| Überlange Tokens abgewiesen | D2 | `test_oversized_token_rejected` | `test_jwt.py` |
| MFA-Erkennung (`amr`/`acr`) | S3 | `test_mfa_detection` | `test_jwt.py` |
| Ohne Login keine Bewertung | S1 | `test_unauthenticated_cannot_review` | `test_api.py` |
| Admin ohne MFA abgewiesen | S3 | `test_admin_without_mfa_is_rejected` | `test_api.py` |
| Mass Assignment abgewiesen | T2 | `test_mass_assignment_rejected` | `test_api.py` |
| Nur verifizierte Käufer | T1 | `test_only_verified_buyers_can_review` | `test_api.py` |
| XSS entfernt, PII geschwärzt, keine internen Felder öffentlich | I8, I2, I1 | `test_review_published_and_sanitized` | `test_api.py` |
| Ein Review je Produkt | T1 | `test_duplicate_review_conflict` | `test_api.py` |
| Fail-safe bei Sentiment-Ausfall | D3 | `test_sentiment_outage_fails_safe` | `test_api.py` |
| Copy&Paste-Kampagne → Moderation | T1 | `test_copy_paste_campaign_goes_to_moderation` | `test_api.py` |
| Moderation nur mit MFA, Audit-Kette intakt | S3, R1 | `test_moderation_requires_mfa_and_is_audited` | `test_api.py` |
| Manipulation des Audit-Logs erkannt | T5 | `test_audit_tampering_detected` | `test_api.py` |
| Kunde hat keinen Backoffice-Zugriff | E1 | `test_customer_cannot_access_backoffice` | `test_api.py` |
| Analyst sieht nur Aggregate | I1 | `test_analyst_sees_only_aggregates` | `test_api.py` |
| DSGVO Auskunft & Löschung | Art. 15/17 | `test_gdpr_export_and_erase` | `test_api.py` |
| Security-Header gesetzt | A05 | `test_security_headers_present` | `test_api.py` |
| Unplausible Sentiment-Antwort verworfen | LLM05 | `test_sentiment_client_rejects_implausible_response` | `test_api.py` |
| Pseudonym schlüsselabhängig, nicht umkehrbar | I1 | `test_pseudonym_is_keyed_and_stable` | `test_units.py` |
| HTML/Script-Entfernung | I8 | `test_sanitize_removes_html_and_scripts` | `test_units.py` |
| PII-Schwärzung (E-Mail, Telefon, IBAN) | I2 | `test_redact_pii` | `test_units.py` |
| Fraud-Heuristik erkennt Muster / keine Fehlalarme bei normalem Review | T1 | `test_assess_flags_suspicious_patterns`, `test_assess_normal_review_is_clean`, `test_jaccard_detects_copy_paste` | `test_units.py` |
| Lösch-Job: nur abgelaufene Bestellungen gelöscht | Art. 5 (1) e, 17 | `test_purges_only_expired_orders` | `test_retention.py` |
| Lösch-Job: Hash-Kette nach Audit-Löschung prüfbar (Anker) | T5, R1 | `test_audit_purge_keeps_chain_verifiable`, `test_full_audit_purge_continues_from_anchor` | `test_retention.py` |
| Lösch-Job: gebrochene Kette → keine Löschung (fail secure) | T5 | `test_tampered_chain_blocks_purge` | `test_retention.py` |
| Wiedereingefügter Alt-Eintrag erkannt | T5 | `test_reinserted_old_entry_is_detected` | `test_retention.py` |
| Probelauf löscht nichts | – | `test_dry_run_deletes_nothing` | `test_retention.py` |
| Frist unter gesetzlicher Untergrenze abgewiesen | § 257 HGB | `test_retention_below_legal_minimum_is_rejected` | `test_retention.py` |
| Service-Token erforderlich | S4 | `test_requires_token` | `sentiment-service/tests/test_sentiment.py` |
| Eingabegrenzen Sentiment | D2 | `test_input_limits` | `test_sentiment.py` |
| Prompt-Injection-Ausgabe verworfen | LLM01/05 | `test_llm_prompt_injection_output_is_rejected` | `test_sentiment.py` |

## Ergänzende Prüfungen (CI)

| Prüfung | Werkzeug | Abdeckung |
|---|---|---|
| Statische Code-Analyse | Bandit, Semgrep (OWASP Top 10) | Python-Code |
| Abhängigkeiten | pip-audit, Dependabot | requirements*.txt |
| Secrets im Repo | gitleaks | gesamte Git-Historie |
| Dockerfiles / Compose / Terraform | Hadolint, Trivy config, `terraform validate` | `infra/`, Dockerfiles |
| Container-Images | Trivy (HIGH/CRITICAL), SBOM CycloneDX | gebaute Images |

## Manuelle Prüfungen (empfohlen)

- TLS-Konfiguration: `testssl.sh https://localhost` – Erwartung: nur TLS 1.2/1.3, keine schwachen Cipher
- Header: securityheaders.com bzw. `curl -I` – HSTS, CSP, X-Frame-Options vorhanden
- DAST: OWASP ZAP Baseline gegen `https://localhost/api/v1`
- Rate-Limit: > 10 POST/min → HTTP 429
- Admin-Konsole: `https://localhost/auth/admin/` → 404

