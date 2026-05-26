<?php
declare(strict_types=1);

define('APP_NAME',  'CourseDiscuss Admin');
define('BASE_PATH', dirname(__DIR__));

if (session_status() === PHP_SESSION_NONE) {
    // Separate session cookie name keeps admin sessions isolated from student sessions
    session_name('ADMIN_SESSID');

    ini_set('session.use_only_cookies', '1');
    ini_set('session.use_strict_mode',  '1');
    ini_set('session.cookie_httponly',  '1');
    ini_set('session.cookie_samesite',  'Strict');
    ini_set('session.gc_maxlifetime',   '7200');
    ini_set('session.cookie_secure', (isset($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ? '1' : '0');

    session_start();
}

require_once BASE_PATH . '/includes/db.php';
require_once BASE_PATH . '/includes/auth.php';
