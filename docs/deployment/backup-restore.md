# Backup and restore

## Backup

- Take regular PostgreSQL logical backups with `pg_dump` and store them encrypted outside the VPS. Restrict access and define a retention schedule with the organization.
- Back up the `ENCRYPTION_KEY` separately in a secure secret manager. Without it, encrypted integration credentials cannot be recovered from a database backup.
- Redis is a queue/cache dependency. Keep the configured persistence volume and assess queued-task recovery; the database remains the durable source of reminder and outbox state.
- Capture a restore point before each migration and deployment.

## Restore outline

1. Provision an isolated compatible PostgreSQL instance and restore the encrypted database backup.
2. Restore the matching `ENCRYPTION_KEY` and required application secrets through Coolify, never into source control.
3. Start API and worker services against the restored database and Redis instance.
4. Check `/health/ready`, tenant-scoped read access, pending reminders and outbox processing before switching traffic.
5. Record restore time, backup age, data loss window and any recovered or failed notifications.

Test this procedure periodically in a non-production environment. Define recovery point and recovery time objectives before production use.
