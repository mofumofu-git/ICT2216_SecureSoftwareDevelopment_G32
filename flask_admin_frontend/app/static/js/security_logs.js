(() => {
    "use strict";

    const viewer = document.getElementById("log-viewer");
    const empty = document.getElementById("log-empty");
    const pageTitle = document.getElementById("log-page-title");
    const pageSubtitle = document.getElementById("log-page-subtitle");
    const tableHeader = document.getElementById("log-table-header");
    const eventNameHeader = document.getElementById("event-name-header");
    const tableBody = document.getElementById("log-table-body");
    const status = document.getElementById("stream-status");
    const filter = document.getElementById("service-filter");
    const outcomeFilter = document.getElementById("outcome-filter");
    const search = document.getElementById("log-search");
    const timeSort = document.getElementById("time-sort");
    const resetFilters = document.getElementById("reset-filters");
    const clearButton = document.getElementById("clear-logs");
    const logTabs = document.querySelectorAll("[data-log-view]");
    const securityAlertCount = document.getElementById("security-alert-count");
    const maxVisibleEvents = 500;
    const maxRememberedEvents = 5000;
    const sharedFixedKeys = new Set([
        "log_id", "timestamp", "service", "outcome", "event", "event_name", "action"
    ]);
    const canonicalActionNames = new Map([
        ["moderator_hide_comment", "hide_comment"],
        ["moderator_delete_comment", "delete_comment"],
        ["moderator_delete_thread", "delete_thread"],
        ["moderator_dismiss_report", "dismiss_report"],
        ["update_admin_profile", "update_profile"],
        ["update_user_profile", "update_profile"],
        ["change_admin_password", "change_password"],
        ["change_user_password", "change_password"],
    ]);
    const securityAlertEventNames = new Set([
        "security_alert_triggered",
        "authn_login_failure",
        "authn_login_rate_limited",
        "password_reset_request_rate_limited",
        "password_reset_rate_limited",
        "password_reset_failure",
        "csrf_validation_failed",
        "session_validation_failed",
        "authorization_failure",
        "service_authentication_failure",
    ]);
    const detailKeysByType = {
        security: [],
        activity: [],
    };
    const headerLabels = new Map([
        ["changed_field", "Changed Fields"],
        ["source_ip", "Source IP"],
        ["http_method", "HTTP Method"],
        ["http_status", "HTTP Status"],
    ]);
    const headerAcronyms = new Map([
        ["csrf", "CSRF"],
        ["http", "HTTP"],
        ["id", "ID"],
        ["ip", "IP"],
        ["rpc", "RPC"],
        ["url", "URL"],
    ]);
    const seenEventKeys = new Set();
    const seenEventQueue = [];
    let eventSequence = 0;
    let activeLogView = "security";
    let securityStreamConnected = false;
    let activityStreamConnected = false;

    if (!viewer || !pageTitle || !pageSubtitle || !tableHeader || !eventNameHeader || !tableBody || !outcomeFilter || !search || !timeSort || !resetFilters || !securityAlertCount || !window.EventSource) {
        if (status) status.textContent = "Live streaming unsupported";
        return;
    }

    const formatValue = (value) => value !== null && typeof value === "object"
        ? JSON.stringify(value)
        : String(value ?? "null");

    const formatLogId = (value) => Number.isInteger(value) && value > 0
        ? String(value)
        : "Legacy record";

    const formatHeader = (key) => {
        if (headerLabels.has(key)) return headerLabels.get(key);
        return String(key)
            .split("_")
            .filter(Boolean)
            .map((word) => headerAcronyms.get(word.toLowerCase())
                || `${word.charAt(0).toUpperCase()}${word.slice(1).toLowerCase()}`)
            .join(" ");
    };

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

    const updateStreamStatus = () => {
        const allConnected = securityStreamConnected && activityStreamConnected;
        status.textContent = allConnected ? "Live" : "Reconnecting…";
        status.classList.toggle("is-live", allConnected);
    };

    const appendCell = (row, content, className = "", columnKey = "") => {
        const cell = document.createElement("td");
        if (className) cell.className = className;
        if (columnKey) cell.dataset.columnKey = columnKey;
        if (content instanceof Node) {
            cell.appendChild(content);
        } else {
            cell.textContent = content;
        }
        row.appendChild(cell);
    };

    const renderDetailHeaders = () => {
        tableHeader.querySelectorAll("[data-detail-key]").forEach((header) => header.remove());
        const schemaType = ["activity", "moderation"].includes(activeLogView)
            ? "activity"
            : "security";
        detailKeysByType[schemaType].forEach((key) => {
            const header = document.createElement("th");
            header.scope = "col";
            header.dataset.detailKey = key;
            header.dataset.columnKey = key;
            header.dataset.optionalColumn = "true";
            header.textContent = formatHeader(key);
            tableHeader.appendChild(header);
        });
    };

    const registerDetailColumns = (event, logType) => {
        const detailKeys = detailKeysByType[logType];
        let columnsChanged = false;
        Object.keys(event).forEach((key) => {
            if (sharedFixedKeys.has(key) || detailKeys.includes(key)) return;

            detailKeys.push(key);
            columnsChanged = true;

            tableBody.querySelectorAll(`.log-entry[data-log-type="${logType}"]`).forEach((existingRow) => {
                appendCell(existingRow, "", "log-detail-value", key);
            });
        });
        const activeSchemaType = ["activity", "moderation"].includes(activeLogView)
            ? "activity"
            : "security";
        if (columnsChanged && activeSchemaType === logType) renderDetailHeaders();
    };

    const normalizeActivityEvent = (rawEvent) => {
        const event = {...rawEvent};
        if (!Object.hasOwn(event, "action") && Object.hasOwn(event, "event")) {
            event.action = event.event;
        }
        delete event.event;
        const originalAction = String(event.action || "");
        event.action = canonicalActionNames.get(originalAction) || originalAction;
        if (!Object.hasOwn(event, "event_name")) {
            const isModerationAction = originalAction.startsWith("moderator_");
            event.event_name = isModerationAction
                ? "moderator_action"
                : event.service === "admin_frontend" ? "admin_action" : "user_action";
        }
        if (Object.hasOwn(event, "feature") && Object.hasOwn(event, "target_feature_id")) {
            const idKey = event.feature === "reply"
                ? "reply_to_id"
                : event.feature === "user"
                    ? "target_user_id"
                    : event.feature === "module"
                        ? "target_module_id"
                        : `${event.feature}_id`;
            if (!Object.hasOwn(event, idKey)) event[idKey] = event.target_feature_id;
            delete event.feature;
            delete event.target_feature_id;
        }
        if (["thread", "comment"].includes(String(event.target_type)) && event.target_id) {
            const idKey = `${event.target_type}_id`;
            if (!Object.hasOwn(event, idKey)) event[idKey] = event.target_id;
        }
        delete event.target_type;
        delete event.target_id;
        if (Object.hasOwn(event, "user_id") && !Object.hasOwn(event, "target_user_id")) {
            event.target_user_id = event.user_id;
            delete event.user_id;
        }
        if (Object.hasOwn(event, "is_moderator") && !Object.hasOwn(event, "assigned_role")) {
            event.assigned_role = ["1", "true"].includes(String(event.is_moderator).toLowerCase())
                ? "moderator"
                : "student";
            delete event.is_moderator;
        }
        if (Object.hasOwn(event, "changed_fields") && !Object.hasOwn(event, "changed_field")) {
            const changedFieldValue = Array.isArray(event.changed_fields)
                ? event.changed_fields.join(", ")
                : String(event.changed_fields);
            if (changedFieldValue) event.changed_field = changedFieldValue;
            delete event.changed_fields;
        }
        if (!Object.hasOwn(event, "http_method")) event.http_method = "POST";

        // Keep the transport fields adjacent and in the requested order.
        const orderedEvent = {};
        Object.entries(event).forEach(([key, value]) => {
            if (!["http_status", "http_method"].includes(key)) {
                orderedEvent[key] = value;
            }
        });
        if (Object.hasOwn(event, "http_status")) orderedEvent.http_status = event.http_status;
        orderedEvent.http_method = event.http_method;
        return orderedEvent;
    };

    const normalizeSecurityEvent = (rawEvent) => {
        const event = {...rawEvent};
        if (!Object.hasOwn(event, "event_name") && Object.hasOwn(event, "event")) {
            event.event_name = event.event;
        }
        delete event.event;
        if (Object.hasOwn(event, "action")) {
            event.action = canonicalActionNames.get(String(event.action)) || event.action;
        }
        return event;
    };

    const isDuplicateEvent = (event, logType) => {
        // Reconnecting SSE streams replay recent history. The complete event is
        // used as the key so separate events with different timestamps remain.
        const eventKey = `${logType}:${JSON.stringify(event)}`;
        if (seenEventKeys.has(eventKey)) return true;

        seenEventKeys.add(eventKey);
        seenEventQueue.push(eventKey);
        if (seenEventQueue.length > maxRememberedEvents) {
            seenEventKeys.delete(seenEventQueue.shift());
        }
        return false;
    };

    const isSecurityAlert = (event) =>
        String(event.outcome || "").toLowerCase() === "blocked"
        || securityAlertEventNames.has(String(event.event_name || ""));

    const updateSecurityAlertCount = () => {
        securityAlertCount.textContent = String(
            tableBody.querySelectorAll('.log-entry[data-security-alert="true"]').length
        );
    };

    const rowMatchesActiveView = (row) => activeLogView === "alerts"
        ? row.dataset.logType === "security" && row.dataset.securityAlert === "true"
        : activeLogView === "moderation"
            ? row.dataset.logType === "activity" && row.dataset.moderation === "true"
            : row.dataset.logType === activeLogView;

    const updateColumnVisibility = () => {
        const viewRows = Array.from(tableBody.querySelectorAll(".log-entry"))
            .filter(rowMatchesActiveView);

        tableHeader.querySelectorAll('[data-optional-column="true"]').forEach((header) => {
            const key = header.dataset.columnKey;
            const isUsed = viewRows.some((row) => {
                const cell = Array.from(row.cells).find(
                    (candidate) => candidate.dataset.columnKey === key
                );
                const value = cell ? cell.textContent.trim() : "";
                return value !== "" && value !== "—";
            });
            header.hidden = !isUsed;
            tableBody.querySelectorAll(".log-entry").forEach((row) => {
                const cell = Array.from(row.cells).find(
                    (candidate) => candidate.dataset.columnKey === key
                );
                if (cell) cell.hidden = !isUsed;
            });
        });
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

    const renderEvent = (event, logType) => {
        if (isDuplicateEvent(event, logType)) return;

        empty.hidden = true;
        registerDetailColumns(event, logType);

        const row = document.createElement("tr");
        row.className = "log-entry";
        row.dataset.service = String(event.service || "unknown");
        row.dataset.logType = logType;
        row.dataset.eventName = String(event.event_name || "unknown");
        row.dataset.moderation = String(
            logType === "activity" && row.dataset.eventName === "moderator_action"
        );
        row.dataset.securityAlert = String(logType === "security" && isSecurityAlert(event));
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
        name.textContent = String(event.event_name || "security_log");
        const action = document.createElement("span");
        action.className = "log-action-name";
        action.textContent = String(event.action || "—");

        appendCell(row, formatLogId(event.log_id), "", "log_id");
        appendCell(row, timestamp, "", "timestamp");
        appendCell(row, service, "", "service");
        appendCell(row, outcome, "", "outcome");
        appendCell(row, name, "", "event_name");
        appendCell(row, action, "", "action");
        detailKeysByType[logType].forEach((key) => {
            appendCell(
                row,
                Object.hasOwn(event, key) ? formatValue(event[key]) : "",
                "log-detail-value",
                key
            );
        });

        tableBody.prepend(row);

        while (tableBody.children.length > maxVisibleEvents) {
            const oldestReceivedRow = Array.from(tableBody.children).reduce((oldest, candidate) =>
                Number(candidate.dataset.sequence) < Number(oldest.dataset.sequence) ? candidate : oldest
            );
            oldestReceivedRow.remove();
        }
        sortRows();
        updateSecurityAlertCount();
        applyFilter();
    };

    const applyFilter = () => {
        const selectedService = filter.value;
        const selectedOutcome = outcomeFilter.value;
        const searchTerm = search.value.trim().toLowerCase();
        let visibleRows = 0;
        let viewRows = 0;

        viewer.querySelectorAll(".log-entry").forEach((row) => {
            const serviceMatches = selectedService === "all" || row.dataset.service === selectedService;
            const outcomeMatches = selectedOutcome === "all" || row.dataset.outcome === selectedOutcome;
            const searchMatches = !searchTerm || Array.from(row.cells).some((cell) =>
                cell.textContent.toLowerCase().includes(searchTerm)
            );
            const viewMatches = rowMatchesActiveView(row);
            if (viewMatches) viewRows += 1;
            row.hidden = !(serviceMatches && outcomeMatches && searchMatches && viewMatches);
            if (!row.hidden) visibleRows += 1;
        });

        const logLabel = ["activity", "moderation"].includes(activeLogView)
            ? `${activeLogView} records`
            : activeLogView === "alerts"
                ? "security alerts"
                : "security events";
        empty.textContent = viewRows > 0 ? `No ${logLabel} match the filters.` : `Waiting for ${logLabel}…`;
        empty.hidden = visibleRows > 0;
        updateColumnVisibility();
    };

    filter.addEventListener("change", applyFilter);
    outcomeFilter.addEventListener("change", applyFilter);
    search.addEventListener("input", applyFilter);
    logTabs.forEach((tab) => {
        tab.addEventListener("click", () => {
            activeLogView = tab.dataset.logView;
            logTabs.forEach((candidate) => {
                candidate.setAttribute("aria-selected", String(candidate === tab));
            });
            const isActivity = activeLogView === "activity";
            const isModeration = activeLogView === "moderation";
            const isAlertView = activeLogView === "alerts";
            pageTitle.textContent = isModeration
                ? "Moderation Logs"
                : isActivity
                ? "Activity Logs"
                : isAlertView ? "Security Alerts" : "Security Logs";
            eventNameHeader.textContent = "Event Name";
            pageSubtitle.textContent = isModeration
                ? "Live audit records for moderator actions."
                : isActivity
                ? "Live audit records for user, moderator and administrator actions."
                : isAlertView
                    ? "Security events matching the implemented alert rules."
                    : "Live security events from all application services.";
            renderDetailHeaders();
            applyFilter();
        });
    });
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
        detailKeysByType.security.length = 0;
        detailKeysByType.activity.length = 0;
        updateSecurityAlertCount();
        updateColumnVisibility();
        empty.textContent = ["activity", "moderation"].includes(activeLogView)
            ? `Waiting for ${activeLogView} records…`
            : activeLogView === "alerts"
                ? "Waiting for security alerts…"
                : "Waiting for security events…";
        empty.hidden = false;
    });

    updateColumnVisibility();

    const source = new EventSource("/security-logs/stream");
    source.addEventListener("ready", () => {
        securityStreamConnected = true;
        updateStreamStatus();
    });
    source.addEventListener("security_log", (message) => {
        try {
            renderEvent(normalizeSecurityEvent(JSON.parse(message.data)), "security");
        } catch (_error) {
            // Ignore malformed events instead of inserting untrusted markup.
        }
    });
    source.onerror = () => {
        securityStreamConnected = false;
        updateStreamStatus();
    };

    const activitySource = new EventSource("/activity-logs/stream");
    activitySource.addEventListener("ready", () => {
        activityStreamConnected = true;
        updateStreamStatus();
    });
    activitySource.addEventListener("activity_log", (message) => {
        try {
            renderEvent(normalizeActivityEvent(JSON.parse(message.data)), "activity");
        } catch (_error) {
            // Ignore malformed events instead of inserting untrusted markup.
        }
    });
    activitySource.onerror = () => {
        activityStreamConnected = false;
        updateStreamStatus();
    };
})();
