from __future__ import annotations

import sys
import unittest
from unittest.mock import patch

from smoke_flask_apps import HTTPS_BASE, extract_csrf_token, fake_admin, fake_discussion_user, load_flask_app


class StaleLoginCsrfTests(unittest.TestCase):
    MFA_IN_PROGRESS_MESSAGE = "Please complete the verification already in progress."
    LOGIN_EXPIRED_MESSAGE = "Your sign-in page has expired. Please try again."

    def _frontend_case(self, project):
        app = load_flask_app(project)
        browser = app.test_client()
        routes = sys.modules["app.auth.routes"]
        if project == "flask_discussion_frontend":
            account = fake_discussion_user(user_id=81)
            return browser, routes, 81, account["user_email"], "user_id"
        account = fake_admin(admin_id=91)
        return browser, routes, 91, account.admin_email, "admin_id"

    def _start_mfa(self, browser, routes, account_id, email):
        stale_form_token = extract_csrf_token(browser.get("/login", base_url=HTTPS_BASE))
        with patch.object(
            routes.auth_service,
            "begin_login",
            return_value={"account_id": account_id, "challenge_id": "existing-challenge"},
        ) as begin_login:
            response = browser.post(
                "/login",
                data={"email": email, "password": "password", "csrf_token": stale_form_token},
                base_url=HTTPS_BASE,
            )
        self.assertEqual(response.status_code, 302)
        begin_login.assert_called_once()
        extract_csrf_token(browser.get("/verify-otp", base_url=HTTPS_BASE))
        return stale_form_token

    def test_stale_login_form_preserves_pending_mfa_for_both_portals(self):
        for project in ("flask_discussion_frontend", "flask_admin_frontend"):
            with self.subTest(project=project):
                browser, routes, account_id, email, auth_session_key = self._frontend_case(project)
                stale_form_token = self._start_mfa(browser, routes, account_id, email)

                with patch.object(routes.auth_service, "begin_login") as begin_login:
                    response = browser.post(
                        "/login",
                        data={"email": email, "password": "password", "csrf_token": stale_form_token},
                        base_url=HTTPS_BASE,
                        follow_redirects=True,
                    )

                begin_login.assert_not_called()
                self.assertEqual(response.request.path, "/verify-otp")
                self.assertIn(self.MFA_IN_PROGRESS_MESSAGE, response.get_data(as_text=True))
                with browser.session_transaction(base_url=HTTPS_BASE) as session:
                    self.assertEqual(session["_pending_mfa_account_id"], account_id)
                    self.assertEqual(session["_pending_mfa_challenge_id"], "existing-challenge")
                    self.assertNotIn(auth_session_key, session)

    def test_expired_login_form_redirects_to_fresh_login_for_both_portals(self):
        for project in ("flask_discussion_frontend", "flask_admin_frontend"):
            with self.subTest(project=project):
                browser, routes, _, email, auth_session_key = self._frontend_case(project)
                stale_form_token = extract_csrf_token(browser.get("/login", base_url=HTTPS_BASE))
                with browser.session_transaction(base_url=HTTPS_BASE) as session:
                    session.clear()

                with patch.object(routes.auth_service, "begin_login") as begin_login:
                    response = browser.post(
                        "/login",
                        data={"email": email, "password": "password", "csrf_token": stale_form_token},
                        base_url=HTTPS_BASE,
                        follow_redirects=True,
                    )

                begin_login.assert_not_called()
                self.assertEqual(response.request.path, "/login")
                self.assertIn(self.LOGIN_EXPIRED_MESSAGE, response.get_data(as_text=True))
                self.assertNotEqual(extract_csrf_token(response), stale_form_token)
                with browser.session_transaction(base_url=HTTPS_BASE) as session:
                    self.assertNotIn(auth_session_key, session)
                    self.assertNotIn("_pending_mfa_account_id", session)
                    self.assertNotIn("_pending_mfa_challenge_id", session)

    def test_unrelated_invalid_csrf_remains_bad_request_for_both_portals(self):
        for project in ("flask_discussion_frontend", "flask_admin_frontend"):
            with self.subTest(project=project):
                browser, _, _, _, _ = self._frontend_case(project)
                browser.get("/login", base_url=HTTPS_BASE)
                response = browser.post(
                    "/logout",
                    data={"csrf_token": "invalid"},
                    base_url=HTTPS_BASE,
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("Bad request", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
