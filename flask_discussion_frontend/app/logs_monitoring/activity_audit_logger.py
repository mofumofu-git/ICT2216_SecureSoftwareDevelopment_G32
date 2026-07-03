import json
import logging
import os
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import g, request, session

from .security_event_logger import (
    SecurityJsonFormatter,
    next_log_id,
    normalize_log_name,
    sanitize_log_value,
)


_ACTIONS = {
    "main.thread": "create_comment",
    "main.delete_thread_route": "delete_thread",
    "main.edit_thread_route": "update_thread",
    "main.hide_comment_route": "hide_comment",
    "main.delete_comment_route": "delete_comment",
    "main.edit_comment_route": "update_comment",
    "main.like": "cast_like",
    "main.report": "submit_report",
    "main.select_best_answer": "select_best_answer",
    "main.create_topic_route": "create_topic",
    "main.delete_topic_route": "delete_topic",
    "main.edit_topic_route": "update_topic",
    "main.create_thread_route": "create_thread",
    "main.moderator_hide_comment": "hide_comment",
    "main.moderator_delete_comment": "delete_comment",
    "main.moderator_delete_thread": "delete_thread",
    "main.moderator_dismiss_report": "dismiss_report",
}
_MODERATION_ENDPOINTS = {
    "main.moderator_hide_comment",
    "main.moderator_delete_comment",
    "main.moderator_delete_thread",
    "main.moderator_dismiss_report",
}


def _resolve_action(endpoint):
    if endpoint == "main.account":
        return {
            "profile": "update_profile",
            "password": "change_password",
        }.get(request.form.get("action", ""))
    return _ACTIONS.get(endpoint)


def _resolve_event_name(endpoint):
    return "moderator_action" if endpoint in _MODERATION_ENDPOINTS else "user_action"


def set_activity_identifiers(**identifiers):
    g.activity_identifiers = identifiers


def configure_activity_logging(app, service_name, *, actor_session_key):
    logger = logging.getLogger(f"activity.{service_name}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for existing_handler in logger.handlers:
        existing_handler.close()
    logger.handlers.clear()

    formatter = SecurityJsonFormatter()
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    log_path = os.environ.get("ACTIVITY_LOG_PATH")
    if log_path:
        try:
            Path(log_path).parent.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                log_path,
                maxBytes=int(os.environ.get("ACTIVITY_LOG_MAX_BYTES", str(10 * 1024 * 1024))),
                backupCount=int(os.environ.get("ACTIVITY_LOG_BACKUP_COUNT", "5")),
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
            os.chmod(log_path, 0o600)
        except (OSError, ValueError):
            pass

    @app.after_request
    def record_user_activity(response):
        if request.method != "POST":
            return response

        actor_id = session.get(actor_session_key)
        action = _resolve_action(request.endpoint)
        if actor_id is None or not action:
            return response

        payload = {
            "log_id": next_log_id(),
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "service": service_name,
            "event_name": _resolve_event_name(request.endpoint),
            "action": normalize_log_name(action),
            "outcome": "success" if 200 <= response.status_code < 400 else "failure",
            "actor_type": "user",
            "actor_id": sanitize_log_value(actor_id, max_length=64),
            "actor_role": sanitize_log_value(session.get("role", "student"), max_length=64),
            "source_ip": sanitize_log_value(request.remote_addr or "unknown", max_length=64),
            "endpoint": sanitize_log_value(request.endpoint or "unknown", max_length=128),
            "http_status": response.status_code,
            "http_method": request.method,
        }
        _add_safe_identifiers(payload)
        try:
            logger.info("", extra={"security_event": payload})
        except Exception:
            pass
        return response

    app.extensions["activity_logging"] = {"logger": logger, "service_name": service_name}
    _seed_moderation_logs(app, logger, log_path, service_name)


def _add_safe_identifiers(payload):
    for key, value in (request.view_args or {}).items():
        payload[str(key)[:64]] = sanitize_log_value(value, max_length=64)

    target_type = request.form.get("target_type")
    target_id = request.form.get("target_id")
    if target_type in {"thread", "comment"} and target_id:
        payload[f"{target_type}_id"] = sanitize_log_value(target_id, max_length=64)

    reply_to_id = request.form.get("reply_to_id")
    if reply_to_id and reply_to_id != "0":
        payload["reply_to_id"] = sanitize_log_value(reply_to_id, max_length=64)

    for key, value in getattr(g, "activity_identifiers", {}).items():
        if value is not None:
            payload[str(key)[:64]] = sanitize_log_value(value, max_length=64)


def _seed_moderation_logs(app, logger, log_path, service_name):
    if os.environ.get("SEED_MODERATION_LOGS", "").lower() not in {"1", "true", "yes"}:
        return
    if not log_path:
        return

    seed_events = (
        {
            "timestamp": "2026-05-24T09:30:00.000Z",
            "action": "dismiss_report",
            "actor_id": 2,
            "report_id": 2,
            "thread_id": 1,
            "module_id": 1,
            "endpoint": "main.moderator_dismiss_report",
        },
        {
            "timestamp": "2026-05-24T10:30:00.000Z",
            "action": "delete_comment",
            "actor_id": 2,
            "report_id": 2,
            "comment_id": 2,
            "thread_id": 2,
            "module_id": 1,
            "endpoint": "main.moderator_delete_comment",
        },
    )
    existing_signatures = set()
    active_path = Path(log_path)
    for candidate in active_path.parent.glob(f"{active_path.name}*"):
        try:
            with candidate.open("r", encoding="utf-8") as activity_log:
                for line in activity_log:
                    try:
                        event = json.loads(line)
                    except (TypeError, ValueError):
                        continue
                    if isinstance(event, dict):
                        existing_signatures.add(
                            (event.get("timestamp"), event.get("action"), event.get("report_id"))
                        )
        except OSError:
            continue

    log_ids = app.extensions["security_logging"]["log_ids"]
    for seed in seed_events:
        signature = (seed["timestamp"], seed["action"], seed["report_id"])
        if signature in existing_signatures:
            continue
        payload = {
            "log_id": log_ids.next(),
            "timestamp": seed["timestamp"],
            "service": service_name,
            "event_name": "moderator_action",
            "action": seed["action"],
            "outcome": "success",
            "actor_type": "user",
            "actor_id": seed["actor_id"],
            "actor_role": "moderator",
            "source_ip": "127.0.0.1",
            "endpoint": seed["endpoint"],
            "http_status": 302,
            "http_method": "POST",
        }
        for key in ("report_id", "module_id", "thread_id", "comment_id"):
            if key in seed:
                payload[key] = seed[key]
        logger.info("", extra={"security_event": payload})
