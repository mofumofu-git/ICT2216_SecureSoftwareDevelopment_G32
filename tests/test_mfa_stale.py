from __future__ import annotations

import sys
import unittest
from unittest.mock import patch

from smoke_flask_apps import HTTPS_BASE, extract_csrf_token, fake_admin, fake_discussion_user, load_flask_app


class StaleMfaFrontendTests(unittest.TestCase):
    MFA_EXPIRED_MESSAGE = "Your verification session has expired. Please sign in again."

    def _frontend_case(self, project):
        app = load_flask_app(project)
        client = app.test_client()
        routes = sys.modules["app.auth.routes"]
        if project == "flask_discussion_frontend":
            account = fake_discussion_user(user_id=61)
            return client, routes, 61, account["user_email"], "user_id"
        account = fake_admin(admin_id=71)
        return client, routes, 71, account.admin_email, "admin_id"

    def _begin_pending_mfa(self, client, routes, account_id, email):
        token = extract_csrf_token(client.get("/login", base_url=HTTPS_BASE))
        with patch.object(
            routes.auth_service,
            "begin_login",
            return_value={"account_id": account_id, "challenge_id": "stale-challenge"},
        ):
            response = client.post(
                "/login",
                data={"email": email, "password": "password", "csrf_token": token},
                base_url=HTTPS_BASE,
            )
        self.assertEqual(response.status_code, 302)
        return extract_csrf_token(client.get("/verify-otp", base_url=HTTPS_BASE))

    def test_stale_otp_posts_redirect_safely_for_both_portals(self):
        for project in ("flask_discussion_frontend", "flask_admin_frontend"):
            with self.subTest(project=project):
                client, routes, account_id, email, auth_session_key = self._frontend_case(project)
                stale_token = self._begin_pending_mfa(client, routes, account_id, email)

                with patch.object(routes.auth_service, "invalidate_login_otp"):
                    logout = client.post(
                        "/logout",
                        data={"csrf_token": stale_token},
                        base_url=HTTPS_BASE,
                    )
                self.assertEqual(logout.status_code, 302)

                with patch.object(routes.auth_service, "verify_login_otp") as verify:
                    response = client.post(
                        "/verify-otp",
                        data={"otp": "123456", "csrf_token": stale_token},
                        base_url=HTTPS_BASE,
                        follow_redirects=True,
                    )
                verify.assert_not_called()
                self.assertEqual(response.request.path, "/login")
                self.assertIn(self.MFA_EXPIRED_MESSAGE, response.get_data(as_text=True))
                with client.session_transaction(base_url=HTTPS_BASE) as session:
                    self.assertNotIn(auth_session_key, session)
                    self.assertNotIn("_pending_mfa_account_id", session)
                    self.assertNotIn("_pending_mfa_challenge_id", session)

                current_token = extract_csrf_token(response)
                with patch.object(routes.auth_service, "verify_login_otp") as verify:
                    no_pending = client.post(
                        "/verify-otp",
                        data={"otp": "123456", "csrf_token": current_token},
                        base_url=HTTPS_BASE,
                        follow_redirects=True,
                    )
                verify.assert_not_called()
                self.assertEqual(no_pending.request.path, "/login")
                self.assertIn(self.MFA_EXPIRED_MESSAGE, no_pending.get_data(as_text=True))

                current_token = extract_csrf_token(no_pending)
                with patch.object(routes.auth_service, "resend_login_otp") as resend:
                    stale_resend = client.post(
                        "/resend-otp",
                        data={"csrf_token": current_token},
                        base_url=HTTPS_BASE,
                        follow_redirects=True,
                    )
                resend.assert_not_called()
                self.assertEqual(stale_resend.request.path, "/login")
                self.assertIn(self.MFA_EXPIRED_MESSAGE, stale_resend.get_data(as_text=True))

                unrelated = client.post(
                    "/logout",
                    data={"csrf_token": "invalid"},
                    base_url=HTTPS_BASE,
                )
                self.assertEqual(unrelated.status_code, 400)
                self.assertIn("Bad request", unrelated.get_data(as_text=True))

    def test_wrong_otp_keeps_valid_mfa_session_for_both_portals(self):
        for project in ("flask_discussion_frontend", "flask_admin_frontend"):
            with self.subTest(project=project):
                client, routes, account_id, email, auth_session_key = self._frontend_case(project)
                token = self._begin_pending_mfa(client, routes, account_id, email)
                with patch.object(
                    routes.auth_service,
                    "verify_login_otp",
                    return_value={"status": "incorrect"},
                ):
                    response = client.post(
                        "/verify-otp",
                        data={"otp": "000000", "csrf_token": token},
                        base_url=HTTPS_BASE,
                    )
                self.assertEqual(response.status_code, 200)
                self.assertIn("Incorrect verification code.", response.get_data(as_text=True))
                with client.session_transaction(base_url=HTTPS_BASE) as session:
                    self.assertNotIn(auth_session_key, session)
                    self.assertEqual(session["_pending_mfa_account_id"], account_id)
                    self.assertEqual(session["_pending_mfa_challenge_id"], "stale-challenge")


if __name__ == "__main__":
    unittest.main()
