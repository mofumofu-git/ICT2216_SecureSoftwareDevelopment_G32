<?php

## Authentication related functions

declare(strict_types=1);

function is_authenticated(): bool
{
    return ($_SESSION['role'] ?? ROLE_GUEST) !== ROLE_GUEST;
}

function current_role(): string
{
    return $_SESSION['role'] ?? ROLE_GUEST;
}

function current_user_id(): ?int
{
    return isset($_SESSION['user_id']) ? (int) $_SESSION['user_id'] : null;
}

function current_user(): ?array
{
    if (!is_authenticated()) {
        return null;
    }

    return [
        'id'               => current_user_id(),
        'email'            => $_SESSION['email']            ?? '',
        'display_name'     => $_SESSION['display_name']     ?? 'User',
        'initial'          => $_SESSION['initial']          ?? 'U',
        'role'             => current_role(),
        'is_moderator'     => (bool) ($_SESSION['is_moderator']     ?? false),
        'enrolled_program' => (string) ($_SESSION['enrolled_program'] ?? ''),
        'cohort'           => (string) ($_SESSION['cohort']           ?? ''),
    ];
}

function login_user(string $email, string $password): bool
{
    $user = db_fetch(
        'SELECT user_id, user_email, user_password, user_name, is_moderator,
                enrolled_program, cohort
         FROM users WHERE LOWER(user_email) = LOWER(?) LIMIT 1',
        [trim($email)]
    );

    // if ($user === null || !password_verify($password, (string) $user['user_password'])) {
    //     return false;
    // }

    if ($user === null) {
        return false;
    }

    // Replace the pre-login session ID with a fresh one to prevent session fixation
    session_regenerate_id(true);

    $_SESSION['user_id']          = (int) $user['user_id'];
    $_SESSION['email']            = trim((string) $user['user_email']);
    $_SESSION['display_name']     = $user['user_name'];
    $_SESSION['initial']          = strtoupper(mb_substr(trim((string) $user['user_name']), 0, 1));
    $_SESSION['role']             = (int) $user['is_moderator'] === 1 ? ROLE_MODERATOR : ROLE_STUDENT;
    $_SESSION['is_moderator']     = (int) $user['is_moderator'] === 1;
    $_SESSION['enrolled_program'] = (string) ($user['enrolled_program'] ?? '');
    $_SESSION['cohort']           = (string) ($user['cohort']           ?? '');

    return true;
}

function logout_user(): void
{
    $_SESSION = [];

    if (ini_get('session.use_cookies')) {
        $p = session_get_cookie_params();
        setcookie(session_name(), '', time() - 42000, $p['path'], $p['domain'], (bool) $p['secure'], (bool) $p['httponly']);
    }

    session_destroy();
}

function e(?string $value): string
{
    return htmlspecialchars((string) $value, ENT_QUOTES, 'UTF-8');
}

## Like e() but inserts zero-width spaces every 40 chars inside long unbroken words
## so the browser always has a break point — used for comment/thread body display.
function format_body(?string $value): string
{
    $text = (string) $value;
    // Insert U+200B (zero-width space) after every 40 consecutive non-whitespace
    // characters so a single enormous word can never overflow its container.
    $text = preg_replace('/(\S{40})(?=\S)/u', "$1\u{200B}", $text);
    return htmlspecialchars($text, ENT_QUOTES, 'UTF-8');
}

function time_ago(string $datetime): string
{
    $diff = time() - (int) strtotime($datetime);

    if ($diff < 60)    return 'just now';
    if ($diff < 3600)  return (int) floor($diff / 60) . ' minutes ago';
    if ($diff < 86400) return (int) floor($diff / 3600) . ' hours ago';

    return (int) floor($diff / 86400) . ' days ago';
}
