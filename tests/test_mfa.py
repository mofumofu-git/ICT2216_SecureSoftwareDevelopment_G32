from __future__ import annotations

import hmac
import os
import sys
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from smoke_flask_apps import HTTPS_BASE, extract_csrf_token, fake_admin, fake_discussion_user, load_flask_app


ROOT = Path(__file__).resolve().parents[1]


def clear_app_package():
    for module_name in list(sys.modules):
        if module_name == "app" or module_name.startswith("app."):
            del sys.modules[module_name]


@contextmanager
def project_imports(project_dir):
    clear_app_package()
    sys.path.insert(0, str(ROOT / project_dir))
    try:
        yield
    finally:
        sys.path.remove(str(ROOT / project_dir))
        clear_app_package()


class MemoryOtpRepository:
    def __init__(self, account, id_field):
        self.account = account
        self.id_field = id_field
        self.challenges = {}
        self.created = 0

    def _id(self):
        if isinstance(self.account, dict):
            return int(self.account[self.id_field])
        return int(getattr(self.account, self.id_field))

    def find_by_email(self, email):
        if isinstance(self.account, dict):
            account_email = self.account.get("user_email") or self.account.get("admin_email")
        else:
            account_email = getattr(self.account, "user_email", None) or getattr(self.account, "admin_email")
        return self.account if email.lower() == account_email.lower() else None

    def find_account_by_id(self, account_id):
        return self.account if int(account_id) == self._id() else None

    def find_by_id(self, account_id):
        return self.find_account_by_id(account_id)

    def create_login_otp(self, account_id, challenge_id, otp_hmac, expires_at):
        for challenge in self.challenges.values():
            if challenge["account_id"] == int(account_id) and not challenge["used"]:
                challenge["used"] = True
        self.challenges[challenge_id] = {
            "account_id": int(account_id),
            "otp_hmac": otp_hmac,
            "expires_at": expires_at,
            "attempts": 0,
            "used": False,
        }
        self.created += 1
        return challenge_id

    def consume_login_otp(self, challenge_id, account_id, candidate_hmac):
        challenge = self.challenges.get(challenge_id)
        if challenge is None or challenge["account_id"] != int(account_id):
            return "invalid"
        if challenge["used"]:
            return "used"
        if challenge["expires_at"] <= datetime.now():
            challenge["used"] = True
            return "expired"
        if challenge["attempts"] >= 3:
            return "attempts_exceeded"
        if not hmac.compare_digest(challenge["otp_hmac"], candidate_hmac):
            challenge["attempts"] += 1
            if challenge["attempts"] >= 3:
                challenge["used"] = True
                return "attempts_exceeded"
            return "incorrect"
        challenge["used"] = True
        return "valid"

    def invalidate_login_otp(self, challenge_id, account_id):
        challenge = self.challenges.get(challenge_id)
        if challenge is not None and challenge["account_id"] == int(account_id):
            challenge["used"] = True


class MfaBackendTests(unittest.TestCase):
    def _service_case(self, project):
        if project == "flask_discussion_backend":
            from app.auth.services import AuthService
            from app.models import User
            from app.security import hash_password

            account = User(
                user_id=7,
                user_email="student@example.com",
                user_password=hash_password("correct-password"),
                user_name="Student",
                points_count=0,
                account_status="active",
            )
            repository = MemoryOtpRepository(account, "user_id")
            service = AuthService(repository)
            email = account.user_email
        else:
            from app.auth.services import AuthService
            from app.models import Admin
            from app.security import hash_password

            account = Admin(
                admin_id=3,
                admin_email="admin@example.com",
                admin_password=hash_password("correct-password"),
                admin_name="Administrator",
            )
            repository = MemoryOtpRepository(account, "admin_id")
            service = AuthService(repository)
            email = account.admin_email
        return service, repository, account, email

    def test_wrong_password_does_not_create_or_send_otp(self):
        for project in ("flask_discussion_backend", "flask_admin_backend"):
            with self.subTest(project=project), project_imports(project):
                service, repository, _, email = self._service_case(project)
                with patch.object(service, "_send_otp_email") as send:
                    with self.assertRaisesRegex(ValueError, "Invalid email or password"):
                        service.begin_login(email, "wrong-password")
                self.assertEqual(repository.created, 0)
                send.assert_not_called()

    def test_otp_lifecycle_and_plaintext_protection(self):
        for project in ("flask_discussion_backend", "flask_admin_backend"):
            with self.subTest(project=project), project_imports(project):
                service, repository, _, email = self._service_case(project)
                sent_messages = []
                with patch.dict(os.environ, {"OTP_PEPPER": "test-pepper"}, clear=False):
                    with patch.object(
                        service,
                        "_send_otp_email",
                        side_effect=lambda recipient, otp: sent_messages.append((recipient, otp)),
                    ):
                        first = service.begin_login(email, "correct-password")
                        recipient, otp = sent_messages[-1]
                        self.assertEqual(recipient, email)
                        stored = repository.challenges[first["challenge_id"]]["otp_hmac"]
                        self.assertNotEqual(stored, otp)
                        self.assertNotIn(otp, stored)
                        self.assertEqual(len(stored), 64)

                        second = service.resend_login_otp(first["account_id"])
                        self.assertEqual(
                            service.verify_login_otp(first["account_id"], first["challenge_id"], otp)["status"],
                            "used",
                        )
                        resend_recipient, valid_otp = sent_messages[-1]
                        self.assertEqual(resend_recipient, email)
                        result = service.verify_login_otp(
                            second["account_id"], second["challenge_id"], valid_otp
                        )
                        self.assertEqual(result["status"], "valid")
                        self.assertIn("account", result)
                        self.assertNotIn("user_password", result["account"])
                        self.assertNotIn("admin_password", result["account"])
                        self.assertEqual(
                            service.verify_login_otp(second["account_id"], second["challenge_id"], valid_otp)["status"],
                            "used",
                        )

    def test_expiry_and_three_failures_reject_later_correct_code(self):
        for project in ("flask_discussion_backend", "flask_admin_backend"):
            with self.subTest(project=project), project_imports(project):
                service, repository, _, email = self._service_case(project)
                sent_codes = []
                with patch.dict(os.environ, {"OTP_PEPPER": "test-pepper"}, clear=False):
                    with patch.object(service, "_send_otp_email", side_effect=lambda recipient, otp: sent_codes.append(otp)):
                        expired = service.begin_login(email, "correct-password")
                        repository.challenges[expired["challenge_id"]]["expires_at"] = datetime.now() - timedelta(seconds=1)
                        self.assertEqual(
                            service.verify_login_otp(expired["account_id"], expired["challenge_id"], sent_codes[-1])["status"],
                            "expired",
                        )

                        challenge = service.resend_login_otp(expired["account_id"])
                        correct = sent_codes[-1]
                        wrong_codes = [f"{number:06d}" for number in range(4) if f"{number:06d}" != correct][:3]
                        self.assertEqual(service.verify_login_otp(challenge["account_id"], challenge["challenge_id"], wrong_codes[0])["status"], "incorrect")
                        self.assertEqual(service.verify_login_otp(challenge["account_id"], challenge["challenge_id"], wrong_codes[1])["status"], "incorrect")
                        self.assertEqual(service.verify_login_otp(challenge["account_id"], challenge["challenge_id"], wrong_codes[2])["status"], "attempts_exceeded")
                        self.assertIn(
                            service.verify_login_otp(challenge["account_id"], challenge["challenge_id"], correct)["status"],
                            {"used", "attempts_exceeded"},
                        )

    def test_failed_smtp_delivery_invalidates_new_challenge(self):
        for project in ("flask_discussion_backend", "flask_admin_backend"):
            with self.subTest(project=project), project_imports(project):
                service, repository, _, email = self._service_case(project)
                with patch.dict(os.environ, {"OTP_PEPPER": "test-pepper"}, clear=False):
                    with patch.object(service, "_send_otp_email", side_effect=OSError("SMTP unavailable")):
                        with self.assertRaisesRegex(ValueError, "Unable to send verification code"):
                            service.begin_login(email, "correct-password")
                self.assertEqual(repository.created, 1)
                self.assertTrue(next(iter(repository.challenges.values()))["used"])


class MfaFrontendSessionTests(unittest.TestCase):
    def test_discussion_password_factor_creates_only_pending_session_then_otp_authenticates(self):
        app = load_flask_app("flask_discussion_frontend")
        client = app.test_client()
        routes = sys.modules["app.auth.routes"]
        user = fake_discussion_user(user_id=41)

        token = extract_csrf_token(client.get("/login", base_url=HTTPS_BASE))
        with patch.object(routes.auth_service, "begin_login", return_value={"account_id": 41, "challenge_id": "challenge"}):
            response = client.post(
                "/login",
                data={"email": user["user_email"], "password": "password", "csrf_token": token},
                base_url=HTTPS_BASE,
            )
        self.assertEqual(response.status_code, 302)
        with client.session_transaction(base_url=HTTPS_BASE) as session:
            self.assertNotIn("user_id", session)
            self.assertEqual(session["_pending_mfa_account_id"], 41)
            self.assertNotIn("otp", session)

        token = extract_csrf_token(client.get("/verify-otp", base_url=HTTPS_BASE))
        with patch.object(routes.auth_service, "verify_login_otp", return_value={"status": "valid", "account": user}):
            client.post("/verify-otp", data={"otp": "123456", "csrf_token": token}, base_url=HTTPS_BASE)
        with client.session_transaction(base_url=HTTPS_BASE) as session:
            self.assertEqual(session["user_id"], 41)
            self.assertNotIn("_pending_mfa_challenge_id", session)

    def test_admin_password_factor_creates_only_pending_session_then_otp_authenticates(self):
        app = load_flask_app("flask_admin_frontend")
        client = app.test_client()
        routes = sys.modules["app.auth.routes"]
        admin = fake_admin(admin_id=51)

        token = extract_csrf_token(client.get("/login", base_url=HTTPS_BASE))
        with patch.object(routes.auth_service, "begin_login", return_value={"account_id": 51, "challenge_id": "challenge"}):
            client.post(
                "/login",
                data={"email": admin.admin_email, "password": "password", "csrf_token": token},
                base_url=HTTPS_BASE,
            )
        with client.session_transaction(base_url=HTTPS_BASE) as session:
            self.assertNotIn("admin_id", session)
            self.assertEqual(session["_pending_mfa_account_id"], 51)
            self.assertNotIn("otp", session)

        token = extract_csrf_token(client.get("/verify-otp", base_url=HTTPS_BASE))
        with patch.object(routes.auth_service, "verify_login_otp", return_value={"status": "valid", "account": admin}):
            client.post("/verify-otp", data={"otp": "123456", "csrf_token": token}, base_url=HTTPS_BASE)
        with client.session_transaction(base_url=HTTPS_BASE) as session:
            self.assertEqual(session["admin_id"], 51)
            self.assertNotIn("_pending_mfa_challenge_id", session)


if __name__ == "__main__":
    unittest.main()
