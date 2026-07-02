import hashlib
import json
import logging
import os
import re
import threading
import fcntl
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import current_app, has_app_context, has_request_context, request, session

from .security_correlation import SecurityEventCorrelator
from .security_seed import seed_security_alerts


_CONTROL_CHARACTER_PATTERN = re.compile(r"[\x00-\x1f\x7f]")
_SENSITIVE_FIELDS = ("authorization", "cookie", "csrf", "password", "secret", "session", "token")


class NumericLogIdSequence:
    """Generate persistent, per-service integer log IDs."""

    def __init__(self, counter_path=None):
        self.counter_path = Path(counter_path) if counter_path else None
        self._value = 0
        self._lock = threading.Lock()

    def next(self):
        with self._lock:
            if self.counter_path is None:
                self._value += 1
                return self._value

            try:
                self.counter_path.parent.mkdir(parents=True, exist_ok=True)
                with self.counter_path.open("a+", encoding="utf-8") as counter:
                    fcntl.flock(counter.fileno(), fcntl.LOCK_EX)
                    counter.seek(0)
                    raw_value = counter.read().strip()
                    stored_value = int(raw_value) if raw_value.isdigit() else 0
                    value = max(stored_value, self._value) + 1
                    counter.seek(0)
                    counter.truncate()
                    counter.write(str(value))
                    counter.flush()
                    os.fsync(counter.fileno())
                    os.chmod(self.counter_path, 0o600)
                    fcntl.flock(counter.fileno(), fcntl.LOCK_UN)
                    self._value = value
                    return value
            except (OSError, ValueError):
                self._value += 1
                return self._value


_fallback_log_ids = NumericLogIdSequence()


class SecurityJsonFormatter(logging.Formatter):
    def __init__(self, log_id_factory=None):
        super().__init__()
        self.log_id_factory = log_id_factory or _fallback_log_ids.next

    def format(self, record):
        event = getattr(record, "security_event", None)
        if not isinstance(event, dict):
            event = {
                "log_id": self.log_id_factory(),
                "event_name": "security_log",
                "message": sanitize_log_value(record.getMessage()),
            }
            record.security_event = event
        return json.dumps(event, ensure_ascii=True, separators=(",", ":"), sort_keys=True)


def configure_security_logging(
    app,
    service_name,
    *,
    actor_session_key=None,
    role_session_key="role",
):
    logger = logging.getLogger(f"security.{service_name}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for existing_handler in logger.handlers:
        existing_handler.close()
    logger.handlers.clear()

    log_path = os.environ.get("SECURITY_LOG_PATH")
    counter_path = os.environ.get("LOG_ID_COUNTER_PATH")
    if not counter_path and log_path:
        counter_path = str(Path(log_path).parent / ".log_id_counter")
    log_ids = NumericLogIdSequence(counter_path)
    formatter = SecurityJsonFormatter(log_ids.next)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    if log_path:
        try:
            Path(log_path).parent.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                log_path,
                maxBytes=int(os.environ.get("SECURITY_LOG_MAX_BYTES", str(10 * 1024 * 1024))),
                backupCount=int(os.environ.get("SECURITY_LOG_BACKUP_COUNT", "5")),
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
            os.chmod(log_path, 0o600)
        except (OSError, ValueError):
            # Keep stderr logging available if the persistent volume is unavailable.
            pass

    app.extensions["security_logging"] = {
        "logger": logger,
        "service_name": service_name,
        "actor_session_key": actor_session_key,
        "role_session_key": role_session_key,
        "log_ids": log_ids,
        "correlator": SecurityEventCorrelator(),
    }

    @app.after_request
    def log_denied_request(response):
        if response.status_code == 403:
            log_security_event(
                "authorization_failure",
                outcome="failure",
                level=logging.WARNING,
            )
        return response

    seed_security_alerts(
        app,
        log_path,
        os.environ.get("SEED_SECURITY_ALERT_RULES"),
        log_security_event,
    )


def log_security_event(
    event,
    *,
    outcome,
    level=logging.INFO,
    actor_type=None,
    actor_id=None,
    reason=None,
    **details,
):
    if not has_app_context():
        return

    config = current_app.extensions.get("security_logging")
    if not config:
        return

    payload = {
        "log_id": next_log_id(),
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "service": config["service_name"],
        "event_name": normalize_log_name(event),
        "outcome": sanitize_log_value(outcome, max_length=32),
    }

    if has_request_context():
        payload["source_ip"] = sanitize_log_value(request.remote_addr or "unknown", max_length=64)
        payload["http_method"] = request.method
        payload["endpoint"] = sanitize_log_value(request.endpoint or "unknown", max_length=128)
        if actor_id is None and config["actor_session_key"]:
            actor_id = session.get(config["actor_session_key"])
        role = session.get(config["role_session_key"])
        if role:
            payload["actor_role"] = sanitize_log_value(role, max_length=64)

    if actor_type is not None:
        payload["actor_type"] = sanitize_log_value(actor_type, max_length=64)
    if actor_id is not None:
        payload["actor_id"] = sanitize_log_value(actor_id, max_length=64)
    if reason is not None:
        payload["reason"] = sanitize_log_value(reason, max_length=128)

    for key, value in details.items():
        payload[str(key)[:64]] = _sanitize_field(key, value)

    try:
        config["logger"].log(level, "", extra={"security_event": payload})
        for alert in config["correlator"].evaluate(payload):
            alert_payload = {
                "log_id": next_log_id(),
                "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                "service": config["service_name"],
                "event_name": "security_alert_triggered",
                "outcome": "alert",
                **alert,
            }
            config["logger"].log(
                logging.WARNING,
                "",
                extra={"security_event": alert_payload},
            )
    except Exception:
        # Logging failures must not interrupt application requests.
        return


def pseudonymize_identifier(value):
    normalized = str(value or "").strip().lower()
    if not normalized:
        return "anonymous"
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return f"sha256:{digest[:16]}"


def sanitize_log_value(value, *, max_length=256):
    if isinstance(value, (bool, int, float)):
        return value
    text = _CONTROL_CHARACTER_PATTERN.sub("?", str(value or ""))
    return text[:max_length]


def normalize_log_name(value):
    """Return the canonical lowercase snake_case name used by all logs."""
    text = sanitize_log_value(value, max_length=96).strip().lower()
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_") or "unknown"


def next_log_id():
    if has_app_context():
        config = current_app.extensions.get("security_logging", {})
        sequence = config.get("log_ids")
        if sequence is not None:
            return sequence.next()
    return _fallback_log_ids.next()


def _sanitize_field(key, value):
    if any(fragment in str(key).lower() for fragment in _SENSITIVE_FIELDS):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {str(child_key)[:64]: _sanitize_field(child_key, child_value) for child_key, child_value in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_sanitize_field(key, item) for item in value]
    return sanitize_log_value(value)
