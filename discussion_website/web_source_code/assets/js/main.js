/**
 * CourseDiscuss — minimal client-side helpers.
 */
(function () {
    const hideAllForms = () => {
        document.querySelectorAll('.nested-reply-form').forEach((f) => f.setAttribute('hidden', ''));
        document.querySelectorAll('.comment-reply-btn[data-reply-to]').forEach((b) => b.setAttribute('aria-expanded', 'false'));
    };

    document.querySelectorAll('.comment-reply-btn[data-reply-to]').forEach((button) => {
        button.addEventListener('click', () => {
            const commentEl = button.closest('.comment');
            const form = commentEl?.querySelector('.nested-reply-form:not(.comment-edit-form)');
            if (!form) return;

            const isHidden = form.hasAttribute('hidden');
            hideAllForms();
            if (isHidden) {
                form.removeAttribute('hidden');
                button.setAttribute('aria-expanded', 'true');
                form.querySelector('textarea')?.focus();
            }
        });
    });

    document.querySelectorAll('.comment-edit-btn').forEach((button) => {
        button.addEventListener('click', () => {
            const id = button.getAttribute('data-edit');
            const form = document.querySelector(`[data-edit-form="${id}"]`);
            if (!form) return;

            const isHidden = form.hasAttribute('hidden');
            hideAllForms();
            if (isHidden) {
                form.removeAttribute('hidden');
                form.querySelector('textarea')?.focus();
            }
        });
    });
})();
