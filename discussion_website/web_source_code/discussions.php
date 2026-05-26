<?php
declare(strict_types=1);

require_once __DIR__ . '/includes/config.php';

require_authenticated();
require_permission('threads', 'read');

$search = trim($_GET['q'] ?? '');
$courseFilter = $_GET['course'] ?? 'all';
$moduleId = $courseFilter !== 'all' ? (int) $courseFilter : null;

try {
    $modules = get_all_modules();
    $threads = get_threads($moduleId, $search !== '' ? $search : null);
} catch (Throwable $e) {
    http_response_code(500);
    $pageTitle = 'Database Error';
    $showNav = true;
    require __DIR__ . '/includes/header.php';
    echo '<main class="page-main"><div class="container narrow">';
    echo '<div class="card error-card"><h1>Database Connection Error</h1>';
    echo '<p>Could not load discussions. Verify <code>config/database.php</code> and that MySQL is running.</p>';
    echo '<p><small>' . e($e->getMessage()) . '</small></p></div></div></main>';
    require __DIR__ . '/includes/footer.php';
    exit;
}

$pageTitle = 'Coursewide Discussions';
$showNav = true;

require __DIR__ . '/includes/header.php';
?>
<main class="page-main">
    <div class="container">
        <div class="page-header-row">
            <h1>Coursewide Discussions</h1>
            <?php if (can('threads', 'create')): ?>
                <a href="new-post.php" class="btn btn-primary btn-sm">+ New Post</a>
            <?php endif; ?>
        </div>

        <form class="filters-bar" method="get" action="discussions.php" role="search">
            <div class="search-wrap">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                    <circle cx="11" cy="11" r="8"></circle>
                    <path d="m21 21-4.35-4.35"></path>
                </svg>
                <input
                    type="search"
                    name="q"
                    placeholder="Search discussions..."
                    value="<?= e($search) ?>"
                    aria-label="Search discussions"
                >
            </div>
            <div class="filter-select">
                <label class="visually-hidden" for="course">Module</label>
                <select id="course" name="course" onchange="this.form.submit()">
                    <option value="all"<?= $courseFilter === 'all' ? ' selected' : '' ?>>All Modules</option>
                    <?php foreach ($modules as $module): ?>
                        <option
                            value="<?= (int) $module['id'] ?>"
                            <?= (string) $courseFilter === (string) $module['id'] ? ' selected' : '' ?>
                        >
                            <?= e(module_display_name($module)) ?>
                        </option>
                    <?php endforeach; ?>
                </select>
            </div>
            <button type="submit" class="btn btn-primary btn-sm">Search</button>
        </form>

        <div class="thread-list">
            <?php if (count($threads) === 0): ?>
                <p class="thread-excerpt">
                    No discussions yet.
                    <?php if (can('threads', 'create')): ?>
                        <a href="new-post.php">Create the first post</a>.
                    <?php endif; ?>
                </p>
            <?php else: ?>
                <?php foreach ($threads as $thread): ?>
                    <?php require __DIR__ . '/includes/partials/thread-card.php'; ?>
                <?php endforeach; ?>
            <?php endif; ?>
        </div>
    </div>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
