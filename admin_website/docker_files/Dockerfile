FROM php:8.2-apache

# Install the PDO MySQL driver
RUN docker-php-ext-install pdo pdo_mysql

# Enable mod_rewrite
RUN a2enmod rewrite

# Allow .htaccess overrides
RUN sed -i 's|AllowOverride None|AllowOverride All|g' /etc/apache2/apache2.conf

# Copy admin source into the web root
# Build context is set to admin_website/ in docker-compose.yml
COPY web_source_code/ /var/www/html/

RUN chown -R www-data:www-data /var/www/html

EXPOSE 80
