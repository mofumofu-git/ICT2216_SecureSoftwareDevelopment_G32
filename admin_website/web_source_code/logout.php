<?php
declare(strict_types=1);
require_once __DIR__ . '/includes/config.php';

logout_admin();
header('Location: login.php');
exit;
