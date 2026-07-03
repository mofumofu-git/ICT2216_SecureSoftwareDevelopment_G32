import hashlib
import hmac
import os
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr

from ..dao.admin_repository import AdminRepository
from ..security import verify_password


class AuthService:
    def __init__(self, admin_repository=None):
        self.admin_repository = admin_repository or AdminRepository()

    def authenticate_admin(self, email, password):
        if not email or not password:
            raise ValueError("Invalid email or password.")

        admin = self.admin_repository.find_by_email(email)
        if admin is None or not verify_password(admin.admin_password, password):
            raise ValueError("Invalid email or password.")

        return {
            "admin_id": int(admin.admin_id),
            "admin_email": admin.admin_email,
            "admin_name": admin.admin_name,
        }

    def begin_login(self, email, password):
        admin = self.authenticate_admin(email, password)
        challenge_id = self._issue_login_otp(admin)
        return {"account_id": int(admin["admin_id"]), "challenge_id": challenge_id}

    def resend_login_otp(self, account_id):
        admin = self.admin_repository.find_by_id(account_id)
        if admin is None:
            raise ValueError("Verification challenge is no longer valid.")
        challenge_id = self._issue_login_otp(admin)
        return {"account_id": int(admin.admin_id), "challenge_id": challenge_id}

    def verify_login_otp(self, account_id, challenge_id, otp):
        candidate_hmac = self._otp_hmac(otp if isinstance(otp, str) else "")
        status = self.admin_repository.consume_login_otp(challenge_id, account_id, candidate_hmac)
        if status != "valid":
            return {"status": status}
        admin = self.admin_repository.find_by_id(account_id)
        if admin is None:
            return {"status": "invalid"}
        return {
            "status": "valid",
            "account": {
                "admin_id": int(admin.admin_id),
                "admin_email": admin.admin_email,
                "admin_name": admin.admin_name,
            },
        }

    def invalidate_login_otp(self, challenge_id, account_id):
        self.admin_repository.invalidate_login_otp(challenge_id, account_id)

    def _issue_login_otp(self, admin):
        if isinstance(admin, dict):
            account_id = int(admin["admin_id"])
            recipient = admin["admin_email"]
        else:
            account_id = int(admin.admin_id)
            recipient = admin.admin_email
        otp = f"{secrets.randbelow(1_000_000):06d}"
        challenge_id = secrets.token_urlsafe(32)
        expires_at = datetime.now() + timedelta(minutes=3)
        self.admin_repository.create_login_otp(
            account_id, challenge_id, self._otp_hmac(otp), expires_at
        )
        try:
            self._send_otp_email(recipient, otp)
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            self.admin_repository.invalidate_login_otp(challenge_id, account_id)
            raise ValueError("Unable to send verification code. Please try again.") from exc
        return challenge_id

    def _otp_hmac(self, otp):
        pepper = os.environ.get("OTP_PEPPER", "")
        if not pepper:
            raise ValueError("Email verification is not configured.")
        return hmac.new(
            pepper.encode("utf-8"), otp.encode("utf-8"), hashlib.sha256
        ).hexdigest()

    def _send_otp_email(self, recipient, otp):
        settings = self._smtp_settings()
        message = EmailMessage()
        message["Subject"] = "CourseDiscuss admin verification code"
        message["From"] = (
            formataddr((settings["sender_name"], settings["sender"]))
            if settings["sender_name"]
            else settings["sender"]
        )
        message["To"] = recipient
        message.set_content(
            f"Your administrator verification code is {otp}. It expires in 3 minutes."
        )

        with smtplib.SMTP(settings["host"], settings["port"], timeout=10) as smtp:
            if settings["tls"]:
                smtp.starttls(context=ssl.create_default_context())
            if settings["username"]:
                smtp.login(settings["username"], settings["password"])
            smtp.send_message(message)

    def _smtp_settings(self):
        host = os.environ.get("SMTP_HOST", "").strip()
        sender = os.environ.get("SMTP_FROM", "").strip()
        sender_name = os.environ.get("SMTP_FROM_NAME", "").strip()
        username = os.environ.get("SMTP_USER", "")
        password = os.environ.get("SMTP_PASS", "")
        tls_value = os.environ.get("SMTP_TLS", "").strip().lower()
        try:
            port = int(os.environ.get("SMTP_PORT", ""))
        except ValueError as exc:
            raise ValueError("SMTP_PORT must be a number.") from exc
        if not host or not sender or bool(username) != bool(password):
            raise ValueError("SMTP sender configuration is incomplete.")
        if tls_value not in {"1", "true", "yes", "on", "0", "false", "no", "off"}:
            raise ValueError("SMTP_TLS must be a boolean value.")
        return {
            "host": host,
            "port": port,
            "sender": sender,
            "sender_name": sender_name,
            "username": username,
            "password": password,
            "tls": tls_value in {"1", "true", "yes", "on"},
        }


auth_service = AuthService()
