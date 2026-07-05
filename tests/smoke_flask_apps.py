from __future__ import annotations

import importlib
import re
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
HTTPS_BASE = "https://localhost"


def clear_app_package() -> None:
    for module_name in list(sys.modules):
        if module_name == "app" or module_name.startswith("app."):
            del sys.modules[module_name]


def load_flask_app(project_dir: str):
    project_path = ROOT / project_dir
    sys.path.insert(0, str(project_path))
    try:
        clear_app_package()
        app_module = importlib.import_module("app")
        flask_app = app_module.create_app()
        flask_app.config.update(TESTING=True)
        return flask_app
    finally:
        sys.path.remove(str(project_path))


def assert_routes(flask_app, required_routes: set[str]) -> None:
    registered_routes = {rule.rule for rule in flask_app.url_map.iter_rules()}
    missing_routes = sorted(required_routes - registered_routes)
    if missing_routes:
        raise AssertionError(f"Missing routes: {', '.join(missing_routes)}")


def assert_login_page_renders(flask_app) -> None:
    response = flask_app.test_client().get("/login", base_url=HTTPS_BASE)
    if response.status_code != 200:
        raise AssertionError(f"/login returned HTTP {response.status_code}")


def assert_strict_script_csp(response) -> None:
    policy = response.headers.get("Content-Security-Policy", "")
    directives = {}
    for directive in policy.split(";"):
        parts = directive.strip().split()
        if parts:
            directives[parts[0]] = parts[1:]

    if directives.get("script-src") != ["'self'"]:
        raise AssertionError("CSP must allow scripts only from the same origin")
    if directives.get("script-src-attr") != ["'none'"]:
        raise AssertionError("CSP must block inline event handlers")
    if directives.get("object-src") != ["'none'"]:
        raise AssertionError("CSP must block plugin content")
    if directives.get("frame-ancestors") != ["'none'"]:
        raise AssertionError("CSP must prevent framing")


def assert_no_inline_script_templates(project_dir: str) -> None:
    templates = ROOT / project_dir / "app" / "templates"
    inline_script = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>", re.IGNORECASE)
    event_handler = re.compile(r"\son[a-z]+\s*=", re.IGNORECASE)

    for template in templates.rglob("*.html"):
        source = template.read_text(encoding="utf-8")
        if inline_script.search(source) or event_handler.search(source):
            raise AssertionError(f"Inline JavaScript found in {template.relative_to(ROOT)}")


def extract_csrf_token(response) -> str:
    body = response.get_data(as_text=True)
    match = re.search(r'name="csrf_token" value="([^"]+)"', body)
    if match is None:
        raise AssertionError("CSRF token field was not rendered")
    return match.group(1)


def find_cookie_header(response, cookie_name: str) -> str:
    for header in response.headers.getlist("Set-Cookie"):
        if header.startswith(f"{cookie_name}="):
            return header
    raise AssertionError(f"{cookie_name} cookie was not set")


def fake_discussion_user(user_id=1, is_moderator=0):
    return {
        "user_id": user_id,
        "user_email": f"user{user_id}@example.com",
        "user_name": f"User {user_id}",
        "is_moderator": is_moderator,
        "points_count": 5,
        "account_status": "active",
    }


def fake_discussion_status(points_count=5, account_status="active", is_moderator=0):
    return {
        "points_count": points_count,
        "account_status": account_status,
        "is_moderator": is_moderator,
    }


def fake_admin(admin_id=1):
    return SimpleNamespace(
        admin_id=admin_id,
        admin_email=f"admin{admin_id}@example.com",
        admin_name=f"Admin {admin_id}",
    )


def login_discussion_client(client, user=None):
    user = user or fake_discussion_user()
    auth_service = sys.modules["app.auth.routes"].auth_service
    login_page = client.get("/login", base_url=HTTPS_BASE)
    token = extract_csrf_token(login_page)
    with patch.object(
        auth_service,
        "begin_login",
        return_value={"account_id": user["user_id"], "challenge_id": "test-challenge"},
        create=True,
    ):
        first_factor = client.post(
            "/login",
            data={"email": user["user_email"], "password": "password123", "csrf_token": token},
            base_url=HTTPS_BASE,
        )
    if first_factor.status_code != 302:
        return first_factor
    otp_page = client.get("/verify-otp", base_url=HTTPS_BASE)
    token = extract_csrf_token(otp_page)
    with patch.object(
        auth_service,
        "verify_login_otp",
        return_value={"status": "valid", "account": user},
        create=True,
    ):
        return client.post(
            "/verify-otp",
            data={"otp": "123456", "csrf_token": token},
            base_url=HTTPS_BASE,
        )


def login_admin_client(client, admin=None):
    admin = admin or fake_admin()
    auth_service = sys.modules["app.auth.routes"].auth_service
    login_page = client.get("/login", base_url=HTTPS_BASE)
    token = extract_csrf_token(login_page)
    with patch.object(
        auth_service,
        "begin_login",
        return_value={"account_id": admin.admin_id, "challenge_id": "test-challenge"},
        create=True,
    ):
        first_factor = client.post(
            "/login",
            data={"email": admin.admin_email, "password": "password123", "csrf_token": token},
            base_url=HTTPS_BASE,
        )
    if first_factor.status_code != 302:
        return first_factor
    otp_page = client.get("/verify-otp", base_url=HTTPS_BASE)
    token = extract_csrf_token(otp_page)
    with patch.object(
        auth_service,
        "verify_login_otp",
        return_value={"status": "valid", "account": admin},
        create=True,
    ):
        return client.post(
            "/verify-otp",
            data={"otp": "123456", "csrf_token": token},
            base_url=HTTPS_BASE,
        )


def set_csrf_token(client, token="test-csrf-token"):
    with client.session_transaction(base_url=HTTPS_BASE) as session:
        session["csrf_token"] = token
    return token


class FlaskAppSmokeTests(unittest.TestCase):
    def test_discussion_frontend_registers_expected_routes(self) -> None:
        flask_app = load_flask_app("flask_discussion_frontend")
        assert_routes(
            flask_app,
            {
                "/",
                "/login",
                "/logout",
                "/modules",
                "/history",
                "/account",
                "/contributions",
                "/moderator/reports",
            },
        )
        assert_login_page_renders(flask_app)

    def test_discussion_security_controls(self) -> None:
        flask_app = load_flask_app("flask_discussion_frontend")
        client = flask_app.test_client()

        login_page = client.get("/login")
        token = extract_csrf_token(login_page)
        self.assertEqual(login_page.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(login_page.headers["X-Frame-Options"], "DENY")
        assert_strict_script_csp(login_page)
        assert_no_inline_script_templates("flask_discussion_frontend")

        missing_csrf = client.post("/login", data={"email": "user", "password": "wrong"})
        self.assertEqual(missing_csrf.status_code, 400)
        self.assertIn("Bad request", missing_csrf.get_data(as_text=True))

        not_found = client.get("/missing-page")
        self.assertEqual(not_found.status_code, 404)
        self.assertIn("Page not found", not_found.get_data(as_text=True))

        auth_service = sys.modules["app.auth.routes"].auth_service
        with patch.object(auth_service, "begin_login", side_effect=ValueError("Invalid email or password.")):
            for _ in range(5):
                response = client.post(
                    "/login",
                    data={"email": "rate-limit@example.com", "password": "wrong", "csrf_token": token},
                )
                self.assertEqual(response.status_code, 200)
            limited = client.post(
                "/login",
                data={"email": "rate-limit@example.com", "password": "wrong", "csrf_token": token},
            )
            self.assertEqual(limited.status_code, 429)

        with client.session_transaction() as session:
            session["user_id"] = 1
            session["_last_activity"] = int(time.time()) - (31 * 60)
        expired = client.get("/modules")
        self.assertEqual(expired.status_code, 302)
        self.assertIn("/login", expired.headers["Location"])
            
    def test_discussion_forgot_password_does_not_render_reset_link(self) -> None:
        flask_app = load_flask_app("flask_discussion_frontend")
        client = flask_app.test_client()

        forgot_page = client.get("/forgot-password")
        token = extract_csrf_token(forgot_page)

        auth_service = sys.modules["app.auth.routes"].auth_service
        with patch.object(auth_service, "create_password_reset", return_value=True):
            response = client.post(
                "/forgot-password",
                data={"email": "student-reset@example.com", "csrf_token": token},
            )

        body = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("If that email is registered, a reset link has been sent.", body)
        self.assertNotIn("Local development reset link", body)
        self.assertNotIn("/reset-password/", body)

    def test_discussion_forgot_password_does_not_render_reset_link(self) -> None:
        flask_app = load_flask_app("flask_discussion_frontend")
        client = flask_app.test_client()

        forgot_page = client.get("/forgot-password")
        token = extract_csrf_token(forgot_page)

        auth_service = sys.modules["app.auth.routes"].auth_service
        with patch.object(auth_service, "create_password_reset", return_value=True):
            response = client.post(
                "/forgot-password",
                data={"email": "student-reset@example.com", "csrf_token": token},
            )

        body = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("If that email is registered, a reset link has been sent.", body)
        self.assertNotIn("Local development reset link", body)
        self.assertNotIn("/reset-password/", body)

    def test_discussion_session_cookie_login_logout_and_replay_controls(self) -> None:
        flask_app = load_flask_app("flask_discussion_frontend")
        session_module = sys.modules["app.auth.session"]
        client = flask_app.test_client()

        login_page = client.get("/login", base_url=HTTPS_BASE)
        cookie = find_cookie_header(login_page, "DISCUSSION_SESSID")
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertIn("Secure", cookie)

        user = fake_discussion_user(user_id=11, is_moderator=1)
        with client.session_transaction(base_url=HTTPS_BASE) as session:
            session["attacker_controlled"] = "preserve-me"
        response = login_discussion_client(client, user)

        self.assertEqual(response.status_code, 302)
        with client.session_transaction(base_url=HTTPS_BASE) as session:
            self.assertNotIn("attacker_controlled", session)
            self.assertEqual(session["user_id"], 11)
            self.assertEqual(session["role"], "moderator")
            nonce = session["_session_nonce"]
            self.assertIn("_session_fingerprint", session)
            self.assertIn("_session_issued_at", session)
            self.assertIn("_last_activity", session)
        self.assertTrue(session_module.active_session_registry.is_current(11, nonce))

        with patch.object(
            session_module.user_repository,
            "find_session_status_by_id",
            return_value=fake_discussion_status(is_moderator=1),
            create=True,
        ):
            self.assertEqual(client.get("/logout", base_url=HTTPS_BASE).status_code, 405)
            csrf = set_csrf_token(client)
            logout = client.post("/logout", data={"csrf_token": csrf}, base_url=HTTPS_BASE)
        self.assertEqual(logout.status_code, 302)
        self.assertFalse(session_module.active_session_registry.is_current(11, nonce))

        client_one = flask_app.test_client()
        client_two = flask_app.test_client()
        login_discussion_client(client_one, fake_discussion_user(user_id=22))
        with client_one.session_transaction(base_url=HTTPS_BASE) as session:
            old_nonce = session["_session_nonce"]
        login_discussion_client(client_two, fake_discussion_user(user_id=22))
        self.assertFalse(session_module.active_session_registry.is_current(22, old_nonce))
        stale = client_one.get("/modules", base_url=HTTPS_BASE)
        self.assertEqual(stale.status_code, 302)
        self.assertIn("/login", stale.headers["Location"])

        fingerprint_client = flask_app.test_client()
        login_discussion_client(fingerprint_client, fake_discussion_user(user_id=23))
        mismatch = fingerprint_client.get(
            "/modules",
            base_url=HTTPS_BASE,
            headers={"User-Agent": "different-agent"},
        )
        self.assertEqual(mismatch.status_code, 302)
        self.assertIn("/login", mismatch.headers["Location"])

    def test_admin_frontend_registers_expected_routes(self) -> None:
        flask_app = load_flask_app("flask_admin_frontend")
        assert_routes(
            flask_app,
            {
                "/",
                "/login",
                "/logout",
                "/dashboard",
                "/modules",
                "/users",
                "/account",
                "/security-logs",
                "/security-logs/stream",
                "/activity-logs/stream",
            },
        )
        assert_login_page_renders(flask_app)

    def test_admin_security_controls(self) -> None:
        flask_app = load_flask_app("flask_admin_frontend")
        client = flask_app.test_client()

        login_page = client.get("/login")
        token = extract_csrf_token(login_page)
        self.assertEqual(login_page.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(login_page.headers["X-Frame-Options"], "DENY")
        assert_strict_script_csp(login_page)
        assert_no_inline_script_templates("flask_admin_frontend")

        missing_csrf = client.post("/login", data={"email": "admin", "password": "wrong"})
        self.assertEqual(missing_csrf.status_code, 400)
        self.assertIn("Bad request", missing_csrf.get_data(as_text=True))

        not_found = client.get("/missing-page")
        self.assertEqual(not_found.status_code, 404)
        self.assertIn("Page not found", not_found.get_data(as_text=True))

        auth_service = sys.modules["app.auth.routes"].auth_service
        with patch.object(auth_service, "begin_login", side_effect=ValueError("Invalid email or password.")):
            for _ in range(5):
                response = client.post(
                    "/login",
                    data={"email": "rate-limit-admin@example.com", "password": "wrong", "csrf_token": token},
                )
                self.assertEqual(response.status_code, 200)
            limited = client.post(
                "/login",
                data={"email": "rate-limit-admin@example.com", "password": "wrong", "csrf_token": token},
            )
            self.assertEqual(limited.status_code, 429)

        with client.session_transaction() as session:
            session["admin_id"] = 1
            session["_last_activity"] = int(time.time()) - (31 * 60)
        expired = client.get("/dashboard")
        self.assertEqual(expired.status_code, 302)
        self.assertIn("/login", expired.headers["Location"])

    def test_admin_session_cookie_login_logout_and_revalidation(self) -> None:
        flask_app = load_flask_app("flask_admin_frontend")
        session_module = sys.modules["app.auth.session"]
        client = flask_app.test_client()

        login_page = client.get("/login", base_url=HTTPS_BASE)
        cookie = find_cookie_header(login_page, "ADMIN_SESSID")
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertIn("Secure", cookie)

        login_admin_client(client, fake_admin(admin_id=31))
        with client.session_transaction(base_url=HTTPS_BASE) as session:
            self.assertEqual(session["admin_id"], 31)
            self.assertEqual(session["role"], "administrator")
            admin_nonce = session["_session_nonce"]
            self.assertIn("_session_fingerprint", session)
            self.assertIn("_session_issued_at", session)
            self.assertIn("_last_activity", session)
        self.assertTrue(session_module.active_session_registry.is_current(31, admin_nonce))

        with patch.object(session_module.admin_repository, "find_by_id", return_value=fake_admin(admin_id=31), create=True):
            self.assertEqual(client.get("/logout", base_url=HTTPS_BASE).status_code, 405)
            token = set_csrf_token(client)
            logout = client.post("/logout", data={"csrf_token": token}, base_url=HTTPS_BASE)
        self.assertEqual(logout.status_code, 302)
        self.assertFalse(session_module.active_session_registry.is_current(31, admin_nonce))

        stale_admin_client = flask_app.test_client()
        login_admin_client(stale_admin_client, fake_admin(admin_id=32))
        with patch.object(session_module.admin_repository, "find_by_id", return_value=None, create=True):
            stale = stale_admin_client.get("/dashboard", base_url=HTTPS_BASE)
        self.assertEqual(stale.status_code, 302)
        self.assertIn("/login", stale.headers["Location"])


if __name__ == "__main__":
    unittest.main()
