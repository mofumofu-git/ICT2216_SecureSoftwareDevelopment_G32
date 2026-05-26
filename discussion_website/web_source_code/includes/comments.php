<?php

// <!-- php file containing database logics and data formatting -->

declare(strict_types=1);

function get_comments_for_thread(int $threadId): array
{
    // Current user id (0 when guest — matches no real user_id, so JOINs return NULL)
    $userId = (int) (current_user_id() ?? 0);

    $rows = db_all(
        'SELECT c.comment_id AS id, c.thread_id, c.user_id, c.reply_comment_id,
                c.comment_contents AS body, c.created_at, c.is_deleted,
                c.likes_count, c.dislikes_count, c.is_reported,
                u.user_name AS author,
                u.is_moderator, u.enrolled_program, u.cohort,
                COALESCE(uv.vote, 0) AS user_vote,
                CASE WHEN ur.report_id IS NOT NULL THEN 1 ELSE 0 END AS user_has_reported
         FROM comments c
         JOIN  users      u  ON c.user_id    = u.user_id
         LEFT JOIN user_votes uv
               ON uv.target_type = \'comment\'
              AND uv.target_id   = c.comment_id
              AND uv.user_id     = ?
         LEFT JOIN reports ur
               ON ur.target_type = \'comment\'
              AND ur.target_id   = c.comment_id
              AND ur.user_id     = ?
              AND ur.is_resolved = 0
         WHERE c.thread_id = ?
         ORDER BY c.comment_id ASC',
        [$userId, $userId, $threadId]
    );

    return array_map(static function (array $row): array {
        $deleted = (bool) $row['is_deleted'];
        return [
            'id'               => (int) $row['id'],
            'thread_id'        => (int) $row['thread_id'],
            'user_id'          => (int) $row['user_id'],
            'reply_to_id'      => (int) $row['reply_comment_id'],
            'author'           => $deleted ? '[deleted]' : $row['author'],
            'initial'          => $deleted ? '?' : strtoupper(mb_substr(trim((string) $row['author']), 0, 1)),
            'body'             => $deleted ? '[this comment has been deleted]' : $row['body'],
            'created_at'       => $row['created_at'],
            'is_deleted'       => $deleted,
            'likes_count'       => $deleted ? 0     : (int)    $row['likes_count'],
            'dislikes_count'    => $deleted ? 0     : (int)    $row['dislikes_count'],
            'user_vote'         => $deleted ? 0     : (int)    $row['user_vote'],
            'user_has_reported' => $deleted ? false : (bool)   $row['user_has_reported'],
            'is_moderator'      => $deleted ? false : (bool)   $row['is_moderator'],
            'enrolled_program'  => $deleted ? ''    : (string) $row['enrolled_program'],
            'cohort'            => $deleted ? ''    : (string) $row['cohort'],
        ];
    }, $rows);
}

function get_comment_by_id(int $id): ?array
{
    $row = db_fetch(
        'SELECT comment_id AS id, thread_id, user_id, reply_comment_id,
                comment_contents AS body, is_deleted
         FROM comments WHERE comment_id = ?',
        [$id]
    );

    if ($row === null) return null;

    return [
        'id'          => (int) $row['id'],
        'thread_id'   => (int) $row['thread_id'],
        'user_id'     => (int) $row['user_id'],
        'reply_to_id' => (int) $row['reply_comment_id'],
        'body'        => $row['body'],
        'is_deleted'  => (bool) $row['is_deleted'],
    ];
}

function create_comment(int $threadId, int $userId, string $body, int $replyToId = 0): int
{
    return db_run(
        'INSERT INTO comments (thread_id, user_id, comment_contents, reply_comment_id) VALUES (?, ?, ?, ?)',
        [$threadId, $userId, $body, $replyToId]
    );
}

function build_comment_tree(array $flat): array
{
    // Group all comments by their parent ID (0 = root)
    $grouped = [];
    foreach ($flat as $comment) {
        $grouped[$comment['reply_to_id']][] = $comment;
    }

    // Recursively attach children to each node
    $attach = static function (array $nodes) use (&$attach, &$grouped): array {
        foreach ($nodes as &$node) {
            $node['children'] = $attach($grouped[$node['id']] ?? []);
        }
        return $nodes;
    };

    return $attach($grouped[0] ?? []);
}

function update_comment(int $id, string $body): void
{
    db_run('UPDATE comments SET comment_contents = ? WHERE comment_id = ?', [$body, $id]);
}

## Soft-delete: preserve the row so nested replies stay in the tree
function delete_comment(int $id): void
{
    db_run('UPDATE comments SET is_deleted = 1 WHERE comment_id = ?', [$id]);
}
