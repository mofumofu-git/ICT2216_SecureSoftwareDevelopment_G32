<?php
declare(strict_types=1);

require_once __DIR__ . '/includes/config.php';

if (is_authenticated()) {
    header('Location: discussions.php');
    exit;
}

$error = '';
$success = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $name = trim($_POST['display_name'] ?? '');
    $email = trim($_POST['email'] ?? '');
    $password = $_POST['password'] ?? '';

    if ($name === '' || $email === '' || $password === '') {
        $error = 'All fields are required.';
    } elseif (mb_strlen($email) > 32) {
        $error = 'Email must be 32 characters or fewer.';
    } elseif (find_user_by_email($email) !== null) {
        $error = 'An account with this email already exists.';
    } else {
        try {
            create_user($email, $password, $name);
            $success = 'Account created. You can sign in now.';
        } catch (Throwable $e) {
            $error = 'Registration failed. Check database connection and schema.';
        }
    }
}

$pageTitle = 'Register';
$bodyClass = 'login-page';
$showNav = false;

require __DIR__ . '/includes/header.php';
?>
<main class="login-wrapper">
    <div class="container narrow">
        <div class="card login-card">
            <h1>Create Account</h1>
            <p class="login-subtitle">Student registration (moderator accounts are created by admins)</p>

            <?php if ($error !== ''): ?>
                <div class="alert alert-error" role="alert"><?= e($error) ?></div>
            <?php endif; ?>
            <?php if ($success !== ''): ?>
                <div class="alert alert-success" role="status"><?= e($success) ?></div>
            <?php endif; ?>

            <form method="post" action="register.php">
                <div class="form-group">
                    <label for="display_name">Display Name</label>
                    <input type="text" id="display_name" name="display_name" maxlength="64" required value="<?= e($_POST['display_name'] ?? '') ?>">
                </div>
                <div class="form-group">
                    <label for="email">Email</label>
                    <input type="email" id="email" name="email" maxlength="32" required value="<?= e($_POST['email'] ?? '') ?>">
                </div>
                <div class="form-group">
                    <label for="password">Password</label>
                    <input type="password" id="password" name="password" required>
                </div>
                <button type="submit" class="btn btn-primary">Register</button>
            </form>

            <p class="register-prompt">
                Already have an account?
                <a href="login.php">Sign In</a>
            </p>
        </div>
    </div>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
