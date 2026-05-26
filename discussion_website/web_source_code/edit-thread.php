<?php
declare(strict_types=1);

require_once __DIR__ . '/includes/config.php';

require_authenticated();
require_permission('threads', 'update');

$threadId = (int) ($_GET['id'] ?? $_POST['id'] ?? 0);
$thread = get_thread_by_id($threadId);
$error = '';

if ($thread === null) {
    http_response_code(404);
    exit('Thread not found.');
}

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $action = $_POST['action'] ?? 'update';

    if ($action === 'delete') {
        require_delete_record('threads', (int) $thread['author_id']);
        delete_thread($threadId);
        header('Location: discussions.php');
        exit;
    }

    require_modify_record('threads', (int) $thread['author_id']);

    $title = trim($_POST['title'] ?? '');
    $body = trim($_POST['body'] ?? '');

    if ($title === '' || mb_strlen($title) > 128) {
        $error = 'Title is required (max 128 characters).';
    } elseif ($body === '' || mb_strlen($body) > 2048) {
        $error = 'Content is required (max 2048 characters).';
    } else {
        update_thread($threadId, $title, $body);
        header('Location: thread.php?id=' . $threadId);
        exit;
    }
} else {
    require_modify_record('threads', (int) $thread['author_id']);
}

$pageTitle = 'Edit Post';
$showNav = true;

require __DIR__ . '/includes/header.php';
?>
<main class="page-main">
    <div class="container narrow">
        <a href="thread.php?id=<?= $threadId ?>" class="back-link">&larr; Back to thread</a>
        <div class="card" style="margin-top:1rem;">
            <h1>Edit Post</h1>
            <?php if ($error !== ''): ?>
                <div class="alert alert-error"><?= e($error) ?></div>
            <?php endif; ?>
            <form method="post" action="edit-thread.php">
                <input type="hidden" name="id" value="<?= $threadId ?>">
                <input type="hidden" name="action" value="update">
                <div class="form-group">
                    <label for="title">Title</label>
                    <input type="text" id="title" name="title" maxlength="128" required value="<?= e($thread['title']) ?>">
                </div>
                <div class="form-group">
                    <label for="body">Content</label>
                    <textarea id="body" name="body" rows="8" maxlength="2048" required><?= e($thread['body']) ?></textarea>
                </div>
                <button type="submit" class="btn btn-primary">Save Changes</button>
            </form>
            <?php if (can_delete_record('threads', (int) $thread['author_id'])): ?>
                <form method="post" action="edit-thread.php" style="margin-top:1rem;" onsubmit="return confirm('Delete this post and all its comments?');">
                    <input type="hidden" name="id" value="<?= $threadId ?>">
                    <input type="hidden" name="action" value="delete">
                    <button type="submit" class="btn btn-secondary">Delete Post</button>
                </form>
            <?php endif; ?>
        </div>
    </div>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
