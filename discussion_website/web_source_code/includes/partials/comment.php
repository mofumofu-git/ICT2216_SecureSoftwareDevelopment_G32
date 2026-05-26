<?php
declare(strict_types=1);

/** @var array $comment */
/** @var int   $threadIdForPartial */
/** @var bool  $nested */
$threadId  = $threadIdForPartial ?? ($threadId ?? 0);
$nested    = $nested ?? ($comment['reply_to_id'] !== 0);
$isDeleted = (bool) ($comment['is_deleted'] ?? false);

// Deleted comments: lock down all mutating actions
$canReply  = !$isDeleted && can('comments', 'create');
$canEdit   = !$isDeleted && can_modify_record('comments', (int) $comment['user_id']);
$canDelete = !$isDeleted && can_delete_record('comments', (int) $comment['user_id']);
$canVote   = !$isDeleted && can('votes',   'create');
$canReport = !$isDeleted && can('reports', 'create');

$userVote        = (int)  ($comment['user_vote']         ?? 0);
$userHasReported = (bool) ($comment['user_has_reported'] ?? false);
$likesCount      = (int)  ($comment['likes_count']       ?? 0);
$dislikesCount   = (int)  ($comment['dislikes_count']    ?? 0);
$commentId       = (int)   $comment['id'];
?>
<div class="comment<?= $nested ? ' nested' : '' ?><?= $isDeleted ? ' comment-deleted' : '' ?>"
     id="comment-<?= $commentId ?>">

    <div class="comment-header">
        <div class="comment-meta">
            <?php if ($isDeleted): ?>
                <span class="thread-avatar thread-avatar--deleted" aria-hidden="true">?</span>
                <span class="comment-author comment-author--deleted">[deleted]</span>
            <?php else: ?>
                <span class="thread-avatar" aria-hidden="true"><?= e($comment['initial']) ?></span>
                <span class="comment-author"><?= e($comment['author']) ?></span>
                <?php if ($comment['is_moderator']): ?>
                    <span class="user-role-badge moderator-badge">Moderator</span>
                <?php else: ?>
                    <span class="user-info-badge"><?= e($comment['enrolled_program']) ?> &middot; <?= e($comment['cohort']) ?></span>
                <?php endif; ?>
            <?php endif; ?>
            <span class="comment-time">Created at: <?= e($comment['created_at']) ?></span>
        </div>
    </div>

    <?php if ($isDeleted): ?>
        <p class="comment-body comment-body--deleted"><?= format_body($comment['body']) ?></p>
    <?php else: ?>
        <p class="comment-body"><?= format_body($comment['body']) ?></p>
    <?php endif; ?>

    <?php if (!$isDeleted): ?>
    <div class="comment-actions">
        <!-- Reply / Edit / Delete -->
        <?php if ($canReply): ?>
            <button
                type="button"
                class="comment-reply-btn"
                data-reply-to="<?= $commentId ?>"
                aria-expanded="false"
            >Reply</button>
        <?php endif; ?>
        <?php if ($canEdit): ?>
            <button type="button" class="comment-reply-btn comment-edit-btn"
                    data-edit="<?= $commentId ?>">Edit</button>
        <?php endif; ?>
        <?php if ($canDelete): ?>
            <form method="post" action="thread.php?id=<?= (int) $threadId ?>#replies"
                  style="display:inline;"
                  onsubmit="return confirm('Delete this comment? It will be replaced with a placeholder.');">
                <input type="hidden" name="action"     value="delete_comment">
                <input type="hidden" name="comment_id" value="<?= $commentId ?>">
                <button type="submit" class="comment-reply-btn" style="color:#991b1b;">Delete</button>
            </form>
        <?php endif; ?>

        <!-- Vote buttons -->
        <span class="comment-vote-group">
            <?php if ($canVote): ?>
                <form method="post"
                      action="thread.php?id=<?= (int) $threadId ?>#comment-<?= $commentId ?>"
                      class="vote-form">
                    <input type="hidden" name="action"     value="vote_comment">
                    <input type="hidden" name="comment_id" value="<?= $commentId ?>">
                    <button type="submit" name="vote" value="1"
                            class="vote-btn like<?= $userVote === 1 ? ' active' : '' ?>"
                            title="Like">
                        👍 <span><?= $likesCount ?></span>
                    </button>
                    <button type="submit" name="vote" value="-1"
                            class="vote-btn dislike<?= $userVote === -1 ? ' active' : '' ?>"
                            title="Dislike">
                        👎 <span><?= $dislikesCount ?></span>
                    </button>
                </form>
            <?php else: ?>
                <span class="vote-btn like">👍 <?= $likesCount ?></span>
                <span class="vote-btn dislike">👎 <?= $dislikesCount ?></span>
            <?php endif; ?>
        </span>

        <!-- Report -->
        <?php if ($canReport): ?>
            <?php if (!$userHasReported): ?>
                <button type="button" class="report-toggle-btn"
                        onclick="toggleReportForm('report-comment-<?= $commentId ?>')">
                    🚩 Report
                </button>
            <?php else: ?>
                <span class="reported-label">🚩 Reported</span>
            <?php endif; ?>
        <?php endif; ?>
    </div>

    <!-- Nested reply form -->
    <?php if ($canReply): ?>
        <form
            class="reply-form nested-reply-form"
            method="post"
            action="thread.php?id=<?= (int) $threadId ?>#comment-<?= $commentId ?>"
            hidden
        >
            <input type="hidden" name="action"      value="create_comment">
            <input type="hidden" name="thread_id"   value="<?= (int) $threadId ?>">
            <input type="hidden" name="reply_to_id" value="<?= $commentId ?>">
            <div class="form-group">
                <textarea name="body" rows="3" maxlength="2048" required
                          placeholder="Write a reply..."></textarea>
            </div>
            <button type="submit" class="btn btn-primary btn-sm">Post Reply</button>
        </form>
    <?php endif; ?>

    <!-- Edit form -->
    <?php if ($canEdit): ?>
        <form
            class="reply-form nested-reply-form comment-edit-form"
            method="post"
            action="thread.php?id=<?= (int) $threadId ?>#comment-<?= $commentId ?>"
            hidden
            data-edit-form="<?= $commentId ?>"
        >
            <input type="hidden" name="action"     value="update_comment">
            <input type="hidden" name="comment_id" value="<?= $commentId ?>">
            <div class="form-group">
                <textarea name="body" rows="3" maxlength="2048"
                          required><?= e($comment['body']) ?></textarea>
            </div>
            <button type="submit" class="btn btn-primary btn-sm">Save</button>
        </form>
    <?php endif; ?>

    <!-- Report form -->
    <?php if ($canReport && !$userHasReported): ?>
        <form
            id="report-comment-<?= $commentId ?>"
            class="reply-form nested-reply-form report-form"
            method="post"
            action="thread.php?id=<?= (int) $threadId ?>#comment-<?= $commentId ?>"
            hidden
        >
            <input type="hidden" name="action"     value="report_comment">
            <input type="hidden" name="comment_id" value="<?= $commentId ?>">
            <div class="form-group">
                <textarea name="reason" rows="2" maxlength="512" required
                          placeholder="Describe why you are reporting this comment…"></textarea>
            </div>
            <div class="report-form-actions">
                <button type="submit" class="btn btn-danger btn-sm">Submit Report</button>
                <button type="button" class="btn btn-secondary btn-sm"
                        onclick="toggleReportForm('report-comment-<?= $commentId ?>')">Cancel</button>
            </div>
        </form>
    <?php endif; ?>
    <?php endif; // !$isDeleted ?>

</div>
