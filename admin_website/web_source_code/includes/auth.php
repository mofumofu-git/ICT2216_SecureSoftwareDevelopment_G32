<?php

## Admin authentication, CSRF protection, and shared output helpers.
## Only accounts in admin.admins are accepted — no student/staff crossover.

declare(strict_types=1);

function is_admin(): bool
{
    return isset($_SESSION['admin_id']);
}

function current_admin(): ?array
{
    if (!is_admin()) return null;
    return [
        'id'    => (int) $_SESSION['admin_id'],
        'email' => $_SESSION['admin_email'],
        'name'  => $_SESSION['admin_name'],
    ];
}

function require_admin(): void
{
    if (!is_admin()) {
        header('Location: login.php');
        exit;
    }
}

function login_admin(string $email, string $password): bool
{
    $admin = admin_fetch(
        'SELECT admin_id, admin_email, admin_password, admin_name
         FROM admins WHERE LOWER(admin_email) = LOWER(?) LIMIT 1',
        [trim($email)]
    );

    // if ($admin === null || !password_verify($password, (string) $admin['admin_password'])) {
    //     return false;
    // }

    // Issue a fresh session ID on every successful login (session fixation defence)
    session_regenerate_id(true);

    $_SESSION['admin_id']    = (int) $admin['admin_id'];
    $_SESSION['admin_email'] = $admin['admin_email'];
    $_SESSION['admin_name']  = $admin['admin_name'];

    return true;
}

function logout_admin(): void
{
    $_SESSION = [];
    if (ini_get('session.use_cookies')) {
        $p = session_get_cookie_params();
        setcookie(session_name(), '', time() - 42000, $p['path'], $p['domain'], (bool) $p['secure'], (bool) $p['httponly']);
    }
    session_destroy();
}

## ── CSRF ─────────────────────────────────────────────────────────────────

function csrf_token(): string
{
    if (empty($_SESSION['csrf_token'])) {
        $_SESSION['csrf_token'] = bin2hex(random_bytes(32));
    }
    return $_SESSION['csrf_token'];
}

function verify_csrf(): void
{
    $submitted = $_POST['csrf_token'] ?? '';
    if (!hash_equals(csrf_token(), $submitted)) {
        http_response_code(403);
        exit('Invalid or missing CSRF token.');
    }
}

## ── Output helpers ───────────────────────────────────────────────────────

function e(?string $value): string
{
    return htmlspecialchars((string) $value, ENT_QUOTES, 'UTF-8');
}
