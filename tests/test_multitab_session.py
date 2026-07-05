from __future__ import annotations

import sys
import unittest
from unittest.mock import patch

from smoke_flask_apps import (
    HTTPS_BASE,
    extract_csrf_token,
    fake_admin,
    fake_discussion_status,
    fake_discussion_user,
    load_flask_app,
    login_admin_client,
    login_discussion_client,
    set_csrf_token,
)


class MultiTabSessionRegressionTests(unittest.TestCase):
    def _portal_case(self, project):
        app = load_flask_app(project)
        routes = sys.modules["app.auth.routes"]
        session_module = sys.modules["app.auth.session"]
        if project == "flask_discussion_frontend":
            account = fake_discussion_user(user_id=101)
            return {
                "app": app,
                "routes": routes,
                "session_module": session_module,
                "account": account,
                "account_id": 101,
                "email": account["user_email"],
                "auth_key": "user_id",
                "cookie_name": "DISCUSSION_SESSID",
                "landing": "/modules",
                "repository": session_module.user_repository,
                "repository_method": "find_session_status_by_id",
                "repository_value": fake_discussion_status(),
            }

        account = fake_admin(admin_id=111)
        return {
            "app": app,
            "routes": routes,
            "session_module": session_module,
            "account": account,
            "account_id": 111,
            "email": account.admin_email,
            "auth_key": "admin_id",
            "cookie_name": "ADMIN_SESSID",
            "landing": "/dashboard",
            "repository": session_module.admin_repository,
            "repository_method": "find_by_id",
            "repository_value": account,
        }

    def _login_fully(self, project, client, account):
        if project == "flask_discussion_frontend":
            return login_discussion_client(client, account)
        return login_admin_client(client, account)

    def _valid_repository(self, case):
        return patch.object(
            case["repository"],
            case["repository_method"],
            return_value=case["repository_value"],
            create=True,
        )

    def _start_pending_mfa(self, client, case, challenge_id="fresh-challenge"):
        token = extract_csrf_token(client.get("/login", base_url=HTTPS_BASE))
        with patch.object(
            case["routes"].auth_service,
            "begin_login",
            return_value={"account_id": case["account_id"], "challenge_id": challenge_id},
        ):
            response = client.post(
                "/login",
                data={"email": case["email"], "password": "password", "csrf_token": token},
                base_url=HTTPS_BASE,
            )
        self.assertEqual(response.status_code, 302)
        return extract_csrf_token(client.get("/verify-otp", base_url=HTTPS_BASE))

    def test_stale_authenticated_response_cannot_overwrite_new_pending_mfa(self):
        for project in ("flask_discussion_frontend", "flask_admin_frontend"):
            with self.subTest(project=project):
                case = self._portal_case(project)
                browser = case["app"].test_client()
                self.assertEqual(self._login_fully(project, browser, case["account"]).status_code, 302)

                logout_token = set_csrf_token(browser, "logout-csrf-token")
                stale_cookie = browser.get_cookie(case["cookie_name"]).value
                with browser.session_transaction(base_url=HTTPS_BASE) as session:
                    old_nonce = session["_session_nonce"]

                with self._valid_repository(case):
                    logout = browser.post(
                        "/logout",
                        data={"csrf_token": logout_token},
                        base_url=HTTPS_BASE,
                    )
                self.assertEqual(logout.status_code, 302)
                self.assertFalse(
                    case["session_module"].active_session_registry.is_current(
                        case["account_id"], old_nonce
                    )
                )

                otp_token = self._start_pending_mfa(browser, case)
                pending_cookie = browser.get_cookie(case["cookie_name"]).value

                stale_tab = case["app"].test_client()
                stale_tab.set_cookie(case["cookie_name"], stale_cookie)
                stale_response = stale_tab.get(
                    case["landing"],
                    base_url=HTTPS_BASE,
                    follow_redirects=True,
                )
                self.assertEqual(stale_response.request.path, "/login")
                for response in (*stale_response.history, stale_response):
                    self.assertFalse(
                        any(
                            header.startswith(f'{case["cookie_name"]}=')
                            for header in response.headers.getlist("Set-Cookie")
                        )
                    )

                self.assertEqual(browser.get_cookie(case["cookie_name"]).value, pending_cookie)
                with browser.session_transaction(base_url=HTTPS_BASE) as session:
                    self.assertEqual(session["_pending_mfa_account_id"], case["account_id"])
                    self.assertEqual(session["_pending_mfa_challenge_id"], "fresh-challenge")

                with patch.object(
                    case["routes"].auth_service,
                    "verify_login_otp",
                    return_value={"status": "valid", "account": case["account"]},
                ):
                    verified = browser.post(
                        "/verify-otp",
                        data={"otp": "123456", "csrf_token": otp_token},
                        base_url=HTTPS_BASE,
                    )
                self.assertEqual(verified.status_code, 302)
                self.assertTrue(verified.headers["Location"].endswith(case["landing"]))
                with browser.session_transaction(base_url=HTTPS_BASE) as session:
                    self.assertEqual(session[case["auth_key"]], case["account_id"])
                    self.assertNotIn("_pending_mfa_challenge_id", session)

    def test_stale_otp_after_mfa_completion_never_reuses_otp(self):
        for project in ("flask_discussion_frontend", "flask_admin_frontend"):
            with self.subTest(project=project):
                case = self._portal_case(project)
                browser = case["app"].test_client()
                stale_otp_token = self._start_pending_mfa(browser, case, "completed-challenge")

                with patch.object(
                    case["routes"].auth_service,
                    "verify_login_otp",
                    return_value={"status": "valid", "account": case["account"]},
                ):
                    completed = browser.post(
                        "/verify-otp",
                        data={"otp": "123456", "csrf_token": stale_otp_token},
                        base_url=HTTPS_BASE,
                    )
                self.assertEqual(completed.status_code, 302)

                with self._valid_repository(case), patch.object(
                    case["routes"].auth_service, "verify_login_otp"
                ) as verify:
                    stale = browser.post(
                        "/verify-otp",
                        data={"otp": "123456", "csrf_token": stale_otp_token},
                        base_url=HTTPS_BASE,
                    )
                verify.assert_not_called()
                self.assertEqual(stale.status_code, 302)
                self.assertTrue(stale.headers["Location"].endswith(case["landing"]))
                with browser.session_transaction(base_url=HTTPS_BASE) as session:
                    self.assertEqual(session[case["auth_key"]], case["account_id"])

    def test_stale_otp_with_pending_mfa_redirects_without_verification(self):
        for project in ("flask_discussion_frontend", "flask_admin_frontend"):
            with self.subTest(project=project):
                case = self._portal_case(project)
                browser = case["app"].test_client()
                self._start_pending_mfa(browser, case, "preserved-challenge")

                with patch.object(case["routes"].auth_service, "verify_login_otp") as verify:
                    stale = browser.post(
                        "/verify-otp",
                        data={"otp": "123456", "csrf_token": "stale-token"},
                        base_url=HTTPS_BASE,
                    )
                verify.assert_not_called()
                self.assertEqual(stale.status_code, 302)
                self.assertTrue(stale.headers["Location"].endswith("/verify-otp"))
                with browser.session_transaction(base_url=HTTPS_BASE) as session:
                    self.assertEqual(session["_pending_mfa_account_id"], case["account_id"])
                    self.assertEqual(session["_pending_mfa_challenge_id"], "preserved-challenge")


if __name__ == "__main__":
    unittest.main()
