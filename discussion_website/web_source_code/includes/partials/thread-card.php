<?php
declare(strict_types=1);

/** @var array $thread */
$moduleLabel = $thread['module_name'] ?? '';
if (str_contains($moduleLabel, ' - ')) {
    $moduleLabel = explode(' - ', $moduleLabel, 2)[0];
}
?>
<article class="thread-card">
    <a class="card-link" href="thread.php?id=<?= (int) $thread['id'] ?>">
        <div class="thread-meta">
            <span class="thread-avatar" aria-hidden="true"><?= e($thread['initial']) ?></span>
            <span class="thread-author"><?= e($thread['author']) ?></span>
            <?php if (!empty($thread['author_is_moderator'])): ?>
                <span class="user-role-badge moderator-badge">Moderator</span>
            <?php else: ?>
                <span class="user-info-badge"><?= e($thread['author_program'] ?? '') ?> &middot; <?= e($thread['author_cohort'] ?? '') ?></span>
            <?php endif; ?>
            <span class="thread-time">Created at: <?= e($thread['created_at']) ?></span>
        </div>
        <h2><?= e($thread['title']) ?></h2>
        <p class="thread-excerpt"><?= e($thread['excerpt']) ?></p>
        <div class="tags">
            <?php if ($moduleLabel !== ''): ?>
                <span class="tag tag-module"><?= e($moduleLabel) ?></span>
            <?php endif; ?>
            <span class="tag tag-topic"><?= e($thread['topic_name']) ?></span>
        </div>
        <div class="thread-stats">
            <span class="stat">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                    <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
                </svg>
                <?= (int) $thread['reply_count'] ?> replies
            </span>
            <span class="stat">👍 <?= (int) ($thread['likes_count'] ?? 0) ?></span>
            <span class="stat">👎 <?= (int) ($thread['dislikes_count'] ?? 0) ?></span>
        </div>
    </a>
</article>
