<?php
declare(strict_types=1);

function find_user_by_email(string $email): ?array
{
    return db_fetch(
        'SELECT user_id, user_email, user_password, user_name, is_moderator
         FROM users WHERE LOWER(user_email) = LOWER(?) LIMIT 1',
        [trim($email)]
    );
}

function create_user(string $email, string $password, string $name): int
{
    return db_run(
        'INSERT INTO users (user_email, user_password, user_name, is_moderator) VALUES (?, ?, ?, 0)',
        [trim($email), password_hash($password, PASSWORD_DEFAULT), trim($name)]
    );
}
