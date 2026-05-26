<?php
declare(strict_types=1);
require_once __DIR__ . '/includes/config.php';
require_admin();

$error   = '';
$success = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    verify_csrf();
    $action = $_POST['action'] ?? '';

    /* ── Create module ──────────────────────────────────────────────────── */
    if ($action === 'create') {
        $name = trim($_POST['module_name'] ?? '');
        if ($name === '') {
            $error = 'Module name is required.';
        } else {
            try {
                site_run('INSERT INTO modules (module_name) VALUES (?)', [$name]);
                $success = 'Module "' . e($name) . '" created.';
            } catch (Throwable $ex) {
                $error = 'Could not create module: ' . $ex->getMessage();
            }
        }

    /* ── Update moderator assignments ──────────────────────────────────── */
    } elseif ($action === 'update_staff') {
        $moduleId = (int) ($_POST['module_id'] ?? 0);
        $moderatorIds = array_filter(array_map('intval', (array) ($_POST['moderator_ids'] ?? [])));

        if ($moduleId <= 0) {
            $error = 'Invalid module.';
        } else {
            try {
                // Replace all assignments atomically
                site_run('DELETE FROM module_moderator WHERE module_id = ?', [$moduleId]);
                foreach ($moderatorIds as $uid) {
                    site_run(
                        'INSERT INTO module_moderator (module_id, user_id) VALUES (?, ?)',
                        [$moduleId, $uid]
                    );
                }
                $success = 'Moderator assignments saved.';
            } catch (Throwable $ex) {
                $error = 'Could not update moderators: ' . $ex->getMessage();
            }
        }

    /* ── Delete module ──────────────────────────────────────────────────── */
    } elseif ($action === 'delete') {
        $moduleId = (int) ($_POST['module_id'] ?? 0);
        if ($moduleId <= 0) {
            $error = 'Invalid module.';
        } else {
            try {
                site_run('DELETE FROM modules WHERE module_id = ?', [$moduleId]);
                $success = 'Module deleted.';
            } catch (Throwable $ex) {
                $error = 'Could not delete module: ' . $ex->getMessage();
            }
        }
    }
}

/* ── Data ───────────────────────────────────────────────────────────────── */
$modules = site_all(
    'SELECT m.module_id, m.module_name,
            COUNT(DISTINCT t.topic_id)   AS topic_count,
            COUNT(DISTINCT th.thread_id) AS thread_count
     FROM modules m
     LEFT JOIN topics   t  ON t.module_id = m.module_id
     LEFT JOIN threads  th ON th.topic_id = t.topic_id
     GROUP BY m.module_id, m.module_name
     ORDER BY m.module_name'
);

$moderatorUsers = site_all(
    'SELECT user_id, user_name FROM users WHERE is_moderator = 1 ORDER BY user_name'
);

// Build two lookups keyed by module_id:
//   $assignedIds[$mid]   = [user_id, ...]   — for pre-checking boxes
//   $assignedNames[$mid] = [user_name, ...] — for badge display
$rawAssignments = site_all(
    'SELECT ms.module_id, ms.user_id, u.user_name
     FROM module_moderator ms
     JOIN users u ON u.user_id = ms.user_id
     ORDER BY u.user_name'
);
$assignedIds   = [];
$assignedNames = [];
foreach ($rawAssignments as $row) {
    $mid = (int) $row['module_id'];
    $assignedIds[$mid][]   = (int) $row['user_id'];
    $assignedNames[$mid][] = $row['user_name'];
}

$pageTitle = 'Modules';
require __DIR__ . '/includes/header.php';
?>
<main class="page-main">
<div class="container">

    <h1>Modules</h1>

    <?php if ($error   !== ''): ?><div class="alert alert-error"><?=   e($error)   ?></div><?php endif; ?>
    <?php if ($success !== ''): ?><div class="alert alert-success"><?= e($success) ?></div><?php endif; ?>

    <!-- ── Create module ──────────────────────────────────────────────── -->
    <div class="card" style="margin-bottom:2rem;">
        <h2>Create Module</h2>
        <form method="post" action="modules.php" style="display:flex;gap:0.75rem;align-items:flex-end;flex-wrap:wrap;">
            <input type="hidden" name="action"     value="create">
            <input type="hidden" name="csrf_token" value="<?= e(csrf_token()) ?>">
            <div class="form-group" style="margin:0;flex:1;min-width:200px;">
                <label for="module_name">Module Name</label>
                <input type="text" id="module_name" name="module_name" maxlength="128" required>
            </div>
            <button type="submit" class="btn btn-primary btn-sm" style="margin-bottom:1px;">Create</button>
        </form>
    </div>

    <!-- ── Module list ────────────────────────────────────────────────── -->
    <h2>All Modules (<?= count($modules) ?>)</h2>

    <?php if (count($modules) === 0): ?>
        <p class="muted">No modules yet.</p>
    <?php else: ?>
    <table class="data-table">
        <thead>
            <tr>
                <th>Module</th>
                <th>Assigned Moderators</th>
                <th>Topics</th>
                <th>Threads</th>
                <th>Actions</th>
            </tr>
        </thead>
        <tbody>
        <?php foreach ($modules as $m):
            $mid     = (int) $m['module_id'];
            $myIds   = $assignedIds[$mid]   ?? [];
            $myNames = $assignedNames[$mid] ?? [];
        ?>
            <!-- ── Summary row ──────────────────────────────────────── -->
            <tr>
                <td><strong><?= e($m['module_name']) ?></strong></td>
                <td>
                    <?php if (empty($myNames)): ?>
                        <span class="muted" style="font-size:0.85rem;">— None —</span>
                    <?php else: ?>
                        <?php foreach ($myNames as $sn): ?>
                            <span class="role-badge role-moderator" style="margin:2px 2px 2px 0;"><?= e($sn) ?></span>
                        <?php endforeach; ?>
                    <?php endif; ?>
                </td>
                <td><?= (int) $m['topic_count'] ?></td>
                <td><?= (int) $m['thread_count'] ?></td>
                <td class="action-cell">
                    <button type="button" class="btn-action"
                            onclick="togglePanel(<?= $mid ?>)">
                        Manage Moderators
                    </button>
                    <form method="post" action="modules.php"
                          onsubmit="return confirm('Delete this module and all its content?')">
                        <input type="hidden" name="action"     value="delete">
                        <input type="hidden" name="module_id"  value="<?= $mid ?>">
                        <input type="hidden" name="csrf_token" value="<?= e(csrf_token()) ?>">
                        <button type="submit" class="btn-danger-sm">Delete</button>
                    </form>
                </td>
            </tr>

            <!-- ── Staff management panel (hidden by default) ────────── -->
            <tr id="panel-<?= $mid ?>" hidden>
                <td colspan="5" style="padding:0;border-top:none;">
                    <div style="background:#f5f3ff;
                                border-top:2px solid var(--color-primary);
                                border-bottom:1px solid var(--color-border);
                                padding:1.25rem 1.5rem;">

                        <form method="post" action="modules.php">
                            <input type="hidden" name="action"     value="update_staff">
                            <input type="hidden" name="module_id"  value="<?= $mid ?>">
                            <input type="hidden" name="csrf_token" value="<?= e(csrf_token()) ?>">

                            <!-- toolbar -->
                            <div style="display:flex;flex-wrap:wrap;align-items:center;
                                        gap:0.6rem;margin-bottom:0.9rem;">
                                <span style="font-weight:700;font-size:0.9rem;white-space:nowrap;">
                                    Assign moderators — <?= e($m['module_name']) ?>
                                </span>
                                <input type="text"
                                       id="search-<?= $mid ?>"
                                       placeholder="Search moderators…"
                                       autocomplete="off"
                                       oninput="filterModerators(<?= $mid ?>)"
                                       style="flex:1;min-width:150px;max-width:260px;
                                              padding:0.35rem 0.65rem;font-size:0.85rem;
                                              border:1px solid var(--color-border);
                                              border-radius:6px;background:#fff;">
                                <button type="button" class="btn-action btn-sm"
                                        onclick="selectAll(<?= $mid ?>, true)">
                                    ✓ Select All
                                </button>
                                <button type="button" class="btn-action btn-sm"
                                        onclick="selectAll(<?= $mid ?>, false)">
                                    ✕ Deselect All
                                </button>
                            </div>

                            <!-- scrollable checkbox list -->
                            <?php if (empty($moderatorUsers)): ?>
                                <p class="muted" style="font-size:0.85rem;margin:0 0 0.9rem;">
                                    No moderator users found.
                                </p>
                            <?php else: ?>
                                <ul id="list-<?= $mid ?>"
                                    style="list-style:none;margin:0 0 1rem;padding:0;
                                           max-height:230px;overflow-y:auto;
                                           border:1px solid var(--color-border);
                                           border-radius:6px;background:#fff;">
                                    <?php foreach ($moderatorUsers as $u):
                                        $uid     = (int) $u['user_id'];
                                        $checked = in_array($uid, $myIds, true) ? 'checked' : '';
                                    ?>
                                    <li data-name="<?= strtolower(htmlspecialchars($u['user_name'], ENT_QUOTES)) ?>"
                                        style="border-bottom:1px solid #f0eeff;">
                                        <label style="display:flex;align-items:center;
                                                      gap:0.6rem;padding:0.55rem 0.9rem;
                                                      cursor:pointer;font-size:0.9rem;font-weight:400;">
                                            <input type="checkbox"
                                                   name="moderator_ids[]"
                                                   value="<?= $uid ?>"
                                                   <?= $checked ?>
                                                   style="width:auto;accent-color:var(--color-primary);">
                                            <?= e($u['user_name']) ?>
                                        </label>
                                    </li>
                                    <?php endforeach; ?>
                                </ul>
                            <?php endif; ?>

                            <!-- actions -->
                            <div style="display:flex;gap:0.5rem;">
                                <button type="submit" class="btn btn-primary btn-sm">Save</button>
                                <button type="button" class="btn-action btn-sm"
                                        onclick="togglePanel(<?= $mid ?>)">Cancel</button>
                            </div>
                        </form>
                    </div>
                </td>
            </tr>
        <?php endforeach; ?>
        </tbody>
    </table>
    <?php endif; ?>

</div>
</main>

<script>
function togglePanel(id) {
    const row = document.getElementById('panel-' + id);
    row.hidden = !row.hidden;
    if (!row.hidden) {
        // Reset search and reveal all items whenever panel opens
        const search = document.getElementById('search-' + id);
        if (search) { search.value = ''; filterModerators(id); }
    }
}

function filterModerators(id) {
    const q = document.getElementById('search-' + id).value.toLowerCase().trim();
    document.querySelectorAll('#list-' + id + ' li').forEach(li => {
        li.hidden = (q !== '' && !li.dataset.name.includes(q));
    });
}

function selectAll(id, state) {
    // Only toggle visible (non-filtered) items
    document.querySelectorAll('#list-' + id + ' li').forEach(li => {
        if (!li.hidden) {
            li.querySelector('input[type="checkbox"]').checked = state;
        }
    });
}
</script>

<?php require __DIR__ . '/includes/footer.php'; ?>
