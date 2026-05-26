<?php
declare(strict_types=1);

define('APP_NAME',  'CourseDiscuss');
define('BASE_PATH', dirname(__DIR__));
define('BASE_URL',  '/');

if (session_status() === PHP_SESSION_NONE) {
    // Prevent session ID from appearing in URLs
    ini_set('session.use_only_cookies', '1');

    // Reject any session ID the server did not issue (blocks session fixation)
    ini_set('session.use_strict_mode', '1');

    // Block JavaScript from reading the session cookie (blocks XSS cookie theft)
    ini_set('session.cookie_httponly', '1');

    // Only send the cookie over HTTPS when the site is served over HTTPS
    ini_set('session.cookie_secure', (isset($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ? '1' : '0');

    // Restrict the cookie to same-site requests (blocks CSRF)
    ini_set('session.cookie_samesite', 'Strict');

    // Session lifetime: 2 hours of inactivity
    ini_set('session.gc_maxlifetime', '7200');

    session_start();
}

require_once BASE_PATH . '/includes/db.php';
require_once BASE_PATH . '/includes/permissions.php';
require_once BASE_PATH . '/includes/auth.php';
require_once BASE_PATH . '/includes/users.php';
require_once BASE_PATH . '/includes/topics.php';
require_once BASE_PATH . '/includes/threads.php';
require_once BASE_PATH . '/includes/comments.php';
require_once BASE_PATH . '/includes/votes.php';
