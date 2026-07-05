import logging
import secrets
from dataclasses import is_dataclass
from datetime import date, datetime
from decimal import Decimal

from flask import Blueprint, abort, current_app, jsonify, request

from .security_utils.data_protection import DataProtectionError
from .auth.services import auth_service
from .dao.user_repository import UserRepository
from .services.account import account_service
from .services.comments import comment_service
from .services.engagement import engagement_service
from .services.history import history_service
from .services.modules import module_service
from .services.reports import report_service
from .services.threads import thread_service
from .services.topics import topic_service
from .logs_monitoring.security_event_logger import log_security_event

rpc_bp = Blueprint("rpc", __name__)

REGISTRY = {
    "account_service": account_service,
    "auth_service": auth_service,
    "comment_service": comment_service,
    "engagement_service": engagement_service,
    "history_service": history_service,
    "module_service": module_service,
    "report_service": report_service,
    "thread_service": thread_service,
    "topic_service": topic_service,
    "user_repository": UserRepository(),
}


def to_jsonable(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if is_dataclass(value) and not isinstance(value, type):
        return {key: to_jsonable(item) for key, item in vars(value).items()}
    if isinstance(value, dict):
        return {key: to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(item) for item in value]
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return str(value)


def _authorized():
    expected = current_app.config.get("INTERNAL_TOKEN", "")
    provided = request.headers.get("X-Internal-Token", "")
    return bool(expected) and secrets.compare_digest(provided, expected)


def _error_response(status_code, message):
    return jsonify({"ok": False, "error": {"type": "HTTPError", "message": message}}), status_code


@rpc_bp.errorhandler(400)
def bad_request(error):
    return _error_response(400, "Bad request.")


@rpc_bp.errorhandler(401)
def unauthorized(error):
    return _error_response(401, "Unauthorized.")


@rpc_bp.errorhandler(404)
def not_found(error):
    return _error_response(404, "Not found.")


@rpc_bp.route("/health")
def health():
    return jsonify({"ok": True})


@rpc_bp.route("/rpc", methods=("POST",))
def rpc():
    if not _authorized():
        log_security_event(
            "service_authentication_failure",
            outcome="failure",
            level=logging.WARNING,
            reason="invalid_internal_token",
        )
        abort(401)

    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        abort(400)
    target_name = payload.get("target")
    method_name = payload.get("method")
    args = payload.get("args", []) or []
    kwargs = payload.get("kwargs", {}) or {}
    if not isinstance(args, list) or not isinstance(kwargs, dict):
        abort(400)

    target = REGISTRY.get(target_name)
    if target is None:
        abort(404)
    if not isinstance(method_name, str) or method_name.startswith("_"):
        abort(404)
    method = getattr(target, method_name, None)
    if method is None or not callable(method):
        abort(404)

    try:
        result = method(*args, **kwargs)
    except ValueError as exc:
        return jsonify({"ok": False, "error": {"type": "ValueError", "message": str(exc)}})
    except DataProtectionError:
        current_app.logger.exception("Protected discussion data is unavailable")
        log_security_event(
            "data_protection_failure",
            outcome="error",
            level=logging.ERROR,
            target=target_name,
            method=method_name,
            reason="protected_data_unavailable",
        )
        return jsonify(
            {
                "ok": False,
                "error": {
                    "type": "ServiceUnavailable",
                    "message": "Protected data is temporarily unavailable.",
                },
            }
        ), 503
    except Exception:
        current_app.logger.exception("Unhandled discussion backend RPC error")
        log_security_event(
            "application_error",
            outcome="error",
            level=logging.ERROR,
            target=target_name,
            method=method_name,
            reason="unhandled_rpc_exception",
        )
        return jsonify(
            {
                "ok": False,
                "error": {
                    "type": "BackendError",
                    "message": "Backend request failed.",
                },
            }
        ), 500

    return jsonify({"ok": True, "result": to_jsonable(result)})
