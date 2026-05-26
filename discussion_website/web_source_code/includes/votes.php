<?php
declare(strict_types=1);

// ── Votes ─────────────────────────────────────────────────────────────────────

/**
 * Returns the current user's vote on a target: 1 (like), -1 (dislike), 0 (none).
 */
function get_user_vote(string $type, int $targetId): int
{
    if (!is_authenticated()) return 0;
    $row = db_fetch(
        'SELECT vote FROM user_votes WHERE user_id = ? AND target_type = ? AND target_id = ?',
        [(int) current_user_id(), $type, $targetId]
    );
    return $row ? (int) $row['vote'] : 0;
}

/**
 * Cast or toggle a vote (1 = like, -1 = dislike).
 *
 * - No existing vote  → insert + increment counter
 * - Same vote again   → delete (toggle off) + decrement counter
 * - Different vote    → update + swap counters
 */
function cast_vote(string $type, int $targetId, int $vote): void
{
    $userId   = (int) current_user_id();
    $existing = db_fetch(
        'SELECT vote FROM user_votes WHERE user_id = ? AND target_type = ? AND target_id = ?',
        [$userId, $type, $targetId]
    );

    $table = $type === 'thread' ? 'threads' : 'comments';
    $pkCol = $type === 'thread' ? 'thread_id' : 'comment_id';

    if ($existing === null) {
        // First vote — insert and bump counter
        db_run(
            'INSERT INTO user_votes (user_id, target_type, target_id, vote) VALUES (?, ?, ?, ?)',
            [$userId, $type, $targetId, $vote]
        );
        $col = $vote === 1 ? 'likes_count' : 'dislikes_count';
        db_run("UPDATE `$table` SET `$col` = `$col` + 1 WHERE `$pkCol` = ?", [$targetId]);

    } elseif ((int) $existing['vote'] === $vote) {
        // Same vote again — toggle off
        db_run(
            'DELETE FROM user_votes WHERE user_id = ? AND target_type = ? AND target_id = ?',
            [$userId, $type, $targetId]
        );
        $col = $vote === 1 ? 'likes_count' : 'dislikes_count';
        db_run("UPDATE `$table` SET `$col` = GREATEST(0, `$col` - 1) WHERE `$pkCol` = ?", [$targetId]);

    } else {
        // Switching vote — update row and swap counters
        db_run(
            'UPDATE user_votes SET vote = ? WHERE user_id = ? AND target_type = ? AND target_id = ?',
            [$vote, $userId, $type, $targetId]
        );
        $addCol = $vote === 1 ? 'likes_count' : 'dislikes_count';
        $subCol = $vote === 1 ? 'dislikes_count' : 'likes_count';
        db_run(
            "UPDATE `$table`
             SET `$addCol` = `$addCol` + 1,
                 `$subCol` = GREATEST(0, `$subCol` - 1)
             WHERE `$pkCol` = ?",
            [$targetId]
        );
    }
}

// ── Reports ───────────────────────────────────────────────────────────────────

/**
 * Returns true if the current user has an open (unresolved) report on this target.
 */
function has_reported(string $type, int $targetId): bool
{
    if (!is_authenticated()) return false;
    $row = db_fetch(
        'SELECT report_id FROM reports
         WHERE user_id = ? AND target_type = ? AND target_id = ? AND is_resolved = 0',
        [(int) current_user_id(), $type, $targetId]
    );
    return $row !== null;
}

/**
 * Submit a report for the current user.
 *
 * - If an open report from this user already exists → returns false (no duplicate).
 * - If a previously-resolved report exists → re-opens it with the new reason.
 * - Otherwise inserts a new report row and flags the target as reported.
 *
 * @return bool  true on success, false when a duplicate open report exists
 */
function submit_report(string $type, int $targetId, string $reason): bool
{
    $userId   = (int) current_user_id();
    $existing = db_fetch(
        'SELECT report_id, is_resolved
         FROM reports WHERE user_id = ? AND target_type = ? AND target_id = ?',
        [$userId, $type, $targetId]
    );

    if ($existing !== null && !(bool) $existing['is_resolved']) {
        // Already has an open report from this user
        return false;
    }

    if ($existing !== null) {
        // Previously resolved — re-open with the new reason
        db_run(
            'UPDATE reports SET reason = ?, is_resolved = 0, created_at = CURRENT_TIMESTAMP
             WHERE report_id = ?',
            [$reason, (int) $existing['report_id']]
        );
    } else {
        db_run(
            'INSERT INTO reports (user_id, target_type, target_id, reason) VALUES (?, ?, ?, ?)',
            [$userId, $type, $targetId, $reason]
        );
    }

    // Flag the target row so admins can spot it quickly
    $table = $type === 'thread' ? 'threads' : 'comments';
    $pkCol = $type === 'thread' ? 'thread_id' : 'comment_id';
    db_run("UPDATE `$table` SET `is_reported` = 1 WHERE `$pkCol` = ?", [$targetId]);

    return true;
}
