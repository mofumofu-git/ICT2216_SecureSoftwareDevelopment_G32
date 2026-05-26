<?php
declare(strict_types=1);

require_once __DIR__ . '/includes/config.php';

require_authenticated();
require_permission('threads', 'create');

$error = '';
$success = '';

if (isset($_GET['module_id']) && isset($_GET['format']) && $_GET['format'] === 'json') {
    header('Content-Type: application/json');
    $moduleId = (int) $_GET['module_id'];
    echo json_encode(get_topics_by_module($moduleId));
    exit;
}

$modules = get_all_modules();
$selectedModuleId = (int) ($_POST['module_id'] ?? $_GET['module_id'] ?? 0);
$topics = $selectedModuleId > 0 ? get_topics_by_module($selectedModuleId) : [];

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $action = $_POST['action'] ?? 'create_thread';

    if ($action === 'create_topic' && can('topics', 'create')) {
        $moduleId = (int) ($_POST['module_id'] ?? 0);
        $topicName = trim($_POST['topic_name'] ?? '');

        if ($moduleId <= 0 || $topicName === '') {
            $error = 'Module and topic name are required.';
        } else {
            try {
                create_topic($moduleId, (int) current_user_id(), $topicName);
                $success = 'Topic created. You can now post under it.';
                $selectedModuleId = $moduleId;
                $topics = get_topics_by_module($moduleId);
            } catch (Throwable $e) {
                $error = 'Could not create topic. Please try again.';
            }
        }
    } else {
        $topicId = (int) ($_POST['topic_id'] ?? 0);
        $title = trim($_POST['title'] ?? '');
        $body = trim($_POST['body'] ?? '');

        if ($topicId <= 0) {
            $error = 'Please select a topic for your post.';
        } elseif ($title === '' || mb_strlen($title) > 128) {
            $error = 'Title is required and must be 128 characters or fewer.';
        } elseif ($body === '' || mb_strlen($body) > 2048) {
            $error = 'Post content is required and must be 2048 characters or fewer.';
        } else {
            $topic = get_topic_by_id($topicId);
            if ($topic === null) {
                $error = 'Selected topic does not exist.';
            } else {
                try {
                    $threadId = create_thread($topicId, (int) current_user_id(), $title, $body);
                    header('Location: thread.php?id=' . $threadId);
                    exit;
                } catch (Throwable $e) {
                    $error = 'Could not create post. Please try again.';
                }
            }
        }
    }
}

$pageTitle = 'New Post';
$showNav = true;
$extraScripts = ['assets/js/new-post.js'];

require __DIR__ . '/includes/header.php';
?>
<main class="page-main">
    <div class="container narrow">
        <a href="discussions.php" class="back-link">&larr; Back to Discussions</a>

        <div class="card" style="margin-top:1rem;">
            <h1 style="margin-top:0;">Create New Post</h1>
            <p class="login-subtitle" style="text-align:left;margin-bottom:1.5rem;">
                Posts belong to a <strong>topic</strong> within a <strong>module</strong>.
            </p>

            <?php if ($error !== ''): ?>
                <div class="alert alert-error" role="alert"><?= e($error) ?></div>
            <?php endif; ?>
            <?php if ($success !== ''): ?>
                <div class="alert alert-success" role="status"><?= e($success) ?></div>
            <?php endif; ?>

            <?php if (count($modules) === 0): ?>
                <p>No modules exist yet. Ask an administrator to add modules to the database.</p>
            <?php elseif (count($topics) === 0 && $selectedModuleId === 0): ?>
                <p class="thread-excerpt">Select a module below to see available topics.</p>
            <?php elseif (count($topics) === 0): ?>
                <div class="alert alert-error" role="alert">
                    No topics in this module yet.
                    <?php if (can('topics', 'create')): ?>
                        Create one using the form below.
                    <?php else: ?>
                        Ask a moderator to create a topic before posting.
                    <?php endif; ?>
                </div>
            <?php endif; ?>

            <form method="post" action="new-post.php" id="new-post-form">
                <input type="hidden" name="action" value="create_thread">

                <div class="form-group">
                    <label for="module_id">Module</label>
                    <select id="module_id" name="module_id" required>
                        <option value="">Select module...</option>
                        <?php foreach ($modules as $module): ?>
                            <option
                                value="<?= (int) $module['id'] ?>"
                                <?= $selectedModuleId === (int) $module['id'] ? ' selected' : '' ?>
                            >
                                <?= e($module['name']) ?>
                            </option>
                        <?php endforeach; ?>
                    </select>
                </div>

                <div class="form-group">
                    <label for="topic_id">Topic</label>
                    <select id="topic_id" name="topic_id" required <?= count($topics) === 0 ? 'disabled' : '' ?>>
                        <option value="">Select topic...</option>
                        <?php foreach ($topics as $topic): ?>
                            <option
                                value="<?= (int) $topic['id'] ?>"
                                <?= (int) ($_POST['topic_id'] ?? 0) === (int) $topic['id'] ? ' selected' : '' ?>
                            >
                                <?= e($topic['name']) ?>
                            </option>
                        <?php endforeach; ?>
                    </select>
                </div>

                <div class="form-group">
                    <label for="title">Title</label>
                    <input
                        type="text"
                        id="title"
                        name="title"
                        maxlength="128"
                        required
                        value="<?= e($_POST['title'] ?? '') ?>"
                        placeholder="e.g. Help with Loop Logic in Assignment 3?"
                    >
                </div>

                <div class="form-group">
                    <label for="body">Content</label>
                    <textarea
                        id="body"
                        name="body"
                        rows="8"
                        maxlength="2048"
                        required
                        placeholder="Share your question or discussion..."
                    ><?= e($_POST['body'] ?? '') ?></textarea>
                </div>

                <button type="submit" class="btn btn-primary" <?= count($topics) === 0 ? 'disabled' : '' ?>>
                    Publish Post
                </button>
            </form>

            <?php if (can('topics', 'create')): ?>
                <hr style="margin:2rem 0;border:none;border-top:1px solid #e5e7eb;">
                <h2 style="font-size:1.1rem;">Create Topic (Moderator)</h2>
                <p class="login-subtitle" style="text-align:left;">Students can only view topics; moderators can add new ones.</p>
                <form method="post" action="new-post.php">
                    <input type="hidden" name="action" value="create_topic">
                    <div class="form-group">
                        <label for="topic_module_id">Module</label>
                        <select id="topic_module_id" name="module_id" required>
                            <option value="">Select module...</option>
                            <?php foreach ($modules as $module): ?>
                                <option value="<?= (int) $module['id'] ?>"><?= e($module['name']) ?></option>
                            <?php endforeach; ?>
                        </select>
                    </div>
                    <div class="form-group">
                        <label for="topic_name">Topic Name</label>
                        <input type="text" id="topic_name" name="topic_name" maxlength="128" required>
                    </div>
                    <button type="submit" class="btn btn-primary btn-sm">Create Topic</button>
                </form>
            <?php endif; ?>
        </div>
    </div>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
