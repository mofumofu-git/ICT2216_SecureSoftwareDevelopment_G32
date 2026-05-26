<?php
declare(strict_types=1);
require_once __DIR__ . '/includes/config.php';
require_admin();

/* ── Helper ─────────────────────────────────────────────────────────────── */
function user_table(array $users, string $csrf): string
{
    $safeCsrf = htmlspecialchars($csrf, ENT_QUOTES);
    $html     = '<table class="data-table">'
              . '<thead><tr><th>Name</th><th>Email</th><th>Action</th></tr></thead>'
              . '<tbody>';

    foreach ($users as $u) {
        $uid   = (int) $u['user_id'];
        $name  = htmlspecialchars($u['user_name'],  ENT_QUOTES);
        $email = htmlspecialchars($u['user_email'], ENT_QUOTES);

        $html .= '
            <tr>
                <td>' . $name . '</td>
                <td>' . $email . '</td>
                <td>
                    <form method="post" action="users.php"
                          onsubmit="return confirm(\'Delete ' . $name . '? This also removes all their threads and comments.\')">
                        <input type="hidden" name="action"     value="delete">
                        <input type="hidden" name="user_id"   value="' . $uid . '">
                        <input type="hidden" name="csrf_token" value="' . $safeCsrf . '">
                        <button type="submit" class="btn-danger-sm">Delete</button>
                    </form>
                </td>
            </tr>';
    }

    return $html . '</tbody></table>';
}

/* ── Actions ─────────────────────────────────────────────────────────────── */
$error   = '';
$success = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    verify_csrf();
    $action = $_POST['action'] ?? '';

    /* ── Create user ──────────────────────────────────────────────────── */
    if ($action === 'create') {
        $name     = trim($_POST['user_name']  ?? '');
        $email    = trim($_POST['user_email'] ?? '');
        $password =      $_POST['password']   ?? '';
        $isModerator = ($_POST['role'] ?? '0') === '1' ? 1 : 0;

        if ($name === '' || $email === '' || $password === '') {
            $error = 'All fields are required.';
        } elseif (mb_strlen($email) > 32) {
            $error = 'Email must be 32 characters or fewer.';
        } elseif (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
            $error = 'Please enter a valid email address.';
        } elseif (mb_strlen($password) < 8) {
            $error = 'Password must be at least 8 characters.';
        } elseif (site_fetch('SELECT user_id FROM users WHERE LOWER(user_email) = LOWER(?)', [$email]) !== null) {
            $error = 'A user with that email already exists.';
        } else {
            try {
                site_run(
                    'INSERT INTO users (user_email, user_password, user_name, is_moderator) VALUES (?, ?, ?, ?)',
                    [$email, password_hash($password, PASSWORD_DEFAULT), $name, $isModerator]
                );
                $success = ($isModerator === 1 ? 'Moderator' : 'Student') . ' "' . e($name) . '" created successfully.';
            } catch (Throwable $ex) {
                $error = 'Could not create user: ' . $ex->getMessage();
            }
        }

    /* ── Delete user ──────────────────────────────────────────────────── */
    } elseif ($action === 'delete') {
        $userId = (int) ($_POST['user_id'] ?? 0);
        if ($userId <= 0) {
            $error = 'Invalid user.';
        } else {
            try {
                site_run('DELETE FROM users WHERE user_id = ?', [$userId]);
                $success = 'User deleted.';
            } catch (Throwable $ex) {
                $error = 'Could not delete user: ' . $ex->getMessage();
            }
        }
    }
}

/* ── Data ────────────────────────────────────────────────────────────────── */
$moderators = site_all('SELECT user_id, user_name, user_email FROM users WHERE is_moderator = 1 ORDER BY user_name');
$students   = site_all('SELECT user_id, user_name, user_email FROM users WHERE is_moderator = 0 ORDER BY user_name');

$pageTitle = 'Users';
require __DIR__ . '/includes/header.php';
?>
<main class="page-main">
<div class="container">

    <h1>Users</h1>

    <?php if ($error   !== ''): ?><div class="alert alert-error"><?=   e($error)   ?></div><?php endif; ?>
    <?php if ($success !== ''): ?><div class="alert alert-success"><?= e($success) ?></div><?php endif; ?>

    <!-- ── Add user ───────────────────────────────────────────────────── -->
    <div class="card" style="margin-bottom:2rem;">
        <h2>Add User</h2>
        <form method="post" action="users.php">
            <input type="hidden" name="action"     value="create">
            <input type="hidden" name="csrf_token" value="<?= e(csrf_token()) ?>">

            <div style="display:grid;grid-template-columns:1fr 1fr;gap:0 1.25rem;">
                <div class="form-group">
                    <label for="user_name">Display Name</label>
                    <input type="text" id="user_name" name="user_name" maxlength="64" required>
                </div>
                <div class="form-group">
                    <label for="user_email">Email</label>
                    <input type="email" id="user_email" name="user_email" maxlength="32" required
                           oninvalid="this.setCustomValidity(this.validity.valueMissing ? 'Email is required.' : 'Please enter a valid email address (e.g. user@example.com).')"
                           oninput="this.setCustomValidity('')">
                </div>
                <div class="form-group">
                    <label for="password">Password</label>
                    <input type="password" id="password" name="password" minlength="8" required>
                </div>
                <div class="form-group">
                    <label for="role">Role</label>
                    <select id="role" name="role">
                        <option value="0">Student</option>
                        <option value="1">Moderator</option>
                    </select>
                </div>
            </div>

            <button type="submit" class="btn btn-primary btn-sm">Add User</button>
        </form>
    </div>

    <!-- ── Moderator list ───────────────────────────────────────────────── -->
    <h2>Moderators (<?= count($moderators) ?>)</h2>
    <?php if (count($moderators) === 0): ?>
        <p class="muted">No moderator accounts yet.</p>
    <?php else: ?>
        <?= user_table($moderators, csrf_token()) ?>
    <?php endif; ?>

    <!-- ── Student list ───────────────────────────────────────────────── -->
    <h2 style="margin-top:2rem;">Students (<?= count($students) ?>)</h2>
    <?php if (count($students) === 0): ?>
        <p class="muted">No student accounts yet.</p>
    <?php else: ?>
        <?= user_table($students, csrf_token()) ?>
    <?php endif; ?>

</div>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
