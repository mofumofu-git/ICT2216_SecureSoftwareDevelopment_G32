FROM php:8.2-apache

# Install the PDO MySQL driver so the app can connect to the database
RUN docker-php-ext-install pdo pdo_mysql

# Enable mod_rewrite in case .htaccess rules are needed
RUN a2enmod rewrite

# Allow .htaccess to override Apache config inside the web root
RUN sed -i 's|AllowOverride None|AllowOverride All|g' /etc/apache2/apache2.conf

# Copy the application source into the Apache web root
# Build context is set to discussion_website/ in docker-compose.yml,
# so web_source_code/ is accessible here directly.
COPY web_source_code/ /var/www/html/

# Set ownership to www-data so Apache can read all files
RUN chown -R www-data:www-data /var/www/html

EXPOSE 80
