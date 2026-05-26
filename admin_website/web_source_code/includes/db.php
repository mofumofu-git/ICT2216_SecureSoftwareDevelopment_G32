<?php

## Manages two separate PDO connections:
##   db_admin()   → admin schema  (authentication)
##   db_website() → website schema (content management)
## All queries go through prepared statements via the helpers below.

declare(strict_types=1);

function db_config(): array
{
    static $cfg = null;
    $cfg ??= require BASE_PATH . '/config/database.php';
    return $cfg;
}

function db_admin(): PDO
{
    static $pdo = null;
    if ($pdo === null) {
        $c   = db_config();
        $dsn = "mysql:host={$c['host']};port={$c['port']};dbname={$c['admin_db']};charset={$c['charset']}";
        $pdo = new PDO($dsn, $c['user'], $c['password'], [
            PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        ]);
    }
    return $pdo;
}

function db_website(): PDO
{
    static $pdo = null;
    if ($pdo === null) {
        $c   = db_config();
        $dsn = "mysql:host={$c['host']};port={$c['port']};dbname={$c['site_db']};charset={$c['charset']}";
        $pdo = new PDO($dsn, $c['user'], $c['password'], [
            PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        ]);
    }
    return $pdo;
}

## ── admin schema helpers ──────────────────────────────────────────────────

function admin_fetch(string $sql, array $params = []): ?array
{
    $stmt = db_admin()->prepare($sql);
    $stmt->execute($params);
    $row = $stmt->fetch();
    return $row === false ? null : $row;
}

function admin_run(string $sql, array $params = []): int
{
    $stmt = db_admin()->prepare($sql);
    $stmt->execute($params);
    return (int) db_admin()->lastInsertId();
}

## ── website schema helpers ────────────────────────────────────────────────

function site_fetch(string $sql, array $params = []): ?array
{
    $stmt = db_website()->prepare($sql);
    $stmt->execute($params);
    $row = $stmt->fetch();
    return $row === false ? null : $row;
}

function site_all(string $sql, array $params = []): array
{
    $stmt = db_website()->prepare($sql);
    $stmt->execute($params);
    return $stmt->fetchAll();
}

function site_run(string $sql, array $params = []): int
{
    $stmt = db_website()->prepare($sql);
    $stmt->execute($params);
    return (int) db_website()->lastInsertId();
}
