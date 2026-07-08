# ICT2216_SecureSoftwareDevelopment_G32

By team 32 

# Docker start:

Set non-empty `FLASK_SECRET_KEY` and `INTERNAL_TOKEN` values in the Git-ignored
`.env` file, then start the complete stack:

```powershell
docker compose up --build -d
```

The first start creates a 256-bit data-encryption key in the persistent
`data_encryption_keys` Docker volume and migrates legacy plaintext account data
before either backend starts. Later starts validate and reuse the same key, so
`docker compose build` does not invalidate encrypted records.

## Data encryption at rest

Sensitive account fields are encrypted in the application before they are
written to MySQL using AES-256-GCM with a fresh nonce and field-specific
authenticated data. Separate HKDF-derived keys are used for encryption and
keyed blind indexes. The encrypted fields are:

- user email, name, enrolled program, and cohort;
- administrator email and name.

Passwords remain one-way password hashes and are not reversibly encrypted.
Public discussion content is not included in this PII encryption scope.

The backends mount `/run/secrets/data_encryption_key` read-only. The path is a
configuration value, not the key itself; key material stays in the Docker
volume and is not committed to Git. Invalid keys, plaintext in protected
columns, or tampered ciphertext fail closed. Backend failures are returned as
controlled `503 Service Unavailable` responses without exposing cryptographic
details.

The migration is idempotent and runs as a one-shot startup dependency. It can
safely validate already encrypted rows and will not encrypt them a second time.
Back up the `data_encryption_keys` volume separately from the source code. If an
already encrypted database is moved to another host, its original encryption
key must be transferred securely as well; losing or replacing that key makes
the protected records intentionally unrecoverable.

# Security logs

Each Flask service writes rotating JSON Lines security logs to its own named
Docker volume at `/var/log/security/security.jsonl`.

The admin and discussion frontends write authenticated state-changing
actions to `/var/log/security/activity.jsonl`. These audit records contain
actor IDs, action names, target identifiers, HTTP outcomes, and timestamps.

Use `(service, log_id)` to identify a record in the combined viewer.

Administrators can view the combined real-time feed at:

```
http://<IP address>:5001/security-logs
```

The Security Logs, Activity Logs, and filtered Moderation Logs tabs require a valid administrator session.

Each service performs server-side security-event correlation even when the log
viewer is closed. Correlation emits `security_alert_triggered` records for:

- five login failures from one IP within 15 minutes;
- login failures against three accounts from one IP within 10 minutes;
- three CSRF/authorization failures within 5 minutes;
- three session-validation failures within 10 minutes;
- password-reset rate limiting or invalid internal-service authentication; and
- five application errors from one service within 5 minutes.

# Password reset and MFA email

Both authentication portals use password-first, six-digit email OTP MFA. The
discussion backend also sends password-reset links. All mail uses Python's
built-in `smtplib` and `email.message` libraries and the same environment-only
SMTP sender configuration. OTP recipients are never configured in `.env`:
discussion recipients come from `website.users.user_email`, and administrator
recipients come from `admin.admins.admin_email`.

Configure these environment variables before running Docker:

```
# To generate FLASK_SECRET_KEY
# python -c "import secrets; print(secrets.token_urlsafe(64))"
FLASK_SECRET_KEY=replace-with-a-random-flask-secret

# To generate INTERNAL_TOKEN
# python -c "import secrets; print(secrets.token_urlsafe(48))"
INTERNAL_TOKEN=replace-with-a-random-internal-service-token

# To generate pepper 
# python -c "import secrets; print(secrets.token_hex(32))" 
OTP_PEPPER=replace-with-a-random-otp-hmac-pepper

SMTP_HOST=smtp.example.invalid
SMTP_PORT=587
SMTP_TLS=1
SMTP_FROM=sender@example.invalid
SMTP_FROM_NAME=CourseDiscuss
SMTP_USER=replace-with-the-smtp-account
SMTP_PASS=replace-with-the-smtp-password
```

The discussion backend uses the same SMTP sender for password-reset links.
Existing databases must be migrated to include `website.user_login_otps` and
`admin.admin_login_otps`; disposable local databases can use the full reset
procedure below.

# Docker Full Reset: Rebuilding mysql database data after modifying it on dev
'''powershell
docker compose down
rmdir /s /q sql_database\mysql_data
mkdir sql_database\mysql_data
docker compose build --no-cache
docker compose up -d
'''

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
