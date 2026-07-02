# ICT2216_SecureSoftwareDevelopment_G32
Waste my time

# Docker start:
docker compose build
docker compose up

# Security logs

Each Flask service writes rotating JSON Lines security logs to its own named
Docker volume at `/var/log/security/security.jsonl`. Logs rotate at 10 MiB and
retain five backups, while the same events remain available through
`docker compose logs`.

The admin and discussion frontends also write authenticated state-changing
actions to `/var/log/security/activity.jsonl`. These audit records contain
actor IDs, action names, safe target identifiers, HTTP outcomes, and timestamps;
form content and credentials are never recorded.

Every new security and activity record has a sequential integer `log_id`. The
sequence is shared by a service's security and activity files and persists
across application restarts. Use `(service, log_id)` to identify a record in the
combined viewer. Security and activity records use `event_name` and, where
applicable, `action`. Both names follow the lowercase `snake_case` convention.
Activity event names categorise records as `admin_action`, `user_action`, or
`moderator_action`; actions remain role-neutral (for example,
`dismiss_report`).

Administrators can view the combined real-time feed at:

```
http://localhost:5001/security-logs
```

The Security Logs, Activity Logs, and filtered Moderation Logs tabs and their
server-sent-events endpoints
require a valid administrator session. The admin frontend mounts the other
services' log volumes read-only.
`docker compose down` preserves these volumes; `docker compose down -v` deletes
them.

For development, `SEED_MODERATION_LOGS=true` seeds two idempotent
`moderator_action` records that correspond to the reviewed reports in
`sql_database/seed_data.sql`. Their free-text report reasons remain in the
database and are not copied into the audit log.

# Password reset email:
The discussion backend sends password reset links with Python's built-in
`smtplib` and `email.message` libraries. Configure these environment variables
before running Docker:

```
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_FROM=no-reply@example.com
SMTP_FROM_NAME=CourseDiscuss Admin
SMTP_USER=mailer@example.com
SMTP_PASS=your-smtp-password
SMTP_TLS=1
```

# Docker Full Reset: Rebuilding mysql database data after modifying it on dev
docker compose down
rmdir /s /q sql_database\mysql_data
mkdir sql_database\mysql_data
docker compose build --no-cache
docker compose up -d
