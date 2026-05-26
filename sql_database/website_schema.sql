-- =============================================================
-- Database : website
-- Tested on: MariaDB 10.4 / MySQL 8.0 / DBeaver / Docker
-- =============================================================

CREATE DATABASE IF NOT EXISTS `website`;
USE `website`;

SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS `reports`;
DROP TABLE IF EXISTS `user_votes`;
DROP TABLE IF EXISTS `comments`;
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
    `user_id`          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_email`       VARCHAR(32)  NOT NULL,
    `user_password`    VARCHAR(64)  NOT NULL,
    `user_name`        VARCHAR(64)  NOT NULL,
    `is_moderator`     TINYINT(1)   NOT NULL DEFAULT 0,
    `points_count`     INT UNSIGNED NOT NULL DEFAULT 0,
    `enrolled_program` VARCHAR(64)  NOT NULL DEFAULT 'PROGRAM_PLACEHOLDER',
    `cohort`           VARCHAR(32)  NOT NULL DEFAULT 'COHORT_PLACEHOLDER',
    PRIMARY KEY (`user_id`),
    UNIQUE KEY `user_email_UNIQUE` (`user_email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_general_ci;

INSERT INTO `users` (`user_id`, `user_email`, `user_password`, `user_name`, `is_moderator`, `points_count`, `enrolled_program`, `cohort`) VALUES
(1, '2400588@sit.singaporetech.edu.sg', 'unsalted_password', 'ETHAN LOW', 0, 0, 'PROGRAM_PLACEHOLDER', 'COHORT_PLACEHOLDER'),
(2, '6767676@sit.singaporetech.edu.sg', 'unsalted_password', '676767',    1, 0, 'PROGRAM_PLACEHOLDER', 'COHORT_PLACEHOLDER'),
(3, 'scuba@sit.singaporetech.edu.sg',   'unsalted_password', 'scuba',     1, 0, 'PROGRAM_PLACEHOLDER', 'COHORT_PLACEHOLDER');

-- -------------------------------------------------------------
-- modules
-- -------------------------------------------------------------
CREATE TABLE `modules` (
    `module_id`   INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `module_name` VARCHAR(128) NOT NULL,
    PRIMARY KEY (`module_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_general_ci;

INSERT INTO `modules` (`module_id`, `module_name`) VALUES
(1, 'CS1010 Programming Methodology');

-- -------------------------------------------------------------
-- module_moderator  (FK -> modules, users)
-- -------------------------------------------------------------
CREATE TABLE `module_moderator` (
    `module_id` INT UNSIGNED NOT NULL,
    `user_id`   INT UNSIGNED NOT NULL,
    PRIMARY KEY (`module_id`, `user_id`),
    CONSTRAINT `fk_mm_module` FOREIGN KEY (`module_id`) REFERENCES `modules` (`module_id`) ON DELETE CASCADE,
    CONSTRAINT `fk_mm_user`   FOREIGN KEY (`user_id`)   REFERENCES `users`   (`user_id`)   ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_general_ci;

-- -------------------------------------------------------------
-- topics  (FK -> modules, users)
-- -------------------------------------------------------------
CREATE TABLE `topics` (
    `topic_id`    INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `module_id`   INT UNSIGNED NOT NULL,
    `user_id`     INT UNSIGNED NOT NULL,
    `created_at`  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `topic_name`  VARCHAR(128) NOT NULL,
    `is_reported` TINYINT(1)   NOT NULL DEFAULT 0,
    PRIMARY KEY (`topic_id`),
    CONSTRAINT `fk_topics_module` FOREIGN KEY (`module_id`) REFERENCES `modules` (`module_id`) ON DELETE NO ACTION ON UPDATE NO ACTION,
    CONSTRAINT `fk_topics_user`   FOREIGN KEY (`user_id`)   REFERENCES `users`   (`user_id`)   ON DELETE NO ACTION ON UPDATE NO ACTION
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_general_ci;

INSERT INTO `topics` (`topic_id`, `module_id`, `user_id`, `created_at`, `topic_name`, `is_reported`) VALUES
(1, 1, 2, '2026-05-22 13:56:46', 'Project Discussions', 0);

-- -------------------------------------------------------------
-- threads  (FK -> topics, users)
-- -------------------------------------------------------------
CREATE TABLE `threads` (
    `thread_id`       INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    `topic_id`        INT UNSIGNED  NOT NULL,
    `user_id`         INT UNSIGNED  NOT NULL,
    `thread_name`     VARCHAR(128)  NOT NULL,
    `created_at`      TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `thread_contents` VARCHAR(2048) NOT NULL,
    `likes_count`     INT UNSIGNED  NOT NULL DEFAULT 0,
    `dislikes_count`  INT UNSIGNED  NOT NULL DEFAULT 0,
    `is_reported`     TINYINT(1)    NOT NULL DEFAULT 0,
    PRIMARY KEY (`thread_id`),
    CONSTRAINT `fk_threads_topic` FOREIGN KEY (`topic_id`) REFERENCES `topics` (`topic_id`) ON DELETE NO ACTION ON UPDATE NO ACTION,
    CONSTRAINT `fk_threads_user`  FOREIGN KEY (`user_id`)  REFERENCES `users`  (`user_id`)  ON DELETE NO ACTION ON UPDATE NO ACTION
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_general_ci;

INSERT INTO `threads` (`thread_id`, `topic_id`, `user_id`, `thread_name`, `created_at`, `thread_contents`, `likes_count`, `dislikes_count`, `is_reported`) VALUES
(1, 1, 1, 'Test title', '2026-05-22 10:06:12', 'Lorem ipsum', 0, 0, 0),
(2, 1, 1, 'Alpha',      '2026-05-22 13:56:33', 'Beta',        0, 0, 0);

-- -------------------------------------------------------------
-- comments  (FK -> threads, users)
-- -------------------------------------------------------------
CREATE TABLE `comments` (
    `comment_id`       INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    `thread_id`        INT UNSIGNED  NOT NULL,
    `user_id`          INT UNSIGNED  NOT NULL,
    `created_at`       TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `reply_comment_id` INT UNSIGNED  NOT NULL DEFAULT 0,
    `is_deleted`       TINYINT(1)    NOT NULL DEFAULT 0,
    `comment_contents` VARCHAR(2048) NOT NULL,
    `likes_count`      INT UNSIGNED  NOT NULL DEFAULT 0,
    `dislikes_count`   INT UNSIGNED  NOT NULL DEFAULT 0,
    `is_reported`      TINYINT(1)    NOT NULL DEFAULT 0,
    PRIMARY KEY (`comment_id`),
    CONSTRAINT `fk_comments_thread` FOREIGN KEY (`thread_id`) REFERENCES `threads` (`thread_id`) ON DELETE NO ACTION ON UPDATE NO ACTION,
    CONSTRAINT `fk_comments_user`   FOREIGN KEY (`user_id`)   REFERENCES `users`   (`user_id`)   ON DELETE NO ACTION ON UPDATE NO ACTION
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_general_ci;

INSERT INTO `comments` (`comment_id`, `thread_id`, `user_id`, `created_at`, `reply_comment_id`, `comment_contents`, `is_deleted`) VALUES
(1, 2, 1, '2026-05-22 13:56:18', 0, 'reply',              0),
(2, 2, 1, '2026-05-22 14:12:20', 1, 'reply 2',            0),
(3, 2, 1, '2026-05-22 14:17:22', 2, 'reply 3 to reply 2', 0),
(4, 2, 1, '2026-05-22 14:17:30', 1, 'reply 4',            0),
(5, 2, 1, '2026-05-22 14:23:28', 3, 'reply 5 to reply 3', 0);

-- -------------------------------------------------------------
-- user_votes  (FK -> users)
-- Tracks which user voted on which thread/comment, and how.
-- The composite PK enforces one vote per user per target.
-- vote: 1 = like, -1 = dislike
-- -------------------------------------------------------------
CREATE TABLE `user_votes` (
    `user_id`     INT UNSIGNED NOT NULL,
    `target_type` ENUM('thread','comment') NOT NULL,
    `target_id`   INT UNSIGNED NOT NULL,
    `vote`        TINYINT(1)   NOT NULL DEFAULT 0,
    `created_at`  TIMESTAMP  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`user_id`, `target_type`, `target_id`),
    CONSTRAINT `fk_uv_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_general_ci;

-- -------------------------------------------------------------
-- reports  (FK -> users)
-- One open report per user per target (UNIQUE enforces this).
-- A dismissed report can be re-opened by the same user.
-- is_resolved: 0 = open, 1 = dismissed/actioned by admin
-- -------------------------------------------------------------
CREATE TABLE `reports` (
    `report_id`   INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id`     INT UNSIGNED NOT NULL,
    `target_type` ENUM('thread','comment') NOT NULL,
    `target_id`   INT UNSIGNED NOT NULL,
    `reason`      VARCHAR(512) NOT NULL,
    `created_at`  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `is_resolved` TINYINT(1)   NOT NULL DEFAULT 0,
    PRIMARY KEY (`report_id`),
    UNIQUE KEY `reports_user_target` (`user_id`, `target_type`, `target_id`),
    CONSTRAINT `fk_reports_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_general_ci;
