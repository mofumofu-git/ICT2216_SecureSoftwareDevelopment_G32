(() => {
    "use strict";

    const viewer = document.getElementById("log-viewer");
    const empty = document.getElementById("log-empty");
    const tableHeader = document.getElementById("log-table-header");
    const tableBody = document.getElementById("log-table-body");
    const status = document.getElementById("stream-status");
    const filter = document.getElementById("service-filter");
    const outcomeFilter = document.getElementById("outcome-filter");
    const search = document.getElementById("log-search");
    const timeSort = document.getElementById("time-sort");
    const resetFilters = document.getElementById("reset-filters");
    const clearButton = document.getElementById("clear-logs");
    const maxVisibleEvents = 500;
    const maxRememberedEvents = 5000;
    const fixedKeys = new Set(["timestamp", "service", "outcome", "event"]);
    const detailKeys = [];
    const seenEventKeys = new Set();
    const seenEventQueue = [];
    let eventSequence = 0;

    if (!viewer || !tableHeader || !tableBody || !outcomeFilter || !search || !timeSort || !resetFilters || !window.EventSource) {
        if (status) status.textContent = "Live streaming unsupported";
        return;
    }

    const formatValue = (value) => value !== null && typeof value === "object"
        ? JSON.stringify(value)
        : String(value ?? "null");

    const singaporeTimeFormatter = new Intl.DateTimeFormat("en-SG", {
        timeZone: "Asia/Singapore",
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hourCycle: "h23",
    });

    const formatSingaporeTime = (timestamp) => {
        const date = new Date(timestamp);
        return Number.isNaN(date.getTime())
            ? "No timestamp"
            : `${singaporeTimeFormatter.format(date)} SGT`;
    };

    const appendCell = (row, content, className = "") => {
        const cell = document.createElement("td");
        if (className) cell.className = className;
        if (content instanceof Node) {
            cell.appendChild(content);
        } else {
            cell.textContent = content;
        }
        row.appendChild(cell);
    };

    const registerDetailColumns = (event) => {
        Object.keys(event).forEach((key) => {
            if (fixedKeys.has(key) || detailKeys.includes(key)) return;

            detailKeys.push(key);
            const header = document.createElement("th");
            header.scope = "col";
            header.dataset.detailKey = key;
            header.textContent = key;
            tableHeader.appendChild(header);

            tableBody.querySelectorAll(".log-entry").forEach((existingRow) => {
                appendCell(existingRow, "", "log-detail-value");
            });
        });
    };

    const isDuplicateEvent = (event) => {
        // Reconnecting SSE streams replay recent history. The complete event is
        // used as the key so separate events with different timestamps remain.
        const eventKey = JSON.stringify(event);
        if (seenEventKeys.has(eventKey)) return true;

        seenEventKeys.add(eventKey);
        seenEventQueue.push(eventKey);
        if (seenEventQueue.length > maxRememberedEvents) {
            seenEventKeys.delete(seenEventQueue.shift());
        }
        return false;
    };

    const sortRows = () => {
        const direction = timeSort.value === "oldest" ? 1 : -1;
        const rows = Array.from(tableBody.querySelectorAll(".log-entry"));
        rows.sort((first, second) => {
            const firstTime = Date.parse(first.dataset.timestamp);
            const secondTime = Date.parse(second.dataset.timestamp);
            const safeFirstTime = Number.isNaN(firstTime) ? 0 : firstTime;
            const safeSecondTime = Number.isNaN(secondTime) ? 0 : secondTime;
            const timeDifference = (safeFirstTime - safeSecondTime) * direction;
            if (timeDifference !== 0) return timeDifference;
            return (Number(first.dataset.sequence) - Number(second.dataset.sequence)) * direction;
        });
        rows.forEach((row) => tableBody.appendChild(row));
    };

    const renderEvent = (event) => {
        if (isDuplicateEvent(event)) return;

        empty.hidden = true;
        registerDetailColumns(event);

        const row = document.createElement("tr");
        row.className = "log-entry";
        row.dataset.service = String(event.service || "unknown");
        row.dataset.outcome = String(event.outcome || "unknown").toLowerCase();
        row.dataset.timestamp = String(event.timestamp || "");
        row.dataset.sequence = String(++eventSequence);

        const timestamp = document.createElement("time");
        timestamp.dateTime = String(event.timestamp || "");
        timestamp.textContent = formatSingaporeTime(event.timestamp);
        const service = document.createElement("span");
        service.className = "log-service";
        service.textContent = row.dataset.service;
        const outcome = document.createElement("span");
        outcome.className = `log-outcome log-outcome-${String(event.outcome || "unknown").toLowerCase()}`;
        outcome.textContent = String(event.outcome || "unknown");

        const name = document.createElement("span");
        name.className = "log-event-name";
        name.textContent = String(event.event || "security_log");

        appendCell(row, timestamp);
        appendCell(row, service);
        appendCell(row, outcome);
        appendCell(row, name);
        detailKeys.forEach((key) => {
            appendCell(row, Object.hasOwn(event, key) ? formatValue(event[key]) : "", "log-detail-value");
        });

        tableBody.prepend(row);

        while (tableBody.children.length > maxVisibleEvents) {
            const oldestReceivedRow = Array.from(tableBody.children).reduce((oldest, candidate) =>
                Number(candidate.dataset.sequence) < Number(oldest.dataset.sequence) ? candidate : oldest
            );
            oldestReceivedRow.remove();
        }
        sortRows();
        applyFilter();
    };

    const applyFilter = () => {
        const selectedService = filter.value;
        const selectedOutcome = outcomeFilter.value;
        const searchTerm = search.value.trim().toLowerCase();
        let visibleRows = 0;

        viewer.querySelectorAll(".log-entry").forEach((row) => {
            const serviceMatches = selectedService === "all" || row.dataset.service === selectedService;
            const outcomeMatches = selectedOutcome === "all" || row.dataset.outcome === selectedOutcome;
            const searchMatches = !searchTerm || Array.from(row.cells).some((cell) =>
                cell.textContent.toLowerCase().includes(searchTerm)
            );
            row.hidden = !(serviceMatches && outcomeMatches && searchMatches);
            if (!row.hidden) visibleRows += 1;
        });

        const hasRows = tableBody.children.length > 0;
        empty.textContent = hasRows ? "No security events match the filters." : "Waiting for security events…";
        empty.hidden = !hasRows || visibleRows > 0;
    };

    filter.addEventListener("change", applyFilter);
    outcomeFilter.addEventListener("change", applyFilter);
    search.addEventListener("input", applyFilter);
    timeSort.addEventListener("change", () => {
        sortRows();
        applyFilter();
    });
    resetFilters.addEventListener("click", () => {
        filter.value = "all";
        outcomeFilter.value = "all";
        search.value = "";
        applyFilter();
    });
    clearButton.addEventListener("click", () => {
        tableBody.replaceChildren();
        tableHeader.querySelectorAll("[data-detail-key]").forEach((header) => header.remove());
        detailKeys.length = 0;
        empty.textContent = "Waiting for security events…";
        empty.hidden = false;
    });

    const source = new EventSource("/security-logs/stream");
    source.addEventListener("ready", () => {
        status.textContent = "Live";
        status.classList.add("is-live");
    });
    source.addEventListener("security_log", (message) => {
        try {
            renderEvent(JSON.parse(message.data));
        } catch (_error) {
            // Ignore malformed events instead of inserting untrusted markup.
        }
    });
    source.onerror = () => {
        status.textContent = "Reconnecting…";
        status.classList.remove("is-live");
    };
})();
