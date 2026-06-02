FROM mysql:8.0

# Use mysql_native_password so PHP's PDO driver can authenticate
# without needing the caching_sha2_password SSL handshake
CMD ["--default-authentication-plugin=mysql_native_password"]

# Database credentials — must match what the web app uses
ENV MYSQL_ALLOW_EMPTY_PASSWORD=yes
ENV MYSQL_DATABASE=website

# MySQL runs every .sql file in /docker-entrypoint-initdb.d/ alphabetically on first startup.
# website_schema.sql creates the `website` database.
# admin_schema.sql   creates the `admin`   database.
# seed_data.sql     adds extra local dummy data after both schemas exist.
COPY website_schema.sql /docker-entrypoint-initdb.d/01_website_schema.sql
COPY admin_schema.sql   /docker-entrypoint-initdb.d/02_admin_schema.sql
COPY seed_data.sql     /docker-entrypoint-initdb.d/03_seed_data.sql

EXPOSE 3306
