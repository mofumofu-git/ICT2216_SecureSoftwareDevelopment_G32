-- =============================================================
-- Database : admin
-- Tested on: MariaDB 10.4 / MySQL 8.0 / DBeaver / Docker
-- =============================================================

CREATE DATABASE IF NOT EXISTS `admin`;
USE `admin`;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS `admins`;
SET FOREIGN_KEY_CHECKS = 1;

-- -------------------------------------------------------------
-- admins
-- -------------------------------------------------------------
CREATE TABLE `admins` (
    `admin_id`       INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `admin_email`    VARCHAR(64) NOT NULL,
    `admin_password` VARCHAR(64) NOT NULL,
    `admin_name`     VARCHAR(64) NOT NULL,
    PRIMARY KEY (`admin_id`),
    UNIQUE KEY `admins_email_unique` (`admin_email`),
    UNIQUE KEY `admins_name_unique`  (`admin_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

INSERT INTO `admins` (`admin_id`, `admin_email`, `admin_password`, `admin_name`) VALUES
(1, 'admin@sit.singaporetech.edu.sg', 'unsalted_password', 'Zeta');
