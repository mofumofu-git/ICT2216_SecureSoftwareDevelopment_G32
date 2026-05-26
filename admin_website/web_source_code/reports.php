<?php
declare(strict_types=1);
require_once __DIR__ . '/includes/config.php';
require_admin();

$error   = '';
$success = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    verify_csrf();
    $action   = $_POST['action']    ?? '';
    $reportId = (int) ($_POST['report_id'] ?? 0);

    $report = $reportId > 0
        ? site_fetch('SELECT * FROM reports WHERE report_id = ?', [$reportId])
        : null;

    if ($report === null && $action !== '') {
        $error = 'Report not found.';

    } elseif ($action === 'dismiss') {
        // Mark this report resolved; clear is_reported flag if no more open reports remain
        site_run('UPDATE reports SET is_resolved = 1 WHERE report_id = ?', [$reportId]);

        $remaining = site_fetch(
            'SELECT COUNT(*) AS cnt FROM reports
             WHERE target_type = ? AND target_id = ? AND is_resolved = 0',
            [$report['target_type'], (int) $report['target_id']]
        );
        if ((int) ($remaining['cnt'] ?? 0) === 0) {
            $tbl = $report['target_type'] === 'thread' ? 'threads' : 'comments';
            $pk  = $report['target_type'] === 'thread' ? 'thread_id' : 'comment_id';
            site_run("UPDATE `$tbl` SET is_reported = 0 WHERE `$pk` = ?", [(int) $report['target_id']]);
        }
        $success = 'Report dismissed.';

    } elseif ($action === 'delete_thread') {
        if ($report['target_type'] !== 'thread') {
            $error = 'Invalid action for this report type.';
        } else {
            $threadId = (int) $report['target_id'];
            // Resolve all reports for this thread and its comments
            site_run(
                'UPDATE reports SET is_resolved = 1
                 WHERE target_type = \'thread\' AND target_id = ?',
                [$threadId]
            );
            site_run(
                'UPDATE reports SET is_resolved = 1
                 WHERE target_type = \'comment\'
                   AND target_id IN (SELECT comment_id FROM comments WHERE thread_id = ?)',
                [$threadId]
            );
            // Delete comments first (FK prevents deleting thread while comments exist)
            site_run('DELETE FROM comments WHERE thread_id = ?', [$threadId]);
            // Delete thread
            site_run('DELETE FROM threads WHERE thread_id = ?', [$threadId]);
            $success = 'Thread deleted and all related reports resolved.';
        }

    } elseif ($action === 'delete_comment') {
        if ($report['target_type'] !== 'comment') {
            $error = 'Invalid action for this report type.';
        } else {
            $commentId = (int) $report['target_id'];
            // Resolve all reports for this comment
            site_run(
                'UPDATE reports SET is_resolved = 1
                 WHERE target_type = \'comment\' AND target_id = ?',
                [$commentId]
            );
            // Soft-delete so the comment tree stays intact
            site_run(
                'UPDATE comments SET is_deleted = 1, is_reported = 0 WHERE comment_id = ?',
                [$commentId]
            );
            $success = 'Comment deleted and all related reports resolved.';
        }
    }
}

// Fetch all reports with target context in one query
$reports = site_all(
    'SELECT r.report_id, r.target_type, r.target_id, r.reason,
            r.created_at, r.is_resolved,
            u.user_name AS reporter_name,
            t.thread_name  AS thread_title,
            t.thread_id    AS thread_link_id,
            c.comment_contents AS comment_body,
            c.is_deleted   AS comment_is_deleted,
            ct.thread_id   AS comment_thread_id
     FROM reports r
     JOIN users   u  ON r.user_id     = u.user_id
     LEFT JOIN threads  t  ON r.target_type = \'thread\'  AND r.target_id = t.thread_id
     LEFT JOIN comments c  ON r.target_type = \'comment\' AND r.target_id = c.comment_id
     LEFT JOIN threads  ct ON r.target_type = \'comment\' AND c.thread_id = ct.thread_id
     ORDER BY r.is_resolved ASC, r.created_at DESC'
);

$openCount = count(array_filter($reports, fn($r) => !(bool) $r['is_resolved']));

$pageTitle = 'Reports';
require __DIR__ . '/includes/header.php';
?>
<main class="page-main">
<div class="container">

    <h1>Reports <?php if ($openCount > 0): ?><span class="open-count">(<?= $openCount ?> open)</span><?php endif; ?></h1>

    <?php if ($error   !== ''): ?><div class="alert alert-error"><?=   e($error)   ?></div><?php endif; ?>
    <?php if ($success !== ''): ?><div class="alert alert-success"><?= e($success) ?></div><?php endif; ?>

    <?php if (count($reports) === 0): ?>
        <p class="muted">No reports yet.</p>
    <?php else: ?>
    <table class="data-table">
        <thead>
            <tr>
                <th>Type</th>
                <th>Content</th>
                <th>Reporter</th>
                <th>Reason</th>
                <th>Reported At</th>
                <th>Status</th>
                <th>Actions</th>
            </tr>
        </thead>
        <tbody>
        <?php foreach ($reports as $rpt):
            $resolved  = (bool) $rpt['is_resolved'];
            $isThread  = $rpt['target_type'] === 'thread';
            $targetId  = (int) $rpt['target_id'];

            // Build a short content preview
            if ($isThread) {
                $preview  = $rpt['thread_title'] ?? '(deleted)';
                $linkId   = (int) $rpt['thread_link_id'];
            } else {
                $raw      = $rpt['comment_body'] ?? '';
                $deleted  = (bool) ($rpt['comment_is_deleted'] ?? false);
                $preview  = $deleted ? '[deleted]' : mb_strimwidth($raw, 0, 80, '…');
                $linkId   = (int) $rpt['comment_thread_id'];
            }
        ?>
            <tr<?= $resolved ? ' style="opacity:0.55;"' : '' ?>>
                <td>
                    <span class="report-type-badge report-type-<?= e($rpt['target_type']) ?>">
                        <?= $isThread ? 'Thread' : 'Comment' ?>
                    </span>
                </td>
                <td class="report-preview">
                    <?php if ($linkId > 0): ?>
                        <a href="http://localhost/thread.php?id=<?= $linkId ?>" target="_blank" rel="noopener">
                            <?= e($preview) ?>
                        </a>
                    <?php else: ?>
                        <span style="color:#6b7280;"><?= e($preview) ?></span>
                    <?php endif; ?>
                </td>
                <td><?= e($rpt['reporter_name']) ?></td>
                <td class="report-reason"><?= e($rpt['reason']) ?></td>
                <td><?= e($rpt['created_at']) ?></td>
                <td>
                    <?php if ($resolved): ?>
                        <span class="status-resolved">Resolved</span>
                    <?php else: ?>
                        <span class="status-open">Open</span>
                    <?php endif; ?>
                </td>
                <td>
                    <?php if (!$resolved): ?>
                    <div style="display:flex;flex-direction:column;gap:0.35rem;">
                        <!-- Dismiss -->
                        <form method="post" action="reports.php">
                            <input type="hidden" name="action"     value="dismiss">
                            <input type="hidden" name="report_id"  value="<?= (int) $rpt['report_id'] ?>">
                            <input type="hidden" name="csrf_token" value="<?= e(csrf_token()) ?>">
                            <button type="submit" class="btn-action btn-dismiss">Dismiss</button>
                        </form>
                        <!-- Delete content -->
                        <form method="post" action="reports.php"
                              onsubmit="return confirm('Permanently remove this <?= $isThread ? 'thread' : 'comment' ?>?')">
                            <input type="hidden" name="action"    value="<?= $isThread ? 'delete_thread' : 'delete_comment' ?>">
                            <input type="hidden" name="report_id" value="<?= (int) $rpt['report_id'] ?>">
                            <input type="hidden" name="csrf_token" value="<?= e(csrf_token()) ?>">
                            <button type="submit" class="btn-danger-sm">
                                Delete <?= $isThread ? 'Thread' : 'Comment' ?>
                            </button>
                        </form>
                    </div>
                    <?php else: ?>
                        <span class="muted" style="font-size:0.8rem;">—</span>
                    <?php endif; ?>
                </td>
            </tr>
        <?php endforeach; ?>
        </tbody>
    </table>
    <?php endif; ?>

</div>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
