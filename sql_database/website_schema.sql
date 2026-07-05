-- =============================================================
-- File     : 01_create_schema.sql
-- Purpose  : Create the website schema only
--            (the `admin` database lives in admin_schema.sql)
-- Tested on: MariaDB 10.4 / MySQL 8.0 / DBeaver / Docker
-- =============================================================

-- =============================================================
-- Database : website
-- =============================================================

CREATE DATABASE IF NOT EXISTS `website`;
USE `website`;

SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS `moderation_logs`;
DROP TABLE IF EXISTS `comment_reports`;
DROP TABLE IF EXISTS `thread_reports`;
DROP TABLE IF EXISTS `thread_best_answers`;
DROP TABLE IF EXISTS `comment_likes`;
DROP TABLE IF EXISTS `thread_likes`;
DROP TABLE IF EXISTS `comments`;
DROP TABLE IF EXISTS `password_reset_tokens`;
DROP TABLE IF EXISTS `user_login_otps`;
DROP TABLE IF EXISTS `user_module`;
DROP TABLE IF EXISTS `module_program`;
DROP TABLE IF EXISTS `module_moderator`;
DROP TABLE IF EXISTS `threads`;
DROP TABLE IF EXISTS `topics`;
DROP TABLE IF EXISTS `modules`;
DROP TABLE IF EXISTS `users`;

SET FOREIGN_KEY_CHECKS = 1;

-- -------------------------------------------------------------
-- users
-- -------------------------------------------------------------
CREATE TABLE `users` (
    `user_id`            INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_email`         VARCHAR(120) NOT NULL,
    `user_password_hash` VARCHAR(255) NOT NULL,
    `user_name`          VARCHAR(64) NOT NULL,

    `is_moderator`       TINYINT(1) NOT NULL DEFAULT 0,

    `points_count`       INT UNSIGNED NOT NULL DEFAULT 0,

    `enrolled_program`   VARCHAR(64) NOT NULL DEFAULT 'PROGRAM_PLACEHOLDER',
    `cohort`             VARCHAR(32) NOT NULL DEFAULT 'COHORT_PLACEHOLDER',

    `account_status`     ENUM('active', 'disabled') NOT NULL DEFAULT 'active',

    `created_at`         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at`         TIMESTAMP NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
    `last_login_at`      TIMESTAMP NULL DEFAULT NULL,

    PRIMARY KEY (`user_id`),

    UNIQUE KEY `users_email_unique` (`user_email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- user_login_otps
-- -------------------------------------------------------------
CREATE TABLE `user_login_otps` (
    `challenge_id`   VARCHAR(64) NOT NULL,
    `user_id`        INT UNSIGNED NOT NULL,
    `otp_hmac`       CHAR(64) NOT NULL,
    `expires_at`     DATETIME NOT NULL,
    `failed_attempts` TINYINT UNSIGNED NOT NULL DEFAULT 0,
    `used_at`        DATETIME NULL,
    `created_at`     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (`challenge_id`),
    KEY `user_login_otps_user_idx` (`user_id`),

    CONSTRAINT `fk_user_login_otps_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- modules
-- -------------------------------------------------------------
CREATE TABLE `modules` (
    `module_id`          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `module_code`        VARCHAR(32) NOT NULL,
    `module_name`        VARCHAR(128) NOT NULL,
    `module_description` TEXT NULL,
    `created_at`         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at`         TIMESTAMP NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (`module_id`),

    UNIQUE KEY `modules_code_unique` (`module_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- user_module
-- -------------------------------------------------------------
CREATE TABLE `user_module` (
    `module_id` INT UNSIGNED NOT NULL,
    `user_id`   INT UNSIGNED NOT NULL,

    PRIMARY KEY (`module_id`, `user_id`),

    CONSTRAINT `fk_user_module_module`
        FOREIGN KEY (`module_id`) REFERENCES `modules` (`module_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT `fk_user_module_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- module_moderator
-- -------------------------------------------------------------
CREATE TABLE `module_moderator` (
    `module_id` INT UNSIGNED NOT NULL,
    `user_id`   INT UNSIGNED NOT NULL,

    PRIMARY KEY (`module_id`, `user_id`),

    CONSTRAINT `fk_module_moderator_module`
        FOREIGN KEY (`module_id`) REFERENCES `modules` (`module_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT `fk_module_moderator_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- module_program (a module may belong to multiple programmes)
-- -------------------------------------------------------------
CREATE TABLE `module_program` (
    `module_id`    INT UNSIGNED NOT NULL,
    `program_name` VARCHAR(64) NOT NULL,

    PRIMARY KEY (`module_id`, `program_name`),

    CONSTRAINT `fk_module_program_module`
        FOREIGN KEY (`module_id`) REFERENCES `modules` (`module_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- topics
-- -------------------------------------------------------------
CREATE TABLE `topics` (
    `topic_id`    INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `module_id`   INT UNSIGNED NOT NULL,
    `user_id`     INT UNSIGNED NOT NULL,
    `topic_name`  VARCHAR(128) NOT NULL,
    `created_at`  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at`  TIMESTAMP NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (`topic_id`),

    CONSTRAINT `fk_topics_module`
        FOREIGN KEY (`module_id`) REFERENCES `modules` (`module_id`)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT `fk_topics_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- threads
-- -------------------------------------------------------------
CREATE TABLE `threads` (
    `thread_id`       INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `topic_id`        INT UNSIGNED NOT NULL,
    `user_id`         INT UNSIGNED NOT NULL,
    `thread_name`     VARCHAR(128) NOT NULL,
    `thread_contents` TEXT NOT NULL,
    `created_at`      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at`      TIMESTAMP NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,

    `is_deleted`      TINYINT(1) NOT NULL DEFAULT 0,

    PRIMARY KEY (`thread_id`),

    CONSTRAINT `fk_threads_topic`
        FOREIGN KEY (`topic_id`) REFERENCES `topics` (`topic_id`)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT `fk_threads_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- comments
-- -------------------------------------------------------------
CREATE TABLE `comments` (
    `comment_id`        INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `thread_id`         INT UNSIGNED NOT NULL,
    `user_id`           INT UNSIGNED NOT NULL,
    `parent_comment_id` INT UNSIGNED NULL,
    `comment_contents`  TEXT NOT NULL,
    `created_at`        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at`        TIMESTAMP NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,

    `is_deleted`        TINYINT(1) NOT NULL DEFAULT 0,

    PRIMARY KEY (`comment_id`),

    UNIQUE KEY `unique_comment_thread_pair` (`thread_id`, `comment_id`),

    CONSTRAINT `fk_comments_thread`
        FOREIGN KEY (`thread_id`) REFERENCES `threads` (`thread_id`)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT `fk_comments_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT `fk_comments_parent_comment`
        FOREIGN KEY (`parent_comment_id`) REFERENCES `comments` (`comment_id`)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- password_reset_tokens
-- -------------------------------------------------------------
CREATE TABLE `password_reset_tokens` (
    `token_id`   INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id`    INT UNSIGNED NOT NULL,
    `token_hash` CHAR(64) NOT NULL,
    `expires_at` DATETIME NOT NULL,
    `used_at`    DATETIME NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (`token_id`),
    UNIQUE KEY `password_reset_tokens_hash_unique` (`token_hash`),
    KEY `password_reset_tokens_user_idx` (`user_id`),

    CONSTRAINT `fk_password_reset_tokens_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- thread_best_answers
-- -------------------------------------------------------------
CREATE TABLE `thread_best_answers` (
    `thread_id`           INT UNSIGNED NOT NULL,
    `comment_id`          INT UNSIGNED NOT NULL,
    `selected_by_user_id` INT UNSIGNED NOT NULL,
    `selected_at`         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (`thread_id`),

    CONSTRAINT `fk_tba_thread`
        FOREIGN KEY (`thread_id`) REFERENCES `threads` (`thread_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT `fk_tba_comment_thread_pair`
        FOREIGN KEY (`thread_id`, `comment_id`)
        REFERENCES `comments` (`thread_id`, `comment_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT `fk_tba_selected_by`
        FOREIGN KEY (`selected_by_user_id`) REFERENCES `users` (`user_id`)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- thread_likes
-- -------------------------------------------------------------
CREATE TABLE `thread_likes` (
    `user_id`    INT UNSIGNED NOT NULL,
    `thread_id`  INT UNSIGNED NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (`user_id`, `thread_id`),

    CONSTRAINT `fk_thread_likes_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT `fk_thread_likes_thread`
        FOREIGN KEY (`thread_id`) REFERENCES `threads` (`thread_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- comment_likes
-- -------------------------------------------------------------
CREATE TABLE `comment_likes` (
    `user_id`    INT UNSIGNED NOT NULL,
    `comment_id` INT UNSIGNED NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (`user_id`, `comment_id`),

    CONSTRAINT `fk_comment_likes_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT `fk_comment_likes_comment`
        FOREIGN KEY (`comment_id`) REFERENCES `comments` (`comment_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- thread_reports
-- -------------------------------------------------------------
CREATE TABLE `thread_reports` (
    `report_id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id`   INT UNSIGNED NOT NULL,
    `thread_id` INT UNSIGNED NOT NULL,
    `reason`    VARCHAR(512) NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    `status` ENUM('pending', 'dismissed', 'action_taken') NOT NULL DEFAULT 'pending',
    `reviewed_by` INT UNSIGNED NULL,
    `reviewed_at` TIMESTAMP NULL DEFAULT NULL,
    `moderation_action` ENUM('none', 'hidden', 'deleted') NOT NULL DEFAULT 'none',
    `moderator_note` VARCHAR(512) NULL,

    PRIMARY KEY (`report_id`),

    CONSTRAINT `fk_thread_reports_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT `fk_thread_reports_thread`
        FOREIGN KEY (`thread_id`) REFERENCES `threads` (`thread_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT `fk_thread_reports_reviewer`
        FOREIGN KEY (`reviewed_by`) REFERENCES `users` (`user_id`)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- comment_reports
-- -------------------------------------------------------------
CREATE TABLE `comment_reports` (
    `report_id`  INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id`    INT UNSIGNED NOT NULL,
    `comment_id` INT UNSIGNED NOT NULL,
    `reason`     VARCHAR(512) NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    `status` ENUM('pending', 'dismissed', 'action_taken') NOT NULL DEFAULT 'pending',
    `reviewed_by` INT UNSIGNED NULL,
    `reviewed_at` TIMESTAMP NULL DEFAULT NULL,
    `moderation_action` ENUM('none', 'hidden', 'deleted') NOT NULL DEFAULT 'none',
    `moderator_note` VARCHAR(512) NULL,

    PRIMARY KEY (`report_id`),

    CONSTRAINT `fk_comment_reports_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT `fk_comment_reports_comment`
        FOREIGN KEY (`comment_id`) REFERENCES `comments` (`comment_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT `fk_comment_reports_reviewer`
        FOREIGN KEY (`reviewed_by`) REFERENCES `users` (`user_id`)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- -------------------------------------------------------------
-- moderation_logs
-- -------------------------------------------------------------
-- CREATE TABLE `moderation_logs` (
--     `log_id`       INT UNSIGNED NOT NULL AUTO_INCREMENT,
--     `moderator_id` INT UNSIGNED NOT NULL,

--     `target_type` ENUM('thread', 'comment', 'thread_report', 'comment_report') NOT NULL,
--     `target_id`   INT UNSIGNED NOT NULL,

--     `action` ENUM(
--         'hide_thread',
--         'delete_thread',
--         'hide_comment',
--         'delete_comment',
--         'dismiss_report',
--         'action_report',
--         'mark_best_answer'
--     ) NOT NULL,

--     `reason`     VARCHAR(512) NULL,
--     `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

--     PRIMARY KEY (`log_id`),

--     CONSTRAINT `fk_moderation_logs_moderator`
--         FOREIGN KEY (`moderator_id`) REFERENCES `users` (`user_id`)
--         ON DELETE RESTRICT
--         ON UPDATE CASCADE
-- ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
