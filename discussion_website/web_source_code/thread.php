<?php
declare(strict_types=1);

require_once __DIR__ . '/includes/config.php';

require_authenticated();
require_permission('threads', 'read');

// Replies nested deeper than this are collapsed behind a toggle button
const REPLY_COLLAPSE_DEPTH = 3;

function count_descendants(array $nodes): int
{
    $total = 0;
    foreach ($nodes as $node) {
        $total += 1 + count_descendants($node['children']);
    }
    return $total;
}

function render_comments(array $nodes, int $threadId, int $depth = 0): void
{
    foreach ($nodes as $node) {
        $comment            = $node;
        $threadIdForPartial = $threadId;
        $nested             = $depth > 0;
        require __DIR__ . '/includes/partials/comment.php';

        if (!empty($node['children'])) {
            if ($depth >= REPLY_COLLAPSE_DEPTH) {
                // Collapse children beyond the depth threshold
                $count   = count_descendants($node['children']);
                $label   = '↳ ' . $count . ' more ' . ($count === 1 ? 'reply' : 'replies');
                $panelId = 'more-replies-' . $node['id'];
                echo '<div class="comment-replies">';
                echo '<button class="more-replies-btn" '
                    . 'data-label="' . htmlspecialchars($label, ENT_QUOTES) . '" '
                    . 'onclick="toggleMoreReplies(this,\'' . $panelId . '\')">'
                    . htmlspecialchars($label, ENT_QUOTES)
                    . '</button>';
                echo '<div id="' . $panelId . '" hidden>';
                render_comments($node['children'], $threadId, $depth + 1);
                echo '</div>';
                echo '</div>';
            } else {
                echo '<div class="comment-replies">';
                render_comments($node['children'], $threadId, $depth + 1);
                echo '</div>';
            }
        }
    }
}

$threadId     = (int) ($_GET['id'] ?? 0);
$commentError = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $action = $_POST['action'] ?? 'create_comment';

    if ($action === 'create_comment') {
        require_authenticated();
        require_permission('comments', 'create');

        $postThreadId = (int) ($_POST['thread_id'] ?? 0);
        $body         = trim($_POST['body'] ?? '');
        $replyToId    = (int) ($_POST['reply_to_id'] ?? 0);

        if ($postThreadId !== $threadId || $threadId <= 0) {
            $commentError = 'Invalid thread.';
        } elseif ($body === '' || mb_strlen($body) > 2048) {
            $commentError = 'Comment is required and must be 2048 characters or fewer.';
        } else {
            try {
                create_comment($threadId, (int) current_user_id(), $body, $replyToId);
                header('Location: thread.php?id=' . $threadId . '#replies');
                exit;
            } catch (Throwable $e) {
                $commentError = 'Could not post comment: ' . $e->getMessage();
            }
        }

    } elseif ($action === 'update_comment') {
        require_authenticated();
        require_permission('comments', 'update');

        $commentId = (int) ($_POST['comment_id'] ?? 0);
        $body      = trim($_POST['body'] ?? '');
        $comment   = get_comment_by_id($commentId);

        if ($comment === null || (int) $comment['thread_id'] !== $threadId) {
            $commentError = 'Comment not found.';
        } elseif ($comment['is_deleted']) {
            $commentError = 'Cannot edit a deleted comment.';
            $comment = null;
        } else {
            require_modify_record('comments', (int) $comment['user_id']);
        }

        if ($comment !== null && ($body === '' || mb_strlen($body) > 2048)) {
            $commentError = 'Comment content is required (max 2048 characters).';
        } elseif ($comment !== null) {
            update_comment($commentId, $body);
            header('Location: thread.php?id=' . $threadId . '#comment-' . $commentId);
            exit;
        }

    } elseif ($action === 'delete_comment') {
        require_authenticated();
        require_permission('comments', 'delete');

        $commentId = (int) ($_POST['comment_id'] ?? 0);
        $comment   = get_comment_by_id($commentId);

        if ($comment === null || (int) $comment['thread_id'] !== $threadId) {
            $commentError = 'Comment not found.';
        } else {
            require_delete_record('comments', (int) $comment['user_id']);
            delete_comment($commentId);
            header('Location: thread.php?id=' . $threadId . '#replies');
            exit;
        }

    } elseif ($action === 'vote_thread') {
        require_authenticated();
        require_permission('votes', 'create');

        $vote = (int) ($_POST['vote'] ?? 0);
        if ($vote !== 1 && $vote !== -1) {
            $commentError = 'Invalid vote.';
        } else {
            cast_vote('thread', $threadId, $vote);
            header('Location: thread.php?id=' . $threadId);
            exit;
        }

    } elseif ($action === 'vote_comment') {
        require_authenticated();
        require_permission('votes', 'create');

        $commentId = (int) ($_POST['comment_id'] ?? 0);
        $vote      = (int) ($_POST['vote']       ?? 0);
        $comment   = get_comment_by_id($commentId);

        if ($comment === null || (int) $comment['thread_id'] !== $threadId) {
            $commentError = 'Comment not found.';
        } elseif ($comment['is_deleted']) {
            $commentError = 'Cannot vote on a deleted comment.';
        } elseif ($vote !== 1 && $vote !== -1) {
            $commentError = 'Invalid vote.';
        } else {
            cast_vote('comment', $commentId, $vote);
            header('Location: thread.php?id=' . $threadId . '#comment-' . $commentId);
            exit;
        }

    } elseif ($action === 'report_thread') {
        require_authenticated();
        require_permission('reports', 'create');

        $reason = trim($_POST['reason'] ?? '');
        if ($reason === '' || mb_strlen($reason) > 512) {
            $commentError = 'Report reason is required (max 512 characters).';
        } elseif (!submit_report('thread', $threadId, $reason)) {
            $commentError = 'You have already reported this thread.';
        } else {
            header('Location: thread.php?id=' . $threadId);
            exit;
        }

    } elseif ($action === 'report_comment') {
        require_authenticated();
        require_permission('reports', 'create');

        $commentId = (int) ($_POST['comment_id'] ?? 0);
        $reason    = trim($_POST['reason']        ?? '');
        $comment   = get_comment_by_id($commentId);

        if ($comment === null || (int) $comment['thread_id'] !== $threadId) {
            $commentError = 'Comment not found.';
        } elseif ($comment['is_deleted']) {
            $commentError = 'Cannot report a deleted comment.';
        } elseif ($reason === '' || mb_strlen($reason) > 512) {
            $commentError = 'Report reason is required (max 512 characters).';
        } elseif (!submit_report('comment', $commentId, $reason)) {
            $commentError = 'You have already reported this comment.';
        } else {
            header('Location: thread.php?id=' . $threadId . '#comment-' . $commentId);
            exit;
        }
    }
}

try {
    $thread = get_thread_by_id($threadId);
} catch (Throwable $e) {
    $thread = null;
}

if ($thread === null) {
    http_response_code(404);
    $pageTitle = 'Thread Not Found';
    require __DIR__ . '/includes/header.php';
    echo '<main class="page-main"><div class="container narrow">';
    echo '<div class="card error-card"><h1>Thread Not Found</h1>';
    echo '<p>The discussion you are looking for does not exist.</p>';
    echo '<a class="btn btn-primary" href="discussions.php">Back to Discussions</a></div></div></main>';
    require __DIR__ . '/includes/footer.php';
    exit;
}

$module               = get_module_by_id((int) $thread['module_id']);
$comments             = get_comments_for_thread($threadId);
$commentTree          = build_comment_tree($comments);
$replyCount           = count($comments);
$canEditThread        = can_modify_record('threads', (int) $thread['author_id']);
$userVoteOnThread     = get_user_vote('thread', $threadId);
$userHasReportedThread = has_reported('thread', $threadId);

$pageTitle = $thread['title'];
$showNav   = true;

require __DIR__ . '/includes/header.php';
?>
<main class="page-main">
    <div class="container">
        <a href="discussions.php" class="back-link">&larr; Back to Discussions</a>

        <article class="thread-detail">
            <div class="thread-meta">
                <span class="thread-avatar" aria-hidden="true"><?= e($thread['initial']) ?></span>
                <span class="thread-author"><?= e($thread['author']) ?></span>
                <?php if ($thread['author_is_moderator']): ?>
                    <span class="user-role-badge moderator-badge">Moderator</span>
                <?php else: ?>
                    <span class="user-info-badge"><?= e($thread['author_program']) ?> &middot; <?= e($thread['author_cohort']) ?></span>
                <?php endif; ?>
                <span class="thread-time">Created at: <?= e($thread['created_at']) ?></span>
                <?php if ($canEditThread): ?>
                    <a href="edit-thread.php?id=<?= $threadId ?>" class="nav-link" style="margin-left:auto;">Edit</a>
                <?php endif; ?>
            </div>
            <h1><?= e($thread['title']) ?></h1>
            <p class="thread-body"><?= format_body($thread['body']) ?></p>
            <div class="tags">
                <?php if ($module): ?>
                    <span class="tag tag-module-full"><?= e(module_display_name($module)) ?></span>
                <?php endif; ?>
                <span class="tag tag-topic"><?= e($thread['topic_name']) ?></span>
            </div>
            <div class="thread-stats">
                <span class="stat">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
                    </svg>
                    <?= $replyCount ?> <?= $replyCount === 1 ? 'reply' : 'replies' ?>
                </span>
            </div>

            <!-- ── Vote & Report row ─────────────────────────────────────── -->
            <div class="vote-report-row">
                <div class="vote-group">
                    <?php if (can('votes', 'create')): ?>
                        <form method="post" action="thread.php?id=<?= $threadId ?>" class="vote-form">
                            <input type="hidden" name="action" value="vote_thread">
                            <button type="submit" name="vote" value="1"
                                    class="vote-btn like<?= $userVoteOnThread === 1 ? ' active' : '' ?>"
                                    title="Like">
                                👍 <span><?= (int) $thread['likes_count'] ?></span>
                            </button>
                            <button type="submit" name="vote" value="-1"
                                    class="vote-btn dislike<?= $userVoteOnThread === -1 ? ' active' : '' ?>"
                                    title="Dislike">
                                👎 <span><?= (int) $thread['dislikes_count'] ?></span>
                            </button>
                        </form>
                    <?php else: ?>
                        <span class="vote-counts">
                            <span class="vote-btn like">👍 <?= (int) $thread['likes_count'] ?></span>
                            <span class="vote-btn dislike">👎 <?= (int) $thread['dislikes_count'] ?></span>
                        </span>
                    <?php endif; ?>
                </div>

                <?php if (can('reports', 'create')): ?>
                    <?php if (!$userHasReportedThread): ?>
                        <button type="button" class="report-toggle-btn"
                                onclick="toggleReportForm('report-thread-<?= $threadId ?>')">
                            🚩 Report
                        </button>
                    <?php else: ?>
                        <span class="reported-label">🚩 Reported</span>
                    <?php endif; ?>
                <?php endif; ?>
            </div>

            <?php if (can('reports', 'create') && !$userHasReportedThread): ?>
            <form id="report-thread-<?= $threadId ?>" method="post"
                  action="thread.php?id=<?= $threadId ?>"
                  class="report-form" hidden>
                <input type="hidden" name="action" value="report_thread">
                <div class="form-group">
                    <label for="report-thread-reason">Reason for reporting</label>
                    <textarea id="report-thread-reason" name="reason" rows="2" maxlength="512"
                              placeholder="Describe why you are reporting this thread…" required></textarea>
                </div>
                <div class="report-form-actions">
                    <button type="submit" class="btn btn-danger btn-sm">Submit Report</button>
                    <button type="button" class="btn btn-secondary btn-sm"
                            onclick="toggleReportForm('report-thread-<?= $threadId ?>')">Cancel</button>
                </div>
            </form>
            <?php endif; ?>
        </article>

        <section class="replies-section" id="replies" aria-labelledby="replies-heading">
            <h2 id="replies-heading">Replies (<?= $replyCount ?>)</h2>

            <?php if ($commentError !== ''): ?>
                <div class="alert alert-error" role="alert"><?= e($commentError) ?></div>
            <?php endif; ?>

            <?php if (can('comments', 'create')): ?>
                <form class="reply-form" method="post" action="thread.php?id=<?= $threadId ?>#replies">
                    <input type="hidden" name="action" value="create_comment">
                    <input type="hidden" name="thread_id" value="<?= $threadId ?>">
                    <div class="form-group">
                        <label class="visually-hidden" for="reply-body">Your reply</label>
                        <textarea
                            id="reply-body"
                            name="body"
                            placeholder="Share your thoughts..."
                            rows="4"
                            maxlength="2048"
                            required
                        ></textarea>
                    </div>
                    <button type="submit" class="btn btn-primary">Post Reply</button>
                </form>
            <?php else: ?>
                <div class="reply-form readonly-notice">
                    <a href="login.php">Sign in</a> to post a reply.
                </div>
            <?php endif; ?>

            <div class="comment-list">
                <?php render_comments($commentTree, $threadId); ?>
            </div>
        </section>
    </div>
</main>
<script>
function toggleMoreReplies(btn, panelId) {
    const panel = document.getElementById(panelId);
    panel.hidden = !panel.hidden;
    btn.textContent = panel.hidden ? btn.dataset.label : '↑ Hide replies';
}

function toggleReportForm(formId) {
    const form = document.getElementById(formId);
    if (form) form.hidden = !form.hidden;
}
</script>
<?php require __DIR__ . '/includes/footer.php'; ?>
