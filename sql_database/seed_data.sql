-- =============================================================
-- File     : 02_seed_data.sql
-- Purpose  : Seed admin and website databases
-- Tested on: MariaDB 10.4 / MySQL 8.0 / DBeaver / Docker
-- =============================================================

-- =============================================================
-- Seed admin database
-- =============================================================

USE `admin`;

INSERT INTO `admins`
(`admin_id`, `admin_email`, `admin_password_hash`, `admin_name`)
VALUES
(1, 'admin@sit.singaporetech.edu.sg', 'REPLACE_WITH_REAL_PASSWORD_HASH', 'Zeta'),
(2, 'admin', 'admin', 'Admin');


-- =============================================================
-- Seed website database
-- =============================================================

USE `website`;

-- -------------------------------------------------------------
-- Seed users
-- -------------------------------------------------------------
INSERT INTO `users`
(`user_id`, `user_email`, `user_password_hash`, `user_name`, `is_moderator`, `points_count`, `enrolled_program`, `cohort`, `account_status`)
VALUES
(1, 'user', 'user', 'User', 0, 0, 'Information Security', '2024', 'active'),
(2, 'mod', 'mod', 'Mod', 1, 0, 'Information Security', '2024', 'active'),
(3, 'scuba@sit.singaporetech.edu.sg', 'REPLACE_WITH_REAL_PASSWORD_HASH', 'scuba', 1, 0, 'Information Security', '2023', 'active'),
(4, 'senior@sit.singaporetech.edu.sg', 'REPLACE_WITH_REAL_PASSWORD_HASH', 'Senior Student', 0, 0, 'Information Security', '2022', 'active');

-- -------------------------------------------------------------
-- Seed modules
-- -------------------------------------------------------------
INSERT INTO `modules`
(`module_id`, `module_code`, `module_name`, `module_description`)
VALUES
(1, 'CS1010', 'Programming Methodology', 'Coursewide discussion space for programming questions, assignments, and revision.'),
(2, 'ICT2216', 'Secure Software Development', 'Discussion space for secure software concepts, threat modelling, and project deliverables.'),
(3, 'INF1008', 'Data Structures and Algorithms', 'Discussion space for algorithms, data structures, tutorials, and exam revision.');

-- -------------------------------------------------------------
-- Seed module moderators
-- -------------------------------------------------------------
INSERT INTO `module_moderator`
(`module_id`, `user_id`)
VALUES
(1, 2),
(2, 2);
-- -------------------------------------------------------------
-- Seed topics
-- -------------------------------------------------------------
INSERT INTO `topics`
(`topic_id`, `module_id`, `user_id`, `created_at`, `topic_name`)
VALUES
(1, 1, 2, '2026-05-22 13:56:46', 'Project Discussions'),
(2, 1, 2, '2026-05-22 14:00:00', 'Assignment Help'),
(3, 2, 2, '2026-05-22 14:05:00', 'Secure Design Questions'),
(4, 2, 2, '2026-05-22 14:10:00', 'Threat Modelling'),
(5, 3, 3, '2026-05-22 14:15:00', 'Exam Revision');

-- -------------------------------------------------------------
-- Seed threads
-- -------------------------------------------------------------
INSERT INTO `threads`
(`thread_id`, `topic_id`, `user_id`, `thread_name`, `thread_contents`, `created_at`, `is_deleted`)
VALUES
(1, 1, 1, 'Test title', 'Lorem ipsum', '2026-05-22 10:06:12', 0),
(2, 1, 1, 'Alpha', 'Beta', '2026-05-22 13:56:33', 0),
(3, 2, 1, 'How do I structure my Flask project?', 'I am using Flask and Jinja2. Should routes, templates, and database logic be separated?', '2026-05-23 09:00:00', 0),
(4, 3, 4, 'What is referential integrity?', 'Is referential integrity just about using foreign keys between tables?', '2026-05-23 10:00:00', 0),
(5, 5, 1, 'How should I revise graph algorithms?', 'What is the best way to compare BFS, DFS, Dijkstra, Prim, and Kruskal?', '2026-05-23 11:00:00', 0);

-- -------------------------------------------------------------
-- Seed comments
-- -------------------------------------------------------------
INSERT INTO `comments`
(`comment_id`, `thread_id`, `user_id`, `created_at`, `parent_comment_id`, `comment_contents`, `is_deleted`)
VALUES
(1, 2, 1, '2026-05-22 13:56:18', NULL, 'reply', 0),
(2, 2, 1, '2026-05-22 14:12:20', 1, 'reply 2', 0),
(3, 2, 1, '2026-05-22 14:17:22', 2, 'reply 3 to reply 2', 0),
(4, 2, 1, '2026-05-22 14:17:30', 1, 'reply 4', 0),
(5, 2, 1, '2026-05-22 14:23:28', 3, 'reply 5 to reply 3', 0),
(6, 3, 2, '2026-05-23 09:10:00', NULL, 'Yes, separate routes, templates, models, and database access so the code is easier to maintain.', 0),
(7, 4, 2, '2026-05-23 10:15:00', NULL, 'Yes, referential integrity mainly means relationships stay valid, usually enforced using foreign keys.', 0),
(8, 5, 3, '2026-05-23 11:20:00', NULL, 'Start by comparing what each algorithm is used for, then practise tracing each one step by step.', 0);

-- -------------------------------------------------------------
-- Seed best answers
-- -------------------------------------------------------------
INSERT INTO `thread_best_answers`
(`thread_id`, `comment_id`, `selected_by_user_id`, `selected_at`)
VALUES
(3, 6, 1, '2026-05-23 09:30:00'),
(4, 7, 4, '2026-05-23 10:30:00'),
(5, 8, 1, '2026-05-23 11:30:00');

-- -------------------------------------------------------------
-- Seed thread likes
-- -------------------------------------------------------------
INSERT INTO `thread_likes`
(`user_id`, `thread_id`, `created_at`)
VALUES
(2, 3, '2026-05-23 09:12:00'),
(3, 3, '2026-05-23 09:15:00'),
(1, 4, '2026-05-23 10:10:00'),
(2, 5, '2026-05-23 11:10:00');

-- -------------------------------------------------------------
-- Seed comment likes
-- -------------------------------------------------------------
INSERT INTO `comment_likes`
(`user_id`, `comment_id`, `created_at`)
VALUES
(1, 6, '2026-05-23 09:20:00'),
(3, 6, '2026-05-23 09:25:00'),
(1, 7, '2026-05-23 10:20:00'),
(2, 8, '2026-05-23 11:25:00');

-- -------------------------------------------------------------
-- Seed thread reports
-- -------------------------------------------------------------
INSERT INTO `thread_reports`
(`report_id`, `user_id`, `thread_id`, `reason`, `created_at`, `status`, `reviewed_by`, `reviewed_at`, `moderation_action`, `moderator_note`)
VALUES
(1, 1, 2, 'Off-topic content', '2026-05-24 09:00:00', 'pending', NULL, NULL, 'none', NULL),
(2, 4, 1, 'Duplicate test thread', '2026-05-24 09:10:00', 'dismissed', 2, '2026-05-24 09:30:00', 'none', 'No action needed.');

-- -------------------------------------------------------------
-- Seed comment reports
-- -------------------------------------------------------------
INSERT INTO `comment_reports`
(`report_id`, `user_id`, `comment_id`, `reason`, `created_at`, `status`, `reviewed_by`, `reviewed_at`, `moderation_action`, `moderator_note`)
VALUES
(1, 4, 1, 'Unhelpful reply', '2026-05-24 10:00:00', 'pending', NULL, NULL, 'none', NULL),
(2, 1, 2, 'Irrelevant nested reply', '2026-05-24 10:15:00', 'action_taken', 2, '2026-05-24 10:30:00', 'deleted', 'Comment marked as deleted after review.');

-- -------------------------------------------------------------
-- Seed moderation logs
-- -------------------------------------------------------------
-- INSERT INTO `moderation_logs`
-- (`log_id`, `moderator_id`, `target_type`, `target_id`, `action`, `reason`, `created_at`)
-- VALUES
-- (1, 2, 'thread_report', 2, 'dismiss_report', 'Report reviewed and no moderation action was required.', '2026-05-24 09:30:00'),
-- (2, 2, 'comment_report', 2, 'action_report', 'Comment report reviewed and action was taken.', '2026-05-24 10:30:00');
