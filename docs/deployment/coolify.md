# Hostinger VPS and Coolify deployment guide

This guide describes a deployment target; it does not claim that a VPS or Coolify deployment has been performed. The existing RAAD platform uses `app.raadsystems.tech` and `api.raadsystems.tech`; do not change those DNS records or use either hostname for Loop.

## Domains and routing

- Frontend: `https://loop.raadsystems.tech`
- API: `https://loop-api.raadsystems.tech`
- Meta WhatsApp Callback URL: `https://loop-api.raadsystems.tech/api/v1/webhooks/whatsapp`

Create new DNS A records for `loop.raadsystems.tech` and `loop-api.raadsystems.tech`, each pointing to `72.62.7.212`. Add AAAA records only if that VPS has working IPv6. Leave `app.raadsystems.tech` and `api.raadsystems.tech` untouched.

In Meta Developers, configure the callback URL above for the WhatsApp webhook subscription and use the value of `META_WEBHOOK_VERIFY_TOKEN` as the verification token. Subscribe to the `messages` field. Keep `META_APP_SECRET` on the API only so POST signatures can be checked.

## Coolify setup

1. Provision an Ubuntu 24.04 VPS, secure Coolify, and add only the new Loop DNS records described above. Confirm these proposed subdomains are available before creating records; existing RAAD records stay unchanged.
2. In GitHub Actions, confirm `Loop CI` passes on `main`. It publishes `ghcr.io/raadtech2026-usame/loop-api:<COMMIT_SHA>` and `ghcr.io/raadtech2026-usame/loop-web:<COMMIT_SHA>` after backend, frontend, Compose and Docker build checks pass.
3. In Coolify, create a Docker Compose application from the repository. The production Compose file pulls prebuilt GHCR images; set `LOOP_BACKEND_IMAGE` and `LOOP_FRONTEND_IMAGE` to the same commit SHA. Give Coolify read access to GHCR packages, or make the packages public if that is the intended policy. Do not store a registry PAT in the repository.
4. Configure persistent volumes for PostgreSQL (`postgres_data`) and Redis (`redis_data`). The Compose file does not publish PostgreSQL or Redis ports. Route Coolify's proxy to frontend container port 80 and API container port 8000; the optional host bindings are localhost-only.
5. Add production variables in Coolify: `ENVIRONMENT=production`, `DEBUG=false`, unique `SECRET_KEY`, valid Fernet `ENCRYPTION_KEY`, `POSTGRES_PASSWORD`, `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `FRONTEND_URL`, HTTPS `BACKEND_CORS_ORIGINS`, `API_BASE_URL`, `LOOP_BACKEND_IMAGE`, `LOOP_FRONTEND_IMAGE`, `META_APP_SECRET` and `META_WEBHOOK_VERIFY_TOKEN`. Configure tenant SMS credentials through the organization settings after confirming provider coverage. Generate a URL-safe hex PostgreSQL password so the Compose-built DSN is not broken by URL delimiters.
   Set `BACKEND_CORS_ORIGINS` to the JSON array `["https://loop.raadsystems.tech"]`. Set both image variables to the same full commit-SHA GHCR tag; do not use `latest`. Compose defaults to production and rejects unsafe application settings at startup.
6. Configure Coolify domains for the frontend and API containers. Enable HTTPS certificates with Coolify/Traefik and Let's Encrypt. Set `API_BASE_URL=https://loop-api.raadsystems.tech/api/v1` on the frontend and allow `https://loop.raadsystems.tech` in `BACKEND_CORS_ORIGINS` and `FRONTEND_URL`. Set `META_OAUTH_REDIRECT_URI=https://loop.raadsystems.tech/integrations/whatsapp/callback` if the OAuth flow is enabled.
7. Before rollout, back up PostgreSQL. Run `docker compose -p loop-technologies exec backend alembic upgrade head` as a controlled migration step; migrations are not run automatically by container startup.
8. Verify `https://loop-api.raadsystems.tech/health/live` and `/health/ready`; readiness must report the database, Redis and migrations as `ok`. Confirm `/docs` and `/api/v1/openapi.json` are unavailable, then verify login, tenant isolation, workers, Beat scheduling, notification outbox processing, HTTPS, backups and log redaction.
9. Record the deployed commit SHA and keep the prior image SHA available. For rollback, restore the previous image variables and redeploy. If the new release changed schema, restore the pre-migration backup or apply a reviewed forward fix; do not assume every migration is safely reversible.

Useful Coolify/host commands:

```sh
docker compose -p loop-technologies pull
docker compose -p loop-technologies up -d
docker compose -p loop-technologies ps
docker compose -p loop-technologies logs -f backend celery_worker celery_beat
docker compose -p loop-technologies exec backend alembic upgrade head
docker compose -p loop-technologies stop
```

Local development uses `docker-compose.dev.yml` to build the application images. Production uses GHCR image references from the CI pipeline. No production domain records or VPS changes have been made by this work.
