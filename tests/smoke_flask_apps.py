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


def fake_discussion_status(points_count=5, account_status="active"):
    return {"points_count": points_count, "account_status": account_status}


def fake_admin(admin_id=1):
    return SimpleNamespace(
        admin_id=admin_id,
        admin_email=f"admin{admin_id}@example.com",
        admin_name=f"Admin {admin_id}",
    )


def login_discussion_client(client, user=None):
    login_page = client.get("/login", base_url=HTTPS_BASE)
    token = extract_csrf_token(login_page)
    auth_service = sys.modules["app.auth.routes"].auth_service
    user = user or fake_discussion_user()
    with patch.object(auth_service, "authenticate_user", return_value=user):
        return client.post(
            "/login",
            data={"email": user["user_email"], "password": "password123", "csrf_token": token},
            base_url=HTTPS_BASE,
        )


def login_admin_client(client, admin=None):
    login_page = client.get("/login", base_url=HTTPS_BASE)
    token = extract_csrf_token(login_page)
    auth_service = sys.modules["app.auth.routes"].auth_service
    admin = admin or fake_admin()
    with patch.object(auth_service, "authenticate_admin", return_value=admin):
        return client.post(
            "/login",
            data={"email": admin.admin_email, "password": "password123", "csrf_token": token},
            base_url=HTTPS_BASE,
        )


def set_csrf_token(client, token="test-csrf-token"):
    with client.session_transaction(base_url=HTTPS_BASE) as session:
        session["csrf_token"] = token
    return token


class FlaskAppSmokeTests(unittest.TestCase):
    def test_discussion_website_registers_expected_routes(self) -> None:
        flask_app = load_flask_app("flask_discussion_website")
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
        flask_app = load_flask_app("flask_discussion_website")
        client = flask_app.test_client()

        login_page = client.get("/login", base_url=HTTPS_BASE)
        token = extract_csrf_token(login_page)
        self.assertEqual(login_page.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(login_page.headers["X-Frame-Options"], "DENY")

        missing_csrf = client.post(
            "/login",
            data={"email": "user", "password": "wrong"},
            base_url=HTTPS_BASE,
        )
        self.assertEqual(missing_csrf.status_code, 400)
        self.assertIn("Bad request", missing_csrf.get_data(as_text=True))

        not_found = client.get("/missing-page", base_url=HTTPS_BASE)
        self.assertEqual(not_found.status_code, 404)
        self.assertIn("Page not found", not_found.get_data(as_text=True))

        auth_service = sys.modules["app.auth.routes"].auth_service
        with patch.object(auth_service, "authenticate_user", side_effect=ValueError("Invalid email or password.")):
            for _ in range(5):
                response = client.post(
                    "/login",
                    data={"email": "rate-limit@example.com", "password": "wrong", "csrf_token": token},
                    base_url=HTTPS_BASE,
                )
                self.assertEqual(response.status_code, 200)
            limited = client.post(
                "/login",
                data={"email": "rate-limit@example.com", "password": "wrong", "csrf_token": token},
                base_url=HTTPS_BASE,
            )
            self.assertEqual(limited.status_code, 429)

        with client.session_transaction(base_url=HTTPS_BASE) as session:
            session["user_id"] = 1
            session["_last_activity"] = int(time.time()) - (31 * 60)
        expired = client.get("/modules", base_url=HTTPS_BASE)
        self.assertEqual(expired.status_code, 302)
        self.assertIn("/login", expired.headers["Location"])

    def test_discussion_reset_links_and_tampered_ids_are_hardened(self) -> None:
        flask_app = load_flask_app("flask_discussion_website")
        client = flask_app.test_client()

        forgot_page = client.get("/forgot-password", base_url=HTTPS_BASE)
        token = extract_csrf_token(forgot_page)
        auth_service = sys.modules["app.auth.routes"].auth_service
        with patch.object(auth_service, "create_password_reset", return_value="https://localhost/reset-password/secret-token"):
            response = client.post(
                "/forgot-password",
                data={"email": "user@example.com", "csrf_token": token},
                base_url=HTTPS_BASE,
            )
        body = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("If that email is registered", body)
        self.assertNotIn("secret-token", body)

        login_discussion_client(client, fake_discussion_user(user_id=41))
        token = set_csrf_token(client)
        session_module = sys.modules["app.auth.session"]
        modules_service = sys.modules["app.services.modules"].module_service
        with (
            patch.object(session_module.user_repository, "find_session_status_by_id", return_value=fake_discussion_status()),
            patch.object(modules_service, "get_modules", return_value=[]),
        ):
            bad_vote = client.post(
                "/thread/1/like",
                data={"target_type": "thread", "target_id": "not-an-int", "csrf_token": token},
                base_url=HTTPS_BASE,
            )
        self.assertEqual(bad_vote.status_code, 400)

    def test_discussion_session_cookie_and_login_state(self) -> None:
        flask_app = load_flask_app("flask_discussion_website")
        client = flask_app.test_client()

        login_page = client.get("/login", base_url=HTTPS_BASE)
        cookie = find_cookie_header(login_page, "DISCUSSION_SESSID")
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertIn("Secure", cookie)

        token = extract_csrf_token(login_page)
        auth_service = sys.modules["app.auth.routes"].auth_service
        user = fake_discussion_user(user_id=11, is_moderator=1)
        with client.session_transaction(base_url=HTTPS_BASE) as session:
            session["attacker_controlled"] = "preserve-me"
        with patch.object(auth_service, "authenticate_user", return_value=user):
            response = client.post(
                "/login",
                data={"email": user["user_email"], "password": "password123", "csrf_token": token},
                base_url=HTTPS_BASE,
            )

        self.assertEqual(response.status_code, 302)
        with client.session_transaction(base_url=HTTPS_BASE) as session:
            self.assertNotIn("attacker_controlled", session)
            self.assertEqual(session["user_id"], 11)
            self.assertEqual(session["role"], "moderator")
            self.assertIn("_session_nonce", session)
            self.assertIn("_session_fingerprint", session)
            self.assertIn("_session_issued_at", session)
            self.assertIn("_last_activity", session)

    def test_discussion_logout_replay_fingerprint_and_sliding_timeout(self) -> None:
        flask_app = load_flask_app("flask_discussion_website")
        session_module = sys.modules["app.auth.session"]

        client = flask_app.test_client()
        login_discussion_client(client, fake_discussion_user(user_id=21))
        with client.session_transaction(base_url=HTTPS_BASE) as session:
            user_id = session["user_id"]
            nonce = session["_session_nonce"]
        self.assertTrue(session_module.active_session_registry.is_current(user_id, nonce))

        with patch.object(
            session_module.user_repository,
            "find_session_status_by_id",
            return_value=fake_discussion_status(),
        ):
            get_logout = client.get("/logout", base_url=HTTPS_BASE)
            self.assertEqual(get_logout.status_code, 405)
            token = set_csrf_token(client)
            logout = client.post("/logout", data={"csrf_token": token}, base_url=HTTPS_BASE)
        self.assertEqual(logout.status_code, 302)
        self.assertFalse(session_module.active_session_registry.is_current(user_id, nonce))
        with client.session_transaction(base_url=HTTPS_BASE) as session:
            self.assertNotIn("user_id", session)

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

        sliding_client = flask_app.test_client()
        login_discussion_client(sliding_client, fake_discussion_user(user_id=24))
        with sliding_client.session_transaction(base_url=HTTPS_BASE) as session:
            session["_last_activity"] = int(time.time()) - 60
            old_last_activity = session["_last_activity"]
        with patch.object(
            session_module.user_repository,
            "find_session_status_by_id",
            return_value=fake_discussion_status(),
        ):
            refreshed = sliding_client.get("/login", base_url=HTTPS_BASE)
        self.assertEqual(refreshed.status_code, 302)
        with sliding_client.session_transaction(base_url=HTTPS_BASE) as session:
            self.assertGreater(session["_last_activity"], old_last_activity)

        timeout_client = flask_app.test_client()
        login_discussion_client(timeout_client, fake_discussion_user(user_id=25))
        with timeout_client.session_transaction(base_url=HTTPS_BASE) as session:
            timed_out_nonce = session["_session_nonce"]
            session["_last_activity"] = int(time.time()) - (31 * 60)
        timed_out = timeout_client.get("/modules", base_url=HTTPS_BASE)
        self.assertEqual(timed_out.status_code, 302)
        self.assertIn("/login", timed_out.headers["Location"])
        self.assertFalse(session_module.active_session_registry.is_current(25, timed_out_nonce))

    def test_admin_website_registers_expected_routes(self) -> None:
        flask_app = load_flask_app("flask_admin_website")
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
            },
        )
        assert_login_page_renders(flask_app)

    def test_admin_security_controls(self) -> None:
        flask_app = load_flask_app("flask_admin_website")
        client = flask_app.test_client()

        login_page = client.get("/login", base_url=HTTPS_BASE)
        token = extract_csrf_token(login_page)
        self.assertEqual(login_page.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(login_page.headers["X-Frame-Options"], "DENY")

        missing_csrf = client.post(
            "/login",
            data={"email": "admin", "password": "wrong"},
            base_url=HTTPS_BASE,
        )
        self.assertEqual(missing_csrf.status_code, 400)
        self.assertIn("Bad request", missing_csrf.get_data(as_text=True))

        not_found = client.get("/missing-page", base_url=HTTPS_BASE)
        self.assertEqual(not_found.status_code, 404)
        self.assertIn("Page not found", not_found.get_data(as_text=True))

        auth_service = sys.modules["app.auth.routes"].auth_service
        with patch.object(auth_service, "authenticate_admin", side_effect=ValueError("Invalid email or password.")):
            for _ in range(5):
                response = client.post(
                    "/login",
                    data={"email": "rate-limit-admin@example.com", "password": "wrong", "csrf_token": token},
                    base_url=HTTPS_BASE,
                )
                self.assertEqual(response.status_code, 200)
            limited = client.post(
                "/login",
                data={"email": "rate-limit-admin@example.com", "password": "wrong", "csrf_token": token},
                base_url=HTTPS_BASE,
            )
            self.assertEqual(limited.status_code, 429)

        with client.session_transaction(base_url=HTTPS_BASE) as session:
            session["admin_id"] = 1
            session["_last_activity"] = int(time.time()) - (31 * 60)
        expired = client.get("/dashboard", base_url=HTTPS_BASE)
        self.assertEqual(expired.status_code, 302)
        self.assertIn("/login", expired.headers["Location"])

    def test_admin_mutation_errors_do_not_disclose_exception_details(self) -> None:
        flask_app = load_flask_app("flask_admin_website")
        client = flask_app.test_client()
        admin = fake_admin(admin_id=51)
        login_admin_client(client, admin)
        token = set_csrf_token(client)

        session_module = sys.modules["app.auth.session"]
        users_module = sys.modules["app.routes.users"]
        with (
            patch.object(session_module.admin_repository, "find_by_id", return_value=admin),
            patch.object(users_module.user_service, "create_user", side_effect=RuntimeError("internal connection string")),
            patch.object(users_module.user_service, "get_users", return_value=[]),
            patch.object(flask_app.logger, "exception") as log_exception,
        ):
            response = client.post(
                "/users",
                data={
                    "action": "create",
                    "user_name": "User",
                    "user_email": "user@example.com",
                    "password": "password123",
                    "enrolled_program": "Cyber Security",
                    "cohort": "2026",
                    "csrf_token": token,
                },
                base_url=HTTPS_BASE,
            )

        body = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Could not create user. Please try again.", body)
        self.assertNotIn("internal connection string", body)
        log_exception.assert_called_once()

    def test_admin_session_cookie_login_logout_and_revalidation(self) -> None:
        flask_app = load_flask_app("flask_admin_website")
        client = flask_app.test_client()

        login_page = client.get("/login", base_url=HTTPS_BASE)
        cookie = find_cookie_header(login_page, "ADMIN_SESSID")
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertIn("Secure", cookie)

        login_admin_client(client, fake_admin(admin_id=31))
        session_module = sys.modules["app.auth.session"]
        with client.session_transaction(base_url=HTTPS_BASE) as session:
            self.assertEqual(session["admin_id"], 31)
            self.assertEqual(session["role"], "administrator")
            admin_nonce = session["_session_nonce"]
            self.assertIn("_session_fingerprint", session)
            self.assertIn("_session_issued_at", session)
            self.assertIn("_last_activity", session)
        self.assertTrue(session_module.active_session_registry.is_current(31, admin_nonce))

        with patch.object(session_module.admin_repository, "find_by_id", return_value=fake_admin(admin_id=31)):
            get_logout = client.get("/logout", base_url=HTTPS_BASE)
            self.assertEqual(get_logout.status_code, 405)
            token = set_csrf_token(client)
            logout = client.post("/logout", data={"csrf_token": token}, base_url=HTTPS_BASE)
        self.assertEqual(logout.status_code, 302)
        self.assertFalse(session_module.active_session_registry.is_current(31, admin_nonce))

        stale_admin_client = flask_app.test_client()
        login_admin_client(stale_admin_client, fake_admin(admin_id=32))
        with patch.object(session_module.admin_repository, "find_by_id", return_value=None):
            stale = stale_admin_client.get("/dashboard", base_url=HTTPS_BASE)
        self.assertEqual(stale.status_code, 302)
        self.assertIn("/login", stale.headers["Location"])


if __name__ == "__main__":
    unittest.main()
