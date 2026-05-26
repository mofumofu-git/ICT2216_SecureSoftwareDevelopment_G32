<?php
declare(strict_types=1);

return [
    'host'     => getenv('DB_HOST') ?: '127.0.0.1',
    'port'     => (int) (getenv('DB_PORT') ?: 3306),
    'charset'  => 'utf8mb4',
    'user'     => getenv('DB_USER') ?: 'root',
    'password' => getenv('DB_PASS') !== false ? getenv('DB_PASS') : '',
    'admin_db' => 'admin',    // schema used for admin authentication
    'site_db'  => 'website',  // schema used for website content management
];
