<?php
declare(strict_types=1);

function get_threads(?int $moduleId = null, ?string $search = null): array
{
    $sql = 'SELECT t.thread_id AS id, t.thread_name AS title, t.thread_contents AS body,
                   t.topic_id, t.user_id AS author_id, u.user_name AS author,
                   t.created_at, top.topic_name, m.module_id, m.module_name,
                   t.likes_count, t.dislikes_count, t.is_reported,
                   u.is_moderator AS author_is_moderator,
                   u.enrolled_program AS author_program,
                   u.cohort AS author_cohort,
                   (SELECT COUNT(*) FROM comments c WHERE c.thread_id = t.thread_id) AS reply_count
            FROM threads t
            JOIN users   u   ON t.user_id   = u.user_id
            JOIN topics  top ON t.topic_id  = top.topic_id
            JOIN modules m   ON top.module_id = m.module_id
            WHERE 1=1';
    $params = [];

    if ($moduleId !== null) {
        $sql     .= ' AND m.module_id = ?';
        $params[] = $moduleId;
    }

    if ($search !== null && $search !== '') {
        $sql     .= ' AND (t.thread_name LIKE ? OR t.thread_contents LIKE ?)';
        $like     = '%' . $search . '%';
        $params[] = $like;
        $params[] = $like;
    }

    $sql .= ' ORDER BY t.thread_id DESC';

    return array_map('normalize_thread', db_all($sql, $params));
}

function get_thread_by_id(int $id): ?array
{
    $row = db_fetch(
        'SELECT t.thread_id AS id, t.thread_name AS title, t.thread_contents AS body,
                t.topic_id, t.user_id AS author_id, u.user_name AS author,
                t.created_at, top.topic_name, m.module_id, m.module_name,
                t.likes_count, t.dislikes_count, t.is_reported,
                u.is_moderator AS author_is_moderator,
                u.enrolled_program AS author_program,
                u.cohort AS author_cohort,
                (SELECT COUNT(*) FROM comments c WHERE c.thread_id = t.thread_id) AS reply_count
         FROM threads t
         JOIN users   u   ON t.user_id    = u.user_id
         JOIN topics  top ON t.topic_id   = top.topic_id
         JOIN modules m   ON top.module_id = m.module_id
         WHERE t.thread_id = ?',
        [$id]
    );

    return $row ? normalize_thread($row) : null;
}

function create_thread(int $topicId, int $userId, string $title, string $body): int
{
    return db_run(
        'INSERT INTO threads (topic_id, user_id, thread_name, thread_contents) VALUES (?, ?, ?, ?)',
        [$topicId, $userId, $title, $body]
    );
}

function update_thread(int $id, string $title, string $body): void
{
    db_run(
        'UPDATE threads SET thread_name = ?, thread_contents = ? WHERE thread_id = ?',
        [$title, $body, $id]
    );
}

function delete_thread(int $id): void
{
    db_run('DELETE FROM threads WHERE thread_id = ?', [$id]);
}

function normalize_thread(array $row): array
{
    $body = (string) $row['body'];

    return [
        'id'          => (int) $row['id'],
        'title'       => $row['title'],
        'body'        => $body,
        'excerpt'     => mb_strlen($body) > 160 ? mb_substr($body, 0, 160) . '...' : $body,
        'author'      => $row['author'],
        'author_id'   => (int) $row['author_id'],
        'initial'     => strtoupper(mb_substr(trim((string) $row['author']), 0, 1)),
        'topic_id'       => (int) $row['topic_id'],
        'topic_name'     => $row['topic_name'],
        'module_id'      => (int) $row['module_id'],
        'module_name'    => $row['module_name'],
        'reply_count'    => (int) $row['reply_count'],
        'created_at'     => $row['created_at'],
        'likes_count'      => (int)  ($row['likes_count']         ?? 0),
        'dislikes_count'   => (int)  ($row['dislikes_count']      ?? 0),
        'is_reported'      => (bool) ($row['is_reported']         ?? false),
        'author_is_moderator' => (bool) ($row['author_is_moderator'] ?? false),
        'author_program'   => (string) ($row['author_program']    ?? ''),
        'author_cohort'    => (string) ($row['author_cohort']     ?? ''),
    ];
}
