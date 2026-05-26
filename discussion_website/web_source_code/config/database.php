<?php
declare(strict_types=1);

// getenv() reads Docker environment variables injected by docker-compose.
// The ?: fallback keeps local XAMPP development working without any changes.
return [
    'host'    => getenv('DB_HOST') ?: '127.0.0.1',
    'port'    => (int) (getenv('DB_PORT') ?: 3306),
    'dbname'  => getenv('DB_NAME') ?: 'website',
    'charset' => 'utf8mb4',
    'user'    => getenv('DB_USER') ?: 'root',
    'password'=> getenv('DB_PASS') !== false ? getenv('DB_PASS') : '',
];
