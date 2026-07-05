-- =============================================================
-- Database : admin
-- Tested on: MariaDB 10.4 / MySQL 8.0 / DBeaver / Docker
-- =============================================================
CREATE DATABASE IF NOT EXISTS `admin`;
USE `admin`;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS `admin_login_otps`;
DROP TABLE IF EXISTS `admins`;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE `admins` (
    `admin_id`            INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `admin_email`         TEXT NOT NULL,
    `admin_email_lookup`  CHAR(64) NULL,
    `admin_password_hash` VARCHAR(255) NOT NULL,
    `admin_name`          TEXT NOT NULL,
    `admin_name_lookup`   CHAR(64) NULL,
    `created_at`          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `last_login_at`       TIMESTAMP NULL DEFAULT NULL,

    PRIMARY KEY (`admin_id`),

    UNIQUE KEY `admins_email_lookup_unique` (`admin_email_lookup`),
    UNIQUE KEY `admins_name_lookup_unique` (`admin_name_lookup`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE `admin_login_otps` (
    `challenge_id`    VARCHAR(64) NOT NULL,
    `admin_id`        INT UNSIGNED NOT NULL,
    `otp_hmac`        CHAR(64) NOT NULL,
    `expires_at`      DATETIME NOT NULL,
    `failed_attempts` TINYINT UNSIGNED NOT NULL DEFAULT 0,
    `used_at`         DATETIME NULL,
    `created_at`      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (`challenge_id`),
    KEY `admin_login_otps_admin_idx` (`admin_id`),

    CONSTRAINT `fk_admin_login_otps_admin`
        FOREIGN KEY (`admin_id`) REFERENCES `admins` (`admin_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
