<?php
declare(strict_types=1);
require_once __DIR__ . '/includes/config.php';

if (is_admin()) {
    header('Location: dashboard.php');
    exit;
}

$error = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $email    = trim($_POST['email']    ?? '');
    $password =      $_POST['password'] ?? '';

    if ($email === '' || $password === '') {
        $error = 'Please enter your email and password.';
    } else {
        try {
            if (!login_admin($email, $password)) {
                $error = 'Invalid email or password.';
            } else {
                header('Location: dashboard.php');
                exit;
            }
        } catch (Throwable $e) {
            $error = 'Database error: ' . $e->getMessage();
        }
    }
}

$pageTitle = 'Admin Login';
require __DIR__ . '/includes/header.php';
?>
<main class="login-wrapper">
    <div class="login-card card">
        <h1>Admin Panel</h1>
        <p class="subtitle">Sign in with your administrator account</p>

        <?php if ($error !== ''): ?>
            <div class="alert alert-error"><?= e($error) ?></div>
        <?php endif; ?>

        <form method="post" action="login.php" novalidate>
            <div class="form-group">
                <label for="email">Email</label>
                <input type="email" id="email" name="email" required autocomplete="username"
                       value="<?= e($_POST['email'] ?? '') ?>">
            </div>
            <div class="form-group">
                <label for="password">Password</label>
                <input type="password" id="password" name="password" required autocomplete="current-password">
            </div>
            <button type="submit" class="btn btn-primary">Sign In</button>
        </form>
    </div>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
