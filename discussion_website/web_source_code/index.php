<?php
declare(strict_types=1);

require_once __DIR__ . '/includes/config.php';

if (is_authenticated()) {
    header('Location: discussions.php');
    exit;
}

header('Location: login.php');
exit;
