(function () {
    const moduleSelect = document.getElementById('module_id');
    const topicSelect = document.getElementById('topic_id');
    const submitBtn = document.querySelector('#new-post-form button[type="submit"]');

    if (!moduleSelect || !topicSelect) {
        return;
    }

    const loadTopics = async (moduleId) => {
        topicSelect.innerHTML = '<option value="">Loading...</option>';
        topicSelect.disabled = true;
        if (submitBtn) {
            submitBtn.disabled = true;
        }

        if (!moduleId) {
            topicSelect.innerHTML = '<option value="">Select topic...</option>';
            return;
        }

        try {
            const response = await fetch(`new-post.php?module_id=${moduleId}&format=json`);
            const topics = await response.json();
            topicSelect.innerHTML = '<option value="">Select topic...</option>';

            topics.forEach((topic) => {
                const option = document.createElement('option');
                option.value = topic.id;
                option.textContent = topic.name;
                topicSelect.appendChild(option);
            });

            topicSelect.disabled = topics.length === 0;
            if (submitBtn) {
                submitBtn.disabled = topics.length === 0;
            }
        } catch {
            topicSelect.innerHTML = '<option value="">Could not load topics</option>';
        }
    };

    moduleSelect.addEventListener('change', () => {
        loadTopics(moduleSelect.value);
    });
})();
