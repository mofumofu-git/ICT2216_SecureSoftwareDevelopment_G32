<?php
declare(strict_types=1);

require_once __DIR__ . '/includes/config.php';

if (is_authenticated()) {
    header('Location: discussions.php');
    exit;
}

$error = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $email = trim($_POST['email'] ?? '');
    $password = $_POST['password'] ?? '';

    if ($email === '' || $password === '') {
        $error = 'Please enter your email and password.';
    } else {
        try {
            if (!login_user($email, $password)) {
                $error = 'Invalid email or password.';
            } else {
                header('Location: discussions.php');
                exit;
            }
        } catch (Throwable $e) {
            $error = 'Database error: ' . $e->getMessage();
        }
    }
}

$pageTitle = 'Sign In';
$bodyClass = 'login-page';
$showNav = false;

require __DIR__ . '/includes/header.php';
?>
<main class="login-wrapper">
    <div class="container narrow">
        <div class="card login-card">
            <h1>Welcome Back</h1>
            <p class="login-subtitle">Sign in to access your coursewide discussions</p>

            <?php if ($error !== ''): ?>
                <div class="alert alert-error" role="alert"><?= e($error) ?></div>
            <?php endif; ?>

            <form method="post" action="login.php" novalidate>
                <div class="form-group">
                    <label for="email">Email <span aria-hidden="true">*</span></label>
                    <input
                        type="email"
                        id="email"
                        name="email"
                        required
                        autocomplete="username"
                        value="<?= e($_POST['email'] ?? '') ?>"
                    >
                </div>
                <div class="form-group">
                    <label for="password">Password <span aria-hidden="true">*</span></label>
                    <input
                        type="password"
                        id="password"
                        name="password"
                        required
                        autocomplete="current-password"
                    >
                </div>
                <button type="submit" class="btn btn-primary">Sign In</button>
            </form>

        </div>
    </div>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
