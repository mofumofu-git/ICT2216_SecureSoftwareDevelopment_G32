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

# Unit test suite

The `tests` directory contains isolated tests for all four Flask projects. The
tests mock repositories, backend HTTP calls, SMTP, and database connections;
Docker, MySQL, and live backend services are not required.

## Install and run

From the repository root, install the test dependencies once:

```powershell
python -m pip install -r tests/requirements.txt
```

Then run the complete test suite with:

```powershell
.\run_tests.cmd
```

The runner can be called from any directory and returns a non-zero exit code
when any test fails. The equivalent direct command is:

```powershell
python -m pytest tests -v
```

Run with line coverage:

```powershell
python -m pytest tests -q `
  --cov=flask_admin_backend/app `
  --cov=flask_admin_frontend/app `
  --cov=flask_discussion_backend/app `
  --cov=flask_discussion_frontend/app `
  --cov-report=term-missing
```

## Coverage areas

- validation, normalization, password hashing, and authorization helpers;
- admin authentication, accounts, users, modules, and dashboard services;
- discussion authentication, password reset, accounts, topics, threads,
  comments, reports, engagement, history, and module services;
- frontend RPC clients, nested response wrapping, and error translation;
- backend RPC authorization, dispatch, error responses, and serialization;
- repository SQL construction, parameter binding, row-to-model conversion,
  graph deletion order, atomic commits, and rollback behavior;
- frontend form parsing, validation errors, authorization failures, redirects,
  moderator actions, and service-result-to-HTTP-status mapping;
- database helper connection caching, query execution, commits, and cleanup;
- session registries, cookie/session smoke behavior, CSRF, rate limiting,
  security headers, route registration, and login/logout controls;
- dataclass models and dictionary-compatible record helpers.

## Expected failures

There are currently no expected failures. Fixed defects remain covered by
regression tests.

The PyMySQL fallback in `tests/conftest.py` is intentionally unusable. It
permits service tests to run on a host without the database driver while
raising an assertion if a unit test accidentally attempts a real database
connection.
