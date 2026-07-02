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
(1, 'admin@sit.singaporetech.edu.sg', 'scrypt:32768:8:1$O9eqKeIm0SW7QVOd$06e238edf477da446bac039d49e56214a35c820dd78468c34ef695842f1055942e2f942d4c0d94b2755ec00edd67385d77c2b4e7c09ba54c9698e97ea14e7037', 'Zeta'),
(2, 'admin', 'scrypt:32768:8:1$KX5SVNC5KEUAEdcx$87881edfb77d9cbbb6ee357422e8a9e33279ecc44ad08a7116c1ab8d6775f76c275505aec79a26c1c07225076d06682ff2c94443c872d05eeba00f60e44db32e', 'Admin');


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
(1, 'user', 'scrypt:32768:8:1$fIWVrbohuKpkf7Q6$cd68ef7ac49041d3f9da49944a65de91c7623f4d2b4a6fb69b37a4f316242c374cd786d860911e7e8533c48a0408f9252729fb02ec2dc7c3837920e39cb3832f', 'User', 0, 0, 'Information Security', '2024', 'active'),
(2, 'mod', 'scrypt:32768:8:1$L1OcUW07YP6CB6zv$a9ce3760129abc38e397422ee4a83815ceb45111a4b27073a918bd02a2ed9fe5dfea920e032c6e031424aa4083f9d5c306f85c451afdf592ad5c5f5d007bcb16', 'Mod', 1, 0, 'Information Security', '2024', 'active'),
(3, 'scuba@sit.singaporetech.edu.sg', 'scrypt:32768:8:1$ZilU1zYH11VmFyoK$a1b72eb0a5ecf69f830d49f5610702cdd42c7b047f79420274d68c54406c6b1c742e746577cd891ab01dacb5cf9178b36cc7377213e8ff2238808c31e379eab8', 'scuba', 1, 0, 'Information Security', '2023', 'active'),
(4, 'senior@sit.singaporetech.edu.sg', 'scrypt:32768:8:1$jjqhQGwRbcL0bcBx$3523fb2625c23e9cf737b65c56cddda19686a5235067a643d0cd03725b3876c03f6ca46500e5a9141a6a5908c230f4d73ab805e7413910d3e1613cfea3b0664b', 'Senior Student', 0, 0, 'Information Security', '2022', 'active'),
(5, 'softwareengineer@sit.singaporetech.edu.sg', 'scrypt:32768:8:1$jjqhQGwRbcL0bcBx$3523fb2625c23e9cf737b65c56cddda19686a5235067a643d0cd03725b3876c03f6ca46500e5a9141a6a5908c230f4d73ab805e7413910d3e1613cfea3b0664b', 'SE Demo', 0, 0, 'Software Engineering', '2022', 'active');

-- -------------------------------------------------------------
-- Seed modules
-- -------------------------------------------------------------
INSERT INTO `modules`
(`module_id`, `module_code`, `module_name`, `module_description`)
VALUES
(1, 'CS1010', 'Programming Methodology', 'Coursewide discussion space for programming questions, assignments, and revision.'),
(2, 'ICT2216', 'Secure Software Development', 'Discussion space for secure software concepts, threat modelling, and project deliverables.'),
(3, 'INF1008', 'Data Structures and Algorithms', 'Discussion space for algorithms, data structures, tutorials, and exam revision.'),
(4, 'INF1009', 'Mathematics 1', 'Discussion space Math and Calculus');

-- -------------------------------------------------------------
-- Seed module programmes (a module may belong to multiple programmes)
-- -------------------------------------------------------------
INSERT INTO `module_program`
(`module_id`, `program_name`)
VALUES
(1, 'Information Security'),
(2, 'Information Security'),
(3, 'Information Security'),
(4, 'Software Engineering');


-- -------------------------------------------------------------
-- Seed module access
-- -------------------------------------------------------------
INSERT INTO `user_module`
(`module_id`, `user_id`)
VALUES
(1, 1),
(2, 1),
(3, 1),
(1, 2),
(2, 2),
(3, 3),
(2, 4);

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
-- Moderation audit records use the JSONL activity-log format rather than a
-- database table. In the Docker development environment, the discussion
-- frontend seeds matching `moderator_action` records into activity.jsonl once.

-- -------------------------------------------------------------
-- Seed security alerts
-- -------------------------------------------------------------
-- Security alerts use the JSONL security-log format rather than a database
-- table. Docker's SEED_SECURITY_ALERT_RULES settings seed trigger events for
-- session-validation failures, password-reset abuse, invalid internal-service
-- authentication, and application-error bursts. The real server-side
-- correlator converts those triggers into idempotent example alert records.
