import requests
from flask import current_app


class BackendError(Exception):
    """Raised when the backend returns a non-domain error."""

    def __init__(self, message, status_code=503):
        super().__init__(message)
        self.status_code = status_code


class AttrDict(dict):
    """Dict that also supports attribute access, so templates and route code
    can use both ``row["key"]`` and ``row.key`` on RPC results."""

    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc

    def __setattr__(self, key, value):
        self[key] = value


def _wrap(value):
    if isinstance(value, dict):
        return AttrDict({key: _wrap(item) for key, item in value.items()})
    if isinstance(value, list):
        return [_wrap(item) for item in value]
    return value


def rpc_call(target, method, args, kwargs):
    base_url = current_app.config["BACKEND_URL"].rstrip("/")
    token = current_app.config["INTERNAL_TOKEN"]
    try:
        response = requests.post(
            f"{base_url}/rpc",
            json={"target": target, "method": method, "args": list(args), "kwargs": kwargs},
            headers={"X-Internal-Token": token},
            timeout=30,
        )
    except requests.RequestException as exc:
        current_app.logger.exception("Discussion backend RPC request failed")
        raise BackendError("Backend service unavailable.", 503) from exc

    try:
        payload = response.json()
    except ValueError as exc:
        current_app.logger.warning("Discussion backend returned a non-JSON response")
        try:
            response.raise_for_status()
        except requests.RequestException as status_exc:
            raise BackendError("Backend request failed.", 502) from status_exc
        raise BackendError("Backend returned an invalid response.", 502) from exc

    if not response.ok:
        error = payload.get("error", {}) if isinstance(payload, dict) else {}
        status_code = 503 if response.status_code == 503 else 502
        raise BackendError(error.get("message", "Backend request failed."), status_code)
    if not payload.get("ok"):
        error = payload.get("error", {})
        if error.get("type") == "ValueError":
            raise ValueError(error.get("message", ""))
        raise BackendError(error.get("message", "Backend request failed."), 502)
    return _wrap(payload.get("result"))


class RemoteService:
    """Proxy that forwards method calls to a named target on the backend."""

    def __init__(self, target):
        object.__setattr__(self, "_target", target)

    def __getattr__(self, method):
        if method.startswith("_"):
            raise AttributeError(method)
        target = object.__getattribute__(self, "_target")

        def call(*args, **kwargs):
            return rpc_call(target, method, args, kwargs)

        return call
