<?php
declare(strict_types=1);

function get_all_modules(): array
{
    return db_all(
        'SELECT m.module_id AS id, m.module_name AS name,
                GROUP_CONCAT(u.user_name ORDER BY u.user_name SEPARATOR ", ") AS moderator_names
         FROM modules m
         LEFT JOIN module_moderator ms ON ms.module_id = m.module_id
         LEFT JOIN users u         ON u.user_id    = ms.user_id
         GROUP BY m.module_id, m.module_name
         ORDER BY m.module_name'
    );
}

function get_module_by_id(int $id): ?array
{
    return db_fetch(
        'SELECT m.module_id AS id, m.module_name AS name,
                GROUP_CONCAT(u.user_name ORDER BY u.user_name SEPARATOR ", ") AS moderator_names
         FROM modules m
         LEFT JOIN module_moderator ms ON ms.module_id = m.module_id
         LEFT JOIN users u         ON u.user_id    = ms.user_id
         WHERE m.module_id = ?
         GROUP BY m.module_id, m.module_name',
        [$id]
    );
}

function module_display_name(array $module): string
{
    return $module['name'];
}

function get_all_topics(?int $moduleId = null): array
{
    $sql    = 'SELECT t.topic_id AS id, t.module_id, t.user_id, t.topic_name AS name,
                      t.created_at, m.module_name, u.user_name AS author
               FROM topics t
               JOIN modules m ON t.module_id = m.module_id
               JOIN users u   ON t.user_id   = u.user_id';
    $params = [];

    if ($moduleId !== null) {
        $sql   .= ' WHERE t.module_id = ?';
        $params[] = $moduleId;
    }

    $sql .= ' ORDER BY m.module_name, t.topic_name';
    return db_all($sql, $params);
}

function get_topics_by_module(int $moduleId): array
{
    return db_all(
        'SELECT topic_id AS id, topic_name AS name FROM topics WHERE module_id = ? ORDER BY topic_name',
        [$moduleId]
    );
}

function get_topic_by_id(int $id): ?array
{
    return db_fetch(
        'SELECT topic_id AS id, module_id, user_id, topic_name AS name FROM topics WHERE topic_id = ?',
        [$id]
    );
}

function create_topic(int $moduleId, int $userId, string $name): int
{
    return db_run(
        'INSERT INTO topics (module_id, user_id, topic_name) VALUES (?, ?, ?)',
        [$moduleId, $userId, $name]
    );
}

function update_topic(int $id, string $name): void
{
    db_run('UPDATE topics SET topic_name = ? WHERE topic_id = ?', [$name, $id]);
}

function delete_topic(int $id): void
{
    db_run('DELETE FROM topics WHERE topic_id = ?', [$id]);
}
