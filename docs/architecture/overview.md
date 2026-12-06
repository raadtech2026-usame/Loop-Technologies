# Loop architecture and migration notes

## Product and system shape

Loop is a configurable workspace platform for organizations across industries. Its shared core provides organization profiles, flexible records, work items, schedules, communication, reporting, and team access. Healthcare features are a separately enabled vertical. It uses a modular monolith: FastAPI routes call backend module services, SQLAlchemy models and Alembic persist tenant-scoped data in PostgreSQL, Redis backs Celery workers and Beat, and the React/Vite frontend calls versioned REST APIs under `/api/v1`.

Tenant identity comes from authenticated membership. Client-supplied organization IDs do not grant data access. Reminder and outbox state are persisted in PostgreSQL so workers can recover work after restarts.

## Module boundaries

- `backend/app/modules/auth` and `organizations`: identity, sessions, memberships, roles, organization settings.
- `workspace`: industry-neutral records and work items with tenant-defined record types and JSON attributes.
- `patients`, `appointments`, `followups`, `medications`, `reminders`: healthcare vertical modules, enabled only for healthcare workspaces in the interface.
- `notifications`, `whatsapp`, `sms`: outbox delivery, provider integrations, callbacks, webhook processing.
- `reports`, `subscriptions`, `admin`, `audit`: metrics, billing foundation, platform operations, audit events.
- `frontend/src/app`, `layouts`, `pages`, `services`: routing, session state, responsive shell, screens, API client.

## Compatibility identifiers retained

These identifiers are technical or connected to data/provider state. They are not current public product branding; do not rename them as a cosmetic sweep.

- PostgreSQL database/user defaults named `medirecall` remain in `.env.example`, Compose, backend development settings, and Alembic fallback configuration. Alembic's `env.py` replaces the fallback URL with configured settings. Existing volumes need inventory and backup before any DB/role rename; `POSTGRES_DB` only initializes a new data directory.
- The Python distribution metadata name `medirecall-backend` remains separate from the Python import package (`app`). Docker installs that distribution by name. It is retained until an explicit packaging migration verifies there are no external consumers. Existing `*.egg-info` directories are generated, ignored artifacts and must not be committed.
- Celery's app label `medirecall`, browser localStorage keys `medirecall_*`, and runtime global `MEDIRECALL_CONFIG` are internal compatibility identifiers. Changing browser storage keys can sign out users; runtime config producers and consumers must change together.
- WhatsApp template identifiers prefixed `medirecall_` represent external Meta-approved template names. Keep them until Loop replacements have been approved and a controlled provider switch is ready.
- The default SMS sender label `MediRecall` requires provider/carrier approval before changing for real deliveries.
- The seed default email `superadmin@medirecall.local` identifies an existing seeded account. Changing it can create another administrator if seeding is rerun.
- The initial Alembic migration's description mentions the old product name, but its revision ID and schema identifiers do not. Treat applied migration files as immutable history.

## Verification checkpoint — 2026-12-04

- Backend branding/config check: 27 tests passed; Ruff lint, Ruff formatting, and mypy passed. One Starlette deprecation warning remains in notification validation.
- Frontend: `npm ci`, TypeScript check, 3 tests, and Vite production build passed. ESLint passed with two React Fast Refresh warnings.
- Compose: production and development `docker compose -p loop-technologies config --quiet` both passed. Production exposes no host ports; local development binds only localhost ports 18000 and 15173. Backend, PostgreSQL, Redis, Celery worker and Beat health checks are configured; the frontend image has its own health check.
- Image resolution: the checked-in template and Compose defaults use the official Loop GHCR names. The existing ignored local `.env` overrides production images with old placeholder image references; that file was not opened or changed. Update only the image variables through the appropriate local/Coolify configuration before production use.
- Docker: Docker Engine inventory and image inspection were denied to this execution account (`npipe:////./pipe/docker_engine`). No Loop containers were started by this task, and no RAAD resources were changed. Image build status cannot be verified here.
- Git: `origin` matches `https://github.com/raadtech2026-usame/Loop-Technologies.git`, branch is `main`, and Git identity is configured. The local branch has no commits. `git ls-remote` could not reach github.com:443, so remote contents, push, and GitHub Actions status could not be verified. The ignored local `.env` was not read or modified.
## Delivery rules

Provider network calls run outside API database transactions through background workers. WhatsApp callbacks are signature-checked and persisted before asynchronous processing. Provider tokens are encrypted at rest. Logs must not contain patient message bodies or credentials.

Migrations are append-only after deployment. For schema changes, create a new Alembic revision and validate upgrade behavior against a backed-up, disposable database before release.
