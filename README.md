# Loop Technologies

Loop is a configurable workspace platform for organizations across industries. Its shared core provides tenant workspaces, flexible records, work items, schedules, communication, reporting, and team access. Healthcare-specific patients, appointments, follow-ups, and medication schedules are an optional vertical. The API scopes tenant data to the signed-in user's organization membership.

## Technology stack

- Backend: Python 3.12+, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL, Redis, Celery.
- Frontend: React, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, React Hook Form and Zod.
- Operations: Docker Compose, GitHub Actions and GHCR.

## Repository structure

- `backend/app`: API, core configuration, domain modules, workers and tests.
- `backend/alembic`: append-only database migrations.
- `frontend/src`: application, pages, components and API client.
- `docs`: architecture, security, backup and deployment guidance.
- `.github/workflows`: CI, Docker build and GHCR publishing.

CI is configured to publish production images as `ghcr.io/raadtech2026-usame/loop-api` and `ghcr.io/raadtech2026-usame/loop-web`, tagged with the commit SHA and `latest`.

## Current implementation

The backend includes FastAPI, SQLAlchemy, Alembic, PostgreSQL, Redis, Celery, tenant-aware services, authentication, patient and appointment workflows, reminder delivery, WhatsApp webhook handling, pluggable SMS providers, reports and subscription records. The React/TypeScript frontend is connected to the available authentication, organization, patient, scheduling, notification and provider APIs.

This workspace is still under development. Payment processing, production email delivery, organization-specific provider verification, and a verified production deployment are not configured. Do not treat the current app as a healthcare compliance certification.

## Local development

1. Copy `.env.example` to `.env`, replace all `CHANGE_ME` values, and use a URL-safe database password (hex is suitable for PostgreSQL URLs).
2. Confirm the optional local ports `18000` (API) and `15173` (frontend) are unused. Change `LOOP_TECH_API_PORT` or `LOOP_TECH_WEB_PORT` in `.env` if either is occupied.
3. Validate and start only the isolated project with `docker compose -p loop-technologies -f docker-compose.yml -f docker-compose.dev.yml config` and then `docker compose -p loop-technologies -f docker-compose.yml -f docker-compose.dev.yml up --build -d`.
4. Apply migrations with `docker compose -p loop-technologies -f docker-compose.yml -f docker-compose.dev.yml exec backend alembic upgrade head`.
5. Open the frontend at `http://localhost:15173`, API docs at `http://localhost:18000/docs` (non-production only), liveness at `http://localhost:18000/health/live`, and readiness at `http://localhost:18000/health/ready` (unless you changed the port variables).

Useful local commands:

```powershell
docker compose -p loop-technologies -f docker-compose.yml -f docker-compose.dev.yml ps
docker compose -p loop-technologies -f docker-compose.yml -f docker-compose.dev.yml logs -f backend celery_worker celery_beat
docker compose -p loop-technologies -f docker-compose.yml -f docker-compose.dev.yml stop
docker compose -p loop-technologies -f docker-compose.yml -f docker-compose.dev.yml down
```

`down` keeps named database volumes. Do not add `-v` unless intentionally deleting local database contents.

The local SMS default is `mock`; it does not deliver real messages. Production SMS coverage to Somalia (+252), sender ID approval, pricing and regulatory requirements must be confirmed with the chosen provider.

The current PostgreSQL database and role defaults still use legacy identifiers to avoid silently pointing an existing persistent volume at a different database. See [architecture compatibility notes](docs/architecture/overview.md) before changing database, browser-storage, Celery, or provider template identifiers.

## Checks

Backend: `cd backend` then `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=./pytest-run-temp` on Windows, or `pytest -q` in a configured Linux environment. Lint and format with `ruff check app` and `ruff format --check app`; type-check with `mypy app`.

Frontend: `cd frontend`, install pinned dependencies with `npm ci`, then run `npm test`, `npm run lint`, `npm run typecheck` and `npm run build`.

## Documentation

- [Architecture and phase status](docs/architecture/overview.md)
- [Security and privacy](docs/security/overview.md)
- [Hostinger VPS and Coolify deployment](docs/deployment/coolify.md)
- [Backup and restore](docs/deployment/backup-restore.md)

Production setup and deployment remain operator tasks and must be verified against the actual VPS, domain, secrets and Coolify project before claiming production readiness.
