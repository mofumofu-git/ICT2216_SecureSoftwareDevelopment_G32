<?php
declare(strict_types=1);
require_once __DIR__ . '/includes/config.php';
require_admin();

$error   = '';
$success = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    verify_csrf();
    $action = $_POST['action'] ?? '';

    if ($action === 'delete_thread') {
        $id = (int) ($_POST['thread_id'] ?? 0);
        try {
            site_run('DELETE FROM threads WHERE thread_id = ?', [$id]);
            $success = 'Thread deleted.';
        } catch (Throwable $ex) {
            $error = 'Could not delete thread: ' . $ex->getMessage();
        }

    } elseif ($action === 'delete_comment') {
        $id = (int) ($_POST['comment_id'] ?? 0);
        try {
            site_run('UPDATE comments SET is_deleted = 1 WHERE comment_id = ?', [$id]);
            $success = 'Comment marked as deleted.';
        } catch (Throwable $ex) {
            $error = 'Could not delete comment: ' . $ex->getMessage();
        }
    }
}

$threads = site_all(
    'SELECT t.thread_id, t.thread_name AS title, t.thread_contents AS body,
            t.created_at, u.user_name AS author,
            top.topic_name, m.module_name,
            (SELECT COUNT(*) FROM comments c WHERE c.thread_id = t.thread_id) AS reply_count
     FROM threads t
     JOIN users   u   ON t.user_id    = u.user_id
     JOIN topics  top ON t.topic_id   = top.topic_id
     JOIN modules m   ON top.module_id = m.module_id
     ORDER BY t.created_at DESC'
);

$comments = site_all(
    'SELECT c.comment_id, c.comment_contents AS body, c.created_at, c.is_deleted,
            u.user_name AS author,
            t.thread_name AS thread_title, t.thread_id
     FROM comments c
     JOIN users   u ON c.user_id   = u.user_id
     JOIN threads t ON c.thread_id = t.thread_id
     ORDER BY c.created_at DESC'
);

$pageTitle = 'Content Moderation';
require __DIR__ . '/includes/header.php';
?>
<main class="page-main">
    <div class="container">
        <h1>Content Moderation</h1>

        <?php if ($error   !== ''): ?><div class="alert alert-error"><?= e($error) ?></div><?php endif; ?>
        <?php if ($success !== ''): ?><div class="alert alert-success"><?= e($success) ?></div><?php endif; ?>

        <!-- Threads -->
        <section style="margin-bottom:3rem;">
            <h2>Threads (<?= count($threads) ?>)</h2>
            <?php if (count($threads) === 0): ?>
                <p class="muted">No threads.</p>
            <?php else: ?>
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Title</th>
                            <th>Author</th>
                            <th>Module / Topic</th>
                            <th>Posted</th>
                            <th>Replies</th>
                            <th>Action</th>
                        </tr>
                    </thead>
                    <tbody>
                    <?php foreach ($threads as $th): ?>
                        <tr>
                            <td><?= e($th['title']) ?></td>
                            <td><?= e($th['author']) ?></td>
                            <td><?= e($th['module_name']) ?> / <?= e($th['topic_name']) ?></td>
                            <td><?= e($th['created_at']) ?></td>
                            <td><?= (int) $th['reply_count'] ?></td>
                            <td>
                                <form method="post" action="content.php"
                                      onsubmit="return confirm('Delete this thread and all its comments?')">
                                    <input type="hidden" name="action"     value="delete_thread">
                                    <input type="hidden" name="thread_id"  value="<?= (int) $th['thread_id'] ?>">
                                    <input type="hidden" name="csrf_token" value="<?= e(csrf_token()) ?>">
                                    <button type="submit" class="btn-danger-sm">Delete</button>
                                </form>
                            </td>
                        </tr>
                    <?php endforeach; ?>
                    </tbody>
                </table>
            <?php endif; ?>
        </section>

        <!-- Comments -->
        <section>
            <h2>Comments (<?= count($comments) ?>)</h2>
            <?php if (count($comments) === 0): ?>
                <p class="muted">No comments.</p>
            <?php else: ?>
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Comment</th>
                            <th>Author</th>
                            <th>Thread</th>
                            <th>Posted</th>
                            <th>Action</th>
                        </tr>
                    </thead>
                    <tbody>
                    <?php foreach ($comments as $c):
                        $deleted = (bool) $c['is_deleted'];
                    ?>
                        <tr<?= $deleted ? ' style="opacity:0.6;"' : '' ?>>
                            <td class="comment-preview">
                                <?php if ($deleted): ?>
                                    <em style="color:#6b7280;">[deleted]</em>
                                <?php else: ?>
                                    <?= e(mb_strimwidth($c['body'], 0, 80, '…')) ?>
                                <?php endif; ?>
                            </td>
                            <td><?= e($c['author']) ?></td>
                            <td><?= e(mb_strimwidth($c['thread_title'], 0, 40, '…')) ?></td>
                            <td><?= e($c['created_at']) ?></td>
                            <td>
                                <?php if ($deleted): ?>
                                    <span class="muted" style="font-size:0.8rem;">Deleted</span>
                                <?php else: ?>
                                    <form method="post" action="content.php"
                                          onsubmit="return confirm('Delete this comment?')">
                                        <input type="hidden" name="action"     value="delete_comment">
                                        <input type="hidden" name="comment_id" value="<?= (int) $c['comment_id'] ?>">
                                        <input type="hidden" name="csrf_token" value="<?= e(csrf_token()) ?>">
                                        <button type="submit" class="btn-danger-sm">Delete</button>
                                    </form>
                                <?php endif; ?>
                            </td>
                        </tr>
                    <?php endforeach; ?>
                    </tbody>
                </table>
            <?php endif; ?>
        </section>
    </div>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
