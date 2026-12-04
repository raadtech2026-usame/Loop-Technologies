# Security and privacy notes

Loop stores patient contact details and follow-up logistics. Treat that data as sensitive and collect only what the workflow needs. This document records the current design; it is not a compliance assessment or certification.

## Current safeguards

- Password hashing and revocable refresh sessions are implemented in the backend.
- Organization access is derived from authenticated membership and checked by module services.
- Patient and organization data are tenant-scoped; PostgreSQL row-level security migrations provide an additional database layer where enabled.
- WhatsApp and SMS credentials are encrypted at rest using `ENCRYPTION_KEY`. Keep that key outside the database and retain secure backups of it for recovery.
- WhatsApp webhooks validate `X-Hub-Signature-256` with the Meta app secret and deduplicate accepted events.
- SMS status callbacks require `SMS_WEBHOOK_SECRET`.
- API request logs use structured request context. Do not add message text, access tokens, app secrets or patient details to log fields.

## Before production

1. Set unique strong `SECRET_KEY`, `ENCRYPTION_KEY`, database credentials, Meta app secrets and provider secrets in Coolify's secret storage.
2. Set `ENVIRONMENT=production`, `DEBUG=false`, the real frontend origin and restrictive CORS origins.
3. Confirm tenant isolation and authorization tests against PostgreSQL, including RLS behavior for application and worker connections.
4. Configure HTTPS, rate limits, database backups, key backup/rotation procedures and access controls for operators.
5. Review retention, deletion, consent, breach response and jurisdiction-specific requirements with qualified counsel and security reviewers.
6. Confirm all WhatsApp templates are approved and all SMS destinations and senders are authorized before enabling live delivery.

Production startup rejects the development `SECRET_KEY`, an invalid Fernet key, local-only database/Redis hostnames, non-HTTPS frontend origins, and wildcard/non-HTTPS CORS origins. Use `Fernet.generate_key().decode()` to create `ENCRYPTION_KEY`. Do not put generated values in GitHub Actions YAML or commit a production `.env` file.

Avoid placing real patient data in development or support tickets. Provider errors returned to users should be reviewed for accidental disclosure before release.
