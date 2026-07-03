import json
import os
import time
from collections import deque
from pathlib import Path

from flask import Response, current_app, render_template, stream_with_context

from . import main_bp
from ..auth import administrator_required
from ..logs_monitoring.security_event_logger import log_security_event


SERVICES = (
    "admin_frontend",
    "admin_backend",
    "discussion_frontend",
    "discussion_backend",
)
MAX_EVENT_BYTES = 64 * 1024


def security_log_paths():
    configured = current_app.config.get("SECURITY_LOG_SOURCES")
    if configured:
        return {service: Path(configured[service]) for service in SERVICES}

    source_root = Path(os.environ.get("SECURITY_LOG_SOURCE_ROOT", "/var/log/security-sources"))
    own_log = Path(os.environ.get("SECURITY_LOG_PATH", "/var/log/security/security.jsonl"))
    return {
        "admin_frontend": own_log,
        "admin_backend": source_root / "admin_backend" / "security.jsonl",
        "discussion_frontend": source_root / "discussion_frontend" / "security.jsonl",
        "discussion_backend": source_root / "discussion_backend" / "security.jsonl",
    }


def activity_log_paths():
    configured = current_app.config.get("ACTIVITY_LOG_SOURCES")
    if configured:
        return {service: Path(path) for service, path in configured.items()}

    source_root = Path(os.environ.get("SECURITY_LOG_SOURCE_ROOT", "/var/log/security-sources"))
    own_log = Path(os.environ.get("ACTIVITY_LOG_PATH", "/var/log/security/activity.jsonl"))
    return {
        "admin_frontend": own_log,
        "discussion_frontend": source_root / "discussion_frontend" / "activity.jsonl",
    }


def _event_from_line(service, line):
    if isinstance(line, bytes):
        if len(line) > MAX_EVENT_BYTES:
            return None
        line = line.decode("utf-8", errors="replace")
    elif len(str(line).encode("utf-8", errors="ignore")) > MAX_EVENT_BYTES:
        return None
    if not line:
        return None
    try:
        event = json.loads(line)
    except (TypeError, ValueError):
        return None
    if not isinstance(event, dict):
        return None
    log_id = event.get("log_id")
    if isinstance(log_id, bool) or not isinstance(log_id, int) or log_id <= 0:
        return None
    # The source volume, not a user-controlled JSON field, determines the service.
    event["service"] = service
    return event


def _sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=True, separators=(',', ':'))}\n\n"


def _open_log(path, *, from_end=False):
    try:
        # Binary mode keeps tell()/seek() reliable after iterating to EOF.
        handle = path.open("rb")
        if from_end:
            handle.seek(0, os.SEEK_END)
        return handle
    except OSError:
        return None


def stream_security_logs(
    paths,
    history_lines=200,
    poll_seconds=0.5,
    heartbeat_seconds=15,
    max_connection_seconds=60,
    sse_event="security_log",
):
    handles = {}
    history = []
    connected_at = time.monotonic()

    try:
        for service, path in paths.items():
            handle = _open_log(path)
            if handle is None:
                handles[service] = None
                continue

            recent_lines = deque(handle, maxlen=history_lines)
            handles[service] = handle
            for line in recent_lines:
                event = _event_from_line(service, line)
                if event is not None:
                    history.append(event)

        history.sort(key=lambda item: str(item.get("timestamp", "")))
        yield _sse("ready", {"services": list(paths)})
        for event in history[-history_lines:]:
            yield _sse(sse_event, event)

        last_heartbeat = time.monotonic()
        # Short-lived streams force EventSource to reconnect and pass the full
        # administrator/session validation again, including after logout.
        while time.monotonic() - connected_at < max_connection_seconds:
            for service, path in paths.items():
                handle = handles.get(service)
                try:
                    path_stat = path.stat()
                except OSError:
                    path_stat = None

                if handle is None:
                    if path_stat is not None:
                        handle = _open_log(path)
                        handles[service] = handle
                else:
                    try:
                        open_stat = os.fstat(handle.fileno())
                        if path_stat is None or open_stat.st_ino != path_stat.st_ino:
                            # Drain the renamed file before following the new active file.
                            for line in handle:
                                event = _event_from_line(service, line)
                                if event is not None:
                                    yield _sse(sse_event, event)
                            handle.close()
                            handle = _open_log(path)
                            handles[service] = handle
                        elif handle.tell() > path_stat.st_size:
                            handle.seek(0)
                    except OSError:
                        handle.close()
                        handle = None
                        handles[service] = None

                if handle is not None:
                    for line in handle:
                        event = _event_from_line(service, line)
                        if event is not None:
                            yield _sse(sse_event, event)

            now = time.monotonic()
            if now - last_heartbeat >= heartbeat_seconds:
                yield ": keep-alive\n\n"
                last_heartbeat = now
            time.sleep(poll_seconds)
    finally:
        for handle in handles.values():
            if handle is not None:
                handle.close()


@main_bp.route("/security-logs")
@administrator_required
def security_logs():
    log_security_event("security_log_view_opened", outcome="success", actor_type="administrator")
    return render_template("security_logs.html", services=SERVICES)


@main_bp.route("/security-logs/stream")
@administrator_required
def security_logs_stream():
    response = Response(
        stream_with_context(stream_security_logs(security_log_paths())),
        mimetype="text/event-stream",
    )
    response.headers["Cache-Control"] = "no-cache, no-store"
    response.headers["X-Accel-Buffering"] = "no"
    return response


@main_bp.route("/activity-logs/stream")
@administrator_required
def activity_logs_stream():
    response = Response(
        stream_with_context(
            stream_security_logs(
                activity_log_paths(),
                sse_event="activity_log",
            )
        ),
        mimetype="text/event-stream",
    )
    response.headers["Cache-Control"] = "no-cache, no-store"
    response.headers["X-Accel-Buffering"] = "no"
    return response
