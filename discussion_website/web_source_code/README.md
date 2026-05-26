# CourseDiscuss

PHP discussion forum with MySQL, following the ER diagram:

**Modules → Topics → Threads → Comments**

## 1. Database setup (local MySQL, root / no password)

Import the schema and optional seed data using MySQL Workbench, phpMyAdmin, or CLI:

```bash
mysql -u root < sql/schema.sql
mysql -u root coursediscuss < sql/seed_data.sql
```

`sql/schema.sql` creates database `coursediscuss` and all five tables with foreign keys.

`sql/seed_data.sql` adds:

| Email | Password | Name | Role |
|-------|----------|------|------|
| student@test.com | password | test user | Student (`is_staff = 0`) |
| staff@test.com | password | test staff | Staff (`is_staff = 1`) |

Plus sample modules and topics so you can create posts immediately.

If you already have **test user** / **test staff** rows, keep them — update `config/database.php` if your database name differs, and sign in with those emails/passwords.

## 2. PHP configuration

Copy and edit database config (defaults match local MySQL):

```
config/database.example.php  →  config/database.php
```

```php
'host' => '127.0.0.1',
'user' => 'root',
'password' => '',
'dbname' => 'coursediscuss',
```

Enable **pdo_mysql** or **mysqli** in `php.ini` (XAMPP: usually enabled for Apache).

Verify connection: [http://localhost:8000/setup/check.php](http://localhost:8000/setup/check.php)

## 3. Run the site

```bash
php -S localhost:8000
```

Or place the project under XAMPP `htdocs` and open via Apache (recommended if CLI PHP lacks MySQL drivers).

## Features wired to MySQL

| Page | Function |
|------|----------|
| `login.php` | Authenticate against `users` |
| `register.php` | New student accounts (`is_staff = 0`) |
| `discussions.php` | List threads (search + module filter) |
| `new-post.php` | Create thread; staff can create topics |
| `thread.php` | View thread, post/edit/delete comments |
| `edit-thread.php` | Edit/delete thread (owner or staff) |
| `manage-topics.php` | View topics; staff CRUD |

## Permissions

| Resource | Guest | Student | Staff |
|----------|-------|---------|-------|
| Modules | Read | Read | Read |
| Topics | Read | Read | CRUD |
| Threads | Read | CRUD (own) | CRUD (all) |
| Comments | Read | CRUD (own) | CRUD (all) |

Staff is determined by `users.is_staff = 1`.

## Project layout

```
includes/Db.php           PDO + mysqli database wrapper
includes/forum.php        All SQL operations
includes/authorization.php Ownership checks
sql/schema.sql            Full database schema
sql/seed_data.sql         Local test data
setup/check.php           Connection diagnostic
```
