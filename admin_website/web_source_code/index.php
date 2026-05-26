<?php
declare(strict_types=1);
require_once __DIR__ . '/includes/config.php';

header('Location: ' . (is_admin() ? 'dashboard.php' : 'login.php'));
exit;
