(function () {
    "use strict";

    function filterModerators(id) {
        const search = document.getElementById(`search-${id}`);
        if (!search) return;

        const query = search.value.toLowerCase().trim();
        document.querySelectorAll(`#list-${id} li`).forEach((item) => {
            item.hidden = query !== "" && !item.dataset.name.includes(query);
        });
    }

    function filterAccessUsers(id) {
        const search = document.getElementById(`access-search-${id}`);
        const programSelect = document.getElementById(`access-program-${id}`);
        const cohortSelect = document.getElementById(`access-cohort-${id}`);
        if (!search || !programSelect || !cohortSelect) return;

        const query = search.value.toLowerCase().trim();
        const program = programSelect.value;
        const cohort = cohortSelect.value;
        let shown = 0;

        document.querySelectorAll(`#access-list-${id} li`).forEach((item) => {
            const visible =
                (query === "" || item.dataset.name.includes(query)) &&
                (program === "" || item.dataset.program === program) &&
                (cohort === "" || item.dataset.cohort === cohort);
            item.hidden = !visible;
            if (visible) shown += 1;
        });

        const counter = document.getElementById(`access-count-${id}`);
        if (counter) counter.textContent = `${shown} shown`;
    }

    function setVisibleCheckboxes(listSelector, selected) {
        document.querySelectorAll(`${listSelector} li`).forEach((item) => {
            const checkbox = item.querySelector('input[type="checkbox"]');
            if (!item.hidden && checkbox) checkbox.checked = selected;
        });
    }

    document.addEventListener("submit", (event) => {
        if (!event.target.matches("[data-validate-programs]")) return;

        const selected = event.target.querySelectorAll('input[name="module_programs"]:checked');
        if (selected.length === 0) {
            event.preventDefault();
            window.alert("Select at least one programme for the module.");
        }
    });

    document.addEventListener("input", (event) => {
        if (event.target.matches("[data-moderator-filter]")) {
            filterModerators(event.target.dataset.moderatorFilter);
        } else if (event.target.matches("[data-access-filter]")) {
            filterAccessUsers(event.target.dataset.accessFilter);
        }
    });

    document.addEventListener("change", (event) => {
        if (event.target.matches("select[data-access-filter]")) {
            filterAccessUsers(event.target.dataset.accessFilter);
        }
    });

    document.addEventListener("click", (event) => {
        const panelButton = event.target.closest("[data-module-panel-toggle]");
        if (panelButton) {
            const id = panelButton.dataset.modulePanelToggle;
            const row = document.getElementById(`panel-${id}`);
            if (!row) return;

            row.hidden = !row.hidden;
            if (!row.hidden) {
                const search = document.getElementById(`search-${id}`);
                if (search) search.value = "";
                filterModerators(id);
            }
            return;
        }

        const moderatorButton = event.target.closest("[data-select-moderators]");
        if (moderatorButton) {
            setVisibleCheckboxes(
                `#list-${moderatorButton.dataset.selectModerators}`,
                moderatorButton.dataset.selected === "true"
            );
            return;
        }

        const accessButton = event.target.closest("[data-select-access]");
        if (accessButton) {
            setVisibleCheckboxes(
                `#access-list-${accessButton.dataset.selectAccess}`,
                accessButton.dataset.selected === "true"
            );
        }
    });
}());
