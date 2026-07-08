FROM mysql:8.0

ENV MYSQL_DATABASE=website

# MySQL runs every file in /docker-entrypoint-initdb.d/ alphabetically on first
# startup. Only schemas are loaded; production data is created separately.
COPY website_schema.sql /docker-entrypoint-initdb.d/01_website_schema.sql
COPY admin_schema.sql /docker-entrypoint-initdb.d/02_admin_schema.sql

EXPOSE 3306
