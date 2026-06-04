-- =============================================================
-- Database : admin
-- Tested on: MariaDB 10.4 / MySQL 8.0 / DBeaver / Docker
-- =============================================================
CREATE DATABASE IF NOT EXISTS `admin`;
USE `admin`;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS `admins`;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE `admins` (
    `admin_id`            INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `admin_email`         VARCHAR(120) NOT NULL,
    `admin_password_hash` VARCHAR(255) NOT NULL,
    `admin_name`          VARCHAR(64) NOT NULL,
    `created_at`          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `last_login_at`       TIMESTAMP NULL DEFAULT NULL,

    PRIMARY KEY (`admin_id`),

    UNIQUE KEY `admins_email_unique` (`admin_email`),
    UNIQUE KEY `admins_name_unique` (`admin_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;