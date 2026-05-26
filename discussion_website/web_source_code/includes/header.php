<?php
declare(strict_types=1);

$pageTitle = $pageTitle ?? APP_NAME;
$bodyClass = $bodyClass ?? '';
$user = current_user();
$showNav = $showNav ?? true;
?>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title><?= e($pageTitle) ?> | <?= e(APP_NAME) ?></title>
    <link rel="stylesheet" href="assets/css/style.css">
</head>
<body class="<?= e($bodyClass) ?>">
<?php if ($showNav): ?>
<header class="site-header">
    <div class="header-inner">
        <a class="logo" href="discussions.php"><?= e(APP_NAME) ?></a>
        <nav class="header-nav" aria-label="Main navigation">
            <?php if (is_authenticated()): ?>
                <a href="discussions.php" class="nav-link">Discussions</a>
                <a href="manage-topics.php" class="nav-link">Topics</a>
                <button type="button" class="icon-btn notification-btn" aria-label="3 notifications">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                        <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"></path>
                        <path d="M13.73 21a2 2 0 0 1-3.46 0"></path>
                    </svg>
                    <span class="badge">3</span>
                </button>
                <a href="logout.php" class="avatar" title="<?= e($user['display_name'] ?? 'Profile') ?>">
                    <?= e($user['initial'] ?? 'U') ?>
                </a>
            <?php else: ?>
                <a href="login.php" class="nav-link">Sign In</a>
            <?php endif; ?>
        </nav>
    </div>
</header>
<?php endif; ?>
