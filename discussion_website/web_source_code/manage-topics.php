<?php
declare(strict_types=1);

require_once __DIR__ . '/includes/config.php';

require_authenticated();
require_permission('topics', 'read');

$isModeratorManager = can('topics', 'create');
$error = '';
$success = '';

if ($isModeratorManager && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $action = $_POST['action'] ?? '';

    if ($action === 'create') {
        $moduleId = (int) ($_POST['module_id'] ?? 0);
        $name = trim($_POST['topic_name'] ?? '');
        if ($moduleId <= 0 || $name === '') {
            $error = 'Module and topic name are required.';
        } else {
            create_topic($moduleId, (int) current_user_id(), $name);
            $success = 'Topic created.';
        }
    } elseif ($action === 'update') {
        $topicId = (int) ($_POST['topic_id'] ?? 0);
        $name = trim($_POST['topic_name'] ?? '');
        $topic = get_topic_by_id($topicId);
        if ($topic === null || $name === '') {
            $error = 'Invalid topic.';
        } else {
            require_modify_record('topics', (int) $topic['user_id']);
            update_topic($topicId, $name);
            $success = 'Topic updated.';
        }
    } elseif ($action === 'delete') {
        $topicId = (int) ($_POST['topic_id'] ?? 0);
        $topic = get_topic_by_id($topicId);
        if ($topic === null) {
            $error = 'Invalid topic.';
        } else {
            require_delete_record('topics', (int) $topic['user_id']);
            delete_topic($topicId);
            $success = 'Topic deleted.';
        }
    }
}

$moduleFilter = isset($_GET['module_id']) ? (int) $_GET['module_id'] : null;
$modules = get_all_modules();
$topics = get_all_topics($moduleFilter ?: null);

$pageTitle = 'Topics';
$showNav = true;

require __DIR__ . '/includes/header.php';
?>
<main class="page-main">
    <div class="container">
        <div class="page-header-row">
            <h1>Topics</h1>
            <?php if (can('threads', 'create')): ?>
                <a href="new-post.php" class="btn btn-primary btn-sm">+ New Post</a>
            <?php endif; ?>
        </div>

        <p class="thread-excerpt">
            <?= $isModeratorManager
                ? 'Moderators can create, edit, and delete topics. Students can view topics only.'
                : 'Browse topics by module. Select a topic when creating a new post.' ?>
        </p>

        <?php if ($error !== ''): ?>
            <div class="alert alert-error"><?= e($error) ?></div>
        <?php endif; ?>
        <?php if ($success !== ''): ?>
            <div class="alert alert-success"><?= e($success) ?></div>
        <?php endif; ?>

        <form class="filters-bar" method="get" action="manage-topics.php">
            <div class="filter-select">
                <label for="module_id">Filter by module</label>
                <select id="module_id" name="module_id" onchange="this.form.submit()">
                    <option value="">All modules</option>
                    <?php foreach ($modules as $module): ?>
                        <option value="<?= (int) $module['id'] ?>" <?= $moduleFilter === (int) $module['id'] ? ' selected' : '' ?>>
                            <?= e($module['name']) ?>
                        </option>
                    <?php endforeach; ?>
                </select>
            </div>
        </form>

        <div class="thread-list">
            <?php if (count($topics) === 0): ?>
                <p class="thread-excerpt">No topics yet.</p>
            <?php else: ?>
                <?php foreach ($topics as $topic): ?>
                    <article class="thread-card">
                        <h2 style="margin:0 0 .35rem;font-size:1rem;"><?= e($topic['name']) ?></h2>
                        <p class="thread-excerpt" style="margin:0;">
                            Module: <?= e($topic['module_name']) ?> · Created by <?= e($topic['author']) ?> · Created at: <?= e($topic['created_at']) ?>
                        </p>
                        <?php if ($isModeratorManager): ?>
                            <form method="post" style="margin-top:.75rem;display:flex;gap:.5rem;flex-wrap:wrap;">
                                <input type="hidden" name="action" value="update">
                                <input type="hidden" name="topic_id" value="<?= (int) $topic['id'] ?>">
                                <input type="text" name="topic_name" value="<?= e($topic['name']) ?>" maxlength="128" style="flex:1;min-width:180px;">
                                <button type="submit" class="btn btn-primary btn-sm">Rename</button>
                            </form>
                            <form method="post" style="margin-top:.5rem;" onsubmit="return confirm('Delete this topic and all its threads?');">
                                <input type="hidden" name="action" value="delete">
                                <input type="hidden" name="topic_id" value="<?= (int) $topic['id'] ?>">
                                <button type="submit" class="btn btn-secondary btn-sm">Delete</button>
                            </form>
                        <?php endif; ?>
                    </article>
                <?php endforeach; ?>
            <?php endif; ?>
        </div>

        <?php if ($isModeratorManager): ?>
            <div class="card" style="margin-top:2rem;">
                <h2 style="margin-top:0;font-size:1.1rem;">Create Topic</h2>
                <form method="post">
                    <input type="hidden" name="action" value="create">
                    <div class="form-group">
                        <label for="create_module_id">Module</label>
                        <select id="create_module_id" name="module_id" required>
                            <option value="">Select module...</option>
                            <?php foreach ($modules as $module): ?>
                                <option value="<?= (int) $module['id'] ?>"><?= e($module['name']) ?></option>
                            <?php endforeach; ?>
                        </select>
                    </div>
                    <div class="form-group">
                        <label for="create_topic_name">Topic name</label>
                        <input type="text" id="create_topic_name" name="topic_name" maxlength="128" required>
                    </div>
                    <button type="submit" class="btn btn-primary btn-sm">Create Topic</button>
                </form>
            </div>
        <?php endif; ?>
    </div>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
