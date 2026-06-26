# ICT2216_SecureSoftwareDevelopment_G32
Waste my time

# Docker start:
docker compose build
docker compose up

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

