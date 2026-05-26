<?php declare(strict_types=1);
$pageTitle = $pageTitle ?? APP_NAME;
$admin     = current_admin();
?>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title><?= e($pageTitle) ?> | <?= e(APP_NAME) ?></title>
    <link rel="stylesheet" href="assets/css/style.css">
</head>
<body>
<header class="site-header">
    <div class="header-inner">
        <a class="logo" href="dashboard.php"><?= e(APP_NAME) ?></a>
        <?php if ($admin): ?>
        <nav class="header-nav" aria-label="Admin navigation">
            <a href="dashboard.php" class="nav-link">Dashboard</a>
            <a href="modules.php"   class="nav-link">Modules</a>
            <a href="users.php"     class="nav-link">Users</a>
            <a href="content.php"   class="nav-link">Content</a>
            <?php
            $openReports = site_fetch('SELECT COUNT(*) AS cnt FROM reports WHERE is_resolved = 0');
            $openCount   = (int) ($openReports['cnt'] ?? 0);
            ?>
            <a href="reports.php" class="nav-link" style="position:relative;">
                Reports<?php if ($openCount > 0): ?> <span class="nav-badge"><?= $openCount ?></span><?php endif; ?>
            </a>
            <span class="admin-name"><?= e($admin['name']) ?></span>
            <a href="logout.php" class="nav-link nav-link-danger">Log out</a>
        </nav>
        <?php endif; ?>
    </div>
</header>
