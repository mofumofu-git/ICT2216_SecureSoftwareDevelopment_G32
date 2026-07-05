from __future__ import annotations

import secrets
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import requests


ROOT = Path(__file__).resolve().parents[1]


def clear_app_package() -> None:
    for module_name in list(sys.modules):
        if module_name == "app" or module_name.startswith("app."):
            del sys.modules[module_name]


@contextmanager
def project_imports(project_dir: str):
    project_path = ROOT / project_dir
    clear_app_package()
    sys.path.insert(0, str(project_path))
    try:
        yield
    finally:
        sys.path.remove(str(project_path))
        clear_app_package()


class ErrorHandlingTests(unittest.TestCase):
    def test_backend_rpc_sanitizes_unhandled_exceptions(self):
        for project_dir in ("flask_discussion_backend", "flask_admin_backend"):
            with self.subTest(project_dir=project_dir), project_imports(project_dir):
                import app
                from app import rpc as rpc_module

                flask_app = app.create_app()
                flask_app.config.update(TESTING=True)
                internal_token = secrets.token_urlsafe(32)
                flask_app.config["INTERNAL_TOKEN"] = internal_token

                def fail():
                    raise RuntimeError("internal implementation detail")

                rpc_module.REGISTRY["failing_service"] = SimpleNamespace(fail=fail)
                with patch.object(flask_app.logger, "exception") as log_exception:
                    response = flask_app.test_client().post(
                        "/rpc",
                        json={"target": "failing_service", "method": "fail", "args": [], "kwargs": {}},
                        headers={"X-Internal-Token": internal_token},
                    )

                log_exception.assert_called_once()
                self.assertEqual(response.status_code, 500)
                payload = response.get_json()
                self.assertFalse(payload["ok"])
                self.assertEqual(payload["error"]["type"], "BackendError")
                self.assertEqual(payload["error"]["message"], "Backend request failed.")
                self.assertNotIn("internal implementation detail", response.get_data(as_text=True))

    def test_backend_rpc_sanitizes_data_protection_failures(self):
        for project_dir in ("flask_discussion_backend", "flask_admin_backend"):
            with self.subTest(project_dir=project_dir), project_imports(project_dir):
                import app
                from app import rpc as rpc_module
                from app.security_utils.data_protection import DataProtectionError

                flask_app = app.create_app()
                flask_app.config.update(TESTING=True)
                internal_token = secrets.token_urlsafe(32)
                flask_app.config["INTERNAL_TOKEN"] = internal_token

                def fail_safely():
                    raise DataProtectionError("ciphertext details must remain private")

                rpc_module.REGISTRY["protected_service"] = SimpleNamespace(
                    fail_safely=fail_safely
                )
                response = flask_app.test_client().post(
                    "/rpc",
                    json={
                        "target": "protected_service",
                        "method": "fail_safely",
                        "args": [],
                        "kwargs": {},
                    },
                    headers={"X-Internal-Token": internal_token},
                )

                self.assertEqual(response.status_code, 503)
                payload = response.get_json()
                self.assertEqual(payload["error"]["type"], "ServiceUnavailable")
                self.assertNotIn("ciphertext details", response.get_data(as_text=True))

    def test_frontend_rpc_network_errors_become_backend_error(self):
        for project_dir in ("flask_discussion_frontend", "flask_admin_frontend"):
            with self.subTest(project_dir=project_dir), project_imports(project_dir):
                import app
                from app.backend_client import BackendError, rpc_call

                flask_app = app.create_app()
                with flask_app.app_context():
                    with patch.object(flask_app.logger, "exception") as log_exception:
                        with patch("app.backend_client.requests.post", side_effect=requests.Timeout("timed out")):
                            with self.assertRaisesRegex(BackendError, "Backend service unavailable"):
                                rpc_call("service", "method", (), {})
                        log_exception.assert_called_once()

    def test_frontend_data_failure_renders_safe_service_unavailable_page(self):
        for project_dir in ("flask_discussion_frontend", "flask_admin_frontend"):
            with self.subTest(project_dir=project_dir), project_imports(project_dir):
                import app
                from app.backend_client import BackendError

                flask_app = app.create_app()
                flask_app.config.update(TESTING=False)

                def protected_data_failure():
                    raise BackendError("sensitive cryptographic detail", 503)

                flask_app.add_url_rule(
                    "/_test/protected-data-failure",
                    endpoint="protected_data_failure",
                    view_func=protected_data_failure,
                )
                response = flask_app.test_client().get(
                    "/_test/protected-data-failure"
                )

                self.assertEqual(response.status_code, 503)
                body = response.get_data(as_text=True)
                self.assertIn("Service temporarily unavailable", body)
                self.assertNotIn("sensitive cryptographic detail", body)


if __name__ == "__main__":
    unittest.main()
