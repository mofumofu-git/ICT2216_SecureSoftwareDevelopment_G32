<?php
declare(strict_types=1);

const ROLE_GUEST      = 'guest';
const ROLE_STUDENT    = 'student';
const ROLE_MODERATOR  = 'moderator';

const PERMISSIONS = [
    ROLE_GUEST => [
        'modules'  => ['read'],
        'topics'   => ['read'],
        'threads'  => ['read'],
        'comments' => ['read'],
    ],
    ROLE_STUDENT => [
        'modules'  => ['read'],
        'topics'   => ['read'],
        'threads'  => ['create', 'read', 'update', 'delete'],
        'comments' => ['create', 'read', 'update', 'delete'],
        'votes'    => ['create', 'delete'],
        'reports'  => ['create'],
    ],
    ROLE_MODERATOR => [
        'modules'  => ['read'],
        'topics'   => ['create', 'read', 'update', 'delete'],
        'threads'  => ['create', 'read', 'update', 'delete'],
        'comments' => ['create', 'read', 'update', 'delete'],
        'votes'    => ['create', 'delete'],
        'reports'  => ['create'],
    ],
];

function can(string $resource, string $action, ?string $role = null): bool
{
    $role ??= current_role();
    return in_array($action, PERMISSIONS[$role][$resource] ?? [], true);
}

function can_modify_record(string $resource, int $ownerUserId): bool
{
    if (!is_authenticated()) return false;
    if (current_role() === ROLE_MODERATOR) return can($resource, 'update');
    return can($resource, 'update') && current_user_id() === $ownerUserId;
}

function can_delete_record(string $resource, int $ownerUserId): bool
{
    if (!is_authenticated()) return false;
    if (current_role() === ROLE_MODERATOR) return can($resource, 'delete');
    return can($resource, 'delete') && current_user_id() === $ownerUserId;
}

function require_authenticated(): void
{
    if (!is_authenticated()) {
        header('Location: login.php');
        exit;
    }
}

function require_permission(string $resource, string $action): void
{
    if (can($resource, $action)) return;

    http_response_code(403);
    $pageTitle = 'Access Denied';
    require BASE_PATH . '/includes/header.php';
    echo '<main class="page-main"><div class="container narrow"><div class="card error-card">';
    echo '<h1>Access Denied</h1><p>You do not have permission to perform this action.</p>';
    echo '<a class="btn btn-primary" href="discussions.php">Back to Discussions</a>';
    echo '</div></div></main>';
    require BASE_PATH . '/includes/footer.php';
    exit;
}

function require_modify_record(string $resource, int $ownerUserId): void
{
    if (!can_modify_record($resource, $ownerUserId)) {
        require_permission($resource, 'update');
    }
}

function require_delete_record(string $resource, int $ownerUserId): void
{
    if (!can_delete_record($resource, $ownerUserId)) {
        require_permission($resource, 'delete');
    }
}
