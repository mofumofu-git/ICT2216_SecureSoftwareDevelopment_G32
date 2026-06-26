USE `website`;

CREATE TABLE IF NOT EXISTS `module_program` (
    `module_id`    INT UNSIGNED NOT NULL,
    `program_name` VARCHAR(64) NOT NULL,

    PRIMARY KEY (`module_id`, `program_name`),

    CONSTRAINT `fk_module_program_module`
        FOREIGN KEY (`module_id`) REFERENCES `modules` (`module_id`)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

INSERT IGNORE INTO `module_program` (`module_id`, `program_name`)
SELECT `module_id`, 'Information Security'
FROM `modules`
WHERE `module_code` IN ('CS1010', 'ICT2216', 'INF1008');

INSERT IGNORE INTO `module_program` (`module_id`, `program_name`)
SELECT `module_id`, 'Software Engineering'
FROM `modules`
WHERE `module_code` = 'INF1009';
