-- =============================================================
-- Extra dummy data for local development
-- Runs after website_schema.sql and admin_schema.sql on first DB startup.
-- =============================================================

USE `website`;

-- Extra users
INSERT INTO `users`
    (`user_id`, `user_email`, `user_password`, `user_name`, `is_moderator`, `points_count`, `enrolled_program`, `cohort`)
VALUES
    (10, 'alice@sit.sg',  'unsalted_password', 'Alice Tan',  0, 12, 'Information Security', '2024'),
    (11, 'ben@sit.sg',    'unsalted_password', 'Ben Lee',    0,  5, 'Software Engineering', '2024'),
    (12, 'chloe@sit.sg',  'unsalted_password', 'Chloe Ng',   1, 27, 'Information Security', '2023'),
    (13, 'mod',           'mod',               'Module Mod', 1,  8, 'Computer Science',     '2025'),
    (14, 'user',          'user',              'Demo User',  0,  3, 'Computer Science',     '2025');

-- Extra modules
INSERT INTO `modules` (`module_id`, `module_name`)
VALUES
    (10, 'ICT2216 Secure Software Development'),
    (11, 'ICT2207 Web Systems and Technologies'),
    (12, 'ICT2103 Information Security');

-- Moderator assignments
INSERT INTO `module_moderator` (`module_id`, `user_id`)
VALUES
    (10, 13),
    (11, 13),
    (12, 13);

-- Extra topics
INSERT INTO `topics` (`topic_id`, `module_id`, `user_id`, `created_at`, `topic_name`, `is_reported`)
VALUES
    (10, 10, 12, '2026-05-25 09:15:00', 'Secure Coding Questions', 0),
    (11, 10, 12, '2026-05-25 09:30:00', 'Project Milestone Help', 0),
    (12, 11, 3,  '2026-05-26 11:00:00', 'Flask and Jinja2', 0),
    (13, 12, 12, '2026-05-27 14:20:00', 'Threat Modelling', 0);

-- Extra threads
INSERT INTO `threads`
    (`thread_id`, `topic_id`, `user_id`, `thread_name`, `created_at`, `thread_contents`, `likes_count`, `dislikes_count`, `is_reported`)
VALUES
    (10, 10, 10, 'How should we validate user input?', '2026-05-25 10:00:00',
     'Should validation happen in the browser, server, or both?', 3, 0, 0),
    (11, 10, 11, 'Prepared statements vs string concatenation', '2026-05-25 10:35:00',
     'I understand prepared statements prevent SQL injection, but what exactly changes at runtime?', 5, 0, 0),
    (12, 11, 13, 'Milestone 1 checklist', '2026-05-25 13:10:00',
     'What should be included for the first secure software development milestone?', 1, 0, 0),
    (13, 12, 10, 'Where should Flask templates live?', '2026-05-26 12:00:00',
     'Is templates/ the required folder name or just a convention?', 2, 0, 0),
    (14, 13, 11, 'Example assets for threat modelling', '2026-05-27 15:05:00',
     'What are good example assets to include in a STRIDE threat model?', 4, 1, 1);

-- Extra comments, including nested replies
INSERT INTO `comments`
    (`comment_id`, `thread_id`, `user_id`, `created_at`, `reply_comment_id`, `is_deleted`, `comment_contents`, `likes_count`, `dislikes_count`, `is_reported`)
VALUES
    (10, 10, 12, '2026-05-25 10:15:00', 0, 0,
     'Do both. Client-side validation improves usability, but server-side validation is the security boundary.', 4, 0, 0),
    (11, 10, 10, '2026-05-25 10:22:00', 10, 0,
     'That makes sense. So the server must never trust the browser.', 2, 0, 0),
    (12, 11, 3,  '2026-05-25 10:50:00', 0, 0,
     'Prepared statements separate SQL structure from data values before execution.', 3, 0, 0),
    (13, 12, 12, '2026-05-25 13:40:00', 0, 0,
     'Include architecture, data flow, threat analysis, and mitigations.', 1, 0, 0),
    (14, 13, 11, '2026-05-26 12:20:00', 0, 0,
     'Flask looks for templates/ by default relative to the app package.', 2, 0, 0),
    (15, 14, 10, '2026-05-27 15:30:00', 0, 0,
     'User credentials, session cookies, uploaded files, and database records are good starting assets.', 2, 0, 1);

-- Extra votes
INSERT INTO `user_votes` (`user_id`, `target_type`, `target_id`, `vote`, `created_at`)
VALUES
    (10, 'thread', 11, 1, '2026-05-25 11:00:00'),
    (11, 'thread', 10, 1, '2026-05-25 11:05:00'),
    (12, 'comment', 11, 1, '2026-05-25 11:10:00'),
    (13, 'comment', 15, -1, '2026-05-27 16:00:00');

-- One open report to populate the admin reports page
INSERT INTO `reports` (`report_id`, `user_id`, `target_type`, `target_id`, `reason`, `created_at`, `is_resolved`)
VALUES
    (10, 13, 'thread', 14, 'Needs moderator review for accuracy.', '2026-05-27 16:20:00', 0),
    (11, 11, 'comment', 15, 'Comment may reveal sensitive example data.', '2026-05-27 16:25:00', 0);

USE `admin`;

-- Extra admin account for local testing
INSERT INTO `admins` (`admin_id`, `admin_email`, `admin_password`, `admin_name`)
VALUES
    (10, 'admin', 'admin', 'Dev Admin');
