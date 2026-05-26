<?php
declare(strict_types=1);
require_once __DIR__ . '/includes/config.php';
require_admin();

$stats = [
    'modules'  => (int) site_fetch('SELECT COUNT(*) AS n FROM modules')['n'],
    'topics'   => (int) site_fetch('SELECT COUNT(*) AS n FROM topics')['n'],
    'threads'  => (int) site_fetch('SELECT COUNT(*) AS n FROM threads')['n'],
    'comments' => (int) site_fetch('SELECT COUNT(*) AS n FROM comments')['n'],
    'users'    => (int) site_fetch('SELECT COUNT(*) AS n FROM users')['n'],
    'moderators' => (int) site_fetch('SELECT COUNT(*) AS n FROM users WHERE is_moderator = 1')['n'],
    'admins'   => (int) admin_fetch('SELECT COUNT(*) AS n FROM admins')['n'],
];

$pageTitle = 'Dashboard';
require __DIR__ . '/includes/header.php';
?>
<main class="page-main">
    <div class="container">
        <h1>Dashboard</h1>
        <p class="subtitle">Overview of the CourseDiscuss platform.</p>

        <div class="stat-grid">
            <div class="stat-card">
                <span class="stat-value"><?= $stats['users'] ?></span>
                <span class="stat-label">Total Users</span>
            </div>
            <div class="stat-card">
                <span class="stat-value"><?= $stats['moderators'] ?></span>
                <span class="stat-label">Moderators</span>
            </div>
            <div class="stat-card">
                <span class="stat-value"><?= $stats['admins'] ?></span>
                <span class="stat-label">Admins</span>
            </div>
            <div class="stat-card">
                <span class="stat-value"><?= $stats['modules'] ?></span>
                <span class="stat-label">Modules</span>
            </div>
            <div class="stat-card">
                <span class="stat-value"><?= $stats['topics'] ?></span>
                <span class="stat-label">Topics</span>
            </div>
            <div class="stat-card">
                <span class="stat-value"><?= $stats['threads'] ?></span>
                <span class="stat-label">Threads</span>
            </div>
            <div class="stat-card">
                <span class="stat-value"><?= $stats['comments'] ?></span>
                <span class="stat-label">Comments</span>
            </div>
        </div>

        <div class="quick-links">
            <a href="modules.php" class="btn btn-primary">Manage Modules</a>
            <a href="users.php"   class="btn btn-primary">Manage Users</a>
            <a href="content.php" class="btn btn-primary">Moderate Content</a>
        </div>
    </div>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
