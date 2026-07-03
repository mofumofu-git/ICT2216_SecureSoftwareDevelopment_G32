import hashlib
import hmac
import logging
import os
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr

from ..dao.user_repository import UserRepository
from ..models import User
from ..security import hash_password, verify_password
from ..security_utils.validation import validate_password


logger = logging.getLogger(__name__)
PASSWORD_RESET_LIFETIME = timedelta(hours=1)


class AuthService:
    def __init__(self, user_repository=None):
        self.user_repository = user_repository or UserRepository()

    def get_user_by_email(self, email):
        return self.user_repository.find_by_email(email)

    def create_user(self, email, password, name, enrolled_program, cohort):
        validate_password(password)
        user = User(
            user_email=email,
            user_password=hash_password(password),
            user_name=name,
            enrolled_program=enrolled_program,
            cohort=cohort,
            account_status="active",
        )
        return self.user_repository.insert_user(user)

    def authenticate_user(self, email, password):
        if not email or not password:
            raise ValueError("Invalid email or password.")
        user = self.get_user_by_email(email)
        if user is None or not verify_password(user["user_password"], password):
            raise ValueError("Invalid email or password.")
        if user.get("account_status") != "active":
            raise ValueError("This account is disabled.")

        return {
            "user_id": int(user["user_id"]),
            "user_email": user["user_email"],
            "user_name": user["user_name"],
            "is_moderator": bool(user.get("is_moderator", False)),
            "points_count": int(user.get("points_count", 0)),
            "account_status": user.get("account_status", "active"),
        }

    def begin_login(self, email, password):
        user = self.authenticate_user(email, password)
        challenge_id = self._issue_login_otp(user)
        return {"account_id": int(user["user_id"]), "challenge_id": challenge_id}

    def resend_login_otp(self, account_id):
        user = self.user_repository.find_account_by_id(account_id)
        if user is None or user.get("account_status") != "active":
            raise ValueError("Verification challenge is no longer valid.")
        challenge_id = self._issue_login_otp(user)
        return {"account_id": int(user["user_id"]), "challenge_id": challenge_id}

    def verify_login_otp(self, account_id, challenge_id, otp):
        candidate_hmac = self._otp_hmac(otp if isinstance(otp, str) else "")
        status = self.user_repository.consume_login_otp(challenge_id, account_id, candidate_hmac)
        if status != "valid":
            return {"status": status}
        user = self.user_repository.find_account_by_id(account_id)
        if user is None or user.get("account_status") != "active":
            return {"status": "invalid"}
        return {
            "status": "valid",
            "account": {
                "user_id": int(user["user_id"]),
                "user_email": user["user_email"],
                "user_name": user["user_name"],
                "is_moderator": bool(user.get("is_moderator", False)),
                "points_count": int(user.get("points_count", 0)),
                "account_status": user.get("account_status", "active"),
            },
        }

    def invalidate_login_otp(self, challenge_id, account_id):
        self.user_repository.invalidate_login_otp(challenge_id, account_id)

    def _issue_login_otp(self, user):
        otp = f"{secrets.randbelow(1_000_000):06d}"
        challenge_id = secrets.token_urlsafe(32)
        expires_at = datetime.now() + timedelta(minutes=3)
        account_id = int(user["user_id"])
        self.user_repository.create_login_otp(
            account_id, challenge_id, self._otp_hmac(otp), expires_at
        )
        try:
            self._send_otp_email(user["user_email"], otp)
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            self.user_repository.invalidate_login_otp(challenge_id, account_id)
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
        self._send_email(
            recipient,
            "CourseDiscuss verification code",
            f"Your CourseDiscuss verification code is {otp}. It expires in 3 minutes.",
        )

    def create_password_reset(self, email, base_url):
        self._validate_email_settings()

        user = self.get_user_by_email(email)
        if user is None or user.get("account_status") != "active":
            return False

        token = secrets.token_urlsafe(32)
        token_hash = self._hash_token(token)
        expires_at = datetime.now() + PASSWORD_RESET_LIFETIME
        self.user_repository.create_password_reset_token(user["user_id"], token_hash, expires_at)

        reset_url = f"{base_url.rstrip('/')}/reset-password/{token}"
        self._send_reset_email(user["user_email"], reset_url)
        return True

    def get_password_reset_status(self, token):
        if not token:
            raise ValueError("Invalid reset link.")

        reset = self.user_repository.find_valid_password_reset_token(self._hash_token(token))
        if reset is None:
            raise ValueError("This reset link is invalid or expired.")

        return {"seconds_remaining": max(0, int(reset["seconds_remaining"]))}

    def reset_password(self, token, password, confirm_password):
        if not token:
            raise ValueError("Invalid reset link.")
        if not password or not confirm_password:
            raise ValueError("Please complete all password fields.")
        if password != confirm_password:
            raise ValueError("Passwords do not match.")
        validate_password(password)

        reset = self.user_repository.find_valid_password_reset_token(self._hash_token(token))
        if reset is None:
            raise ValueError("This reset link is invalid or expired.")

        account = self.user_repository.find_account_by_id(reset["user_id"])
        if account is None:
            raise ValueError("This reset link is invalid or expired.")
        if verify_password(account["user_password"], password):
            raise ValueError("New password cannot be the same as your current password.")

        user = User(user_id=reset["user_id"], user_password=hash_password(password))
        self.user_repository.update_password_and_use_reset_token(user, reset["token_id"])

    def _hash_token(self, token):
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _validate_email_settings(self):
        try:
            self._smtp_settings()
        except ValueError as exc:
            raise ValueError("Password reset email is not configured.") from exc

    def _send_reset_email(self, recipient, reset_url):
        body = (
            "We received a request to reset your CourseDiscuss password.\n\n"
            f"Reset your password here: {reset_url}\n\n"
            "This link expires 1 hour after this email was sent. Opening or refreshing the link "
            "does not restart the timer. After your password is reset successfully, the link "
            "cannot be used again.\n\n"
            "If you did not request this, you can ignore this email.\n"
        )
        try:
            self._send_email(recipient, "CourseDiscuss password reset", body)
        except (OSError, smtplib.SMTPException) as exc:
            logger.exception("Failed to send password reset email")
            raise ValueError("Unable to send reset email right now. Please try again later.") from exc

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

    def _send_email(self, recipient, subject, body):
        settings = self._smtp_settings()
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = (
            formataddr((settings["sender_name"], settings["sender"]))
            if settings["sender_name"]
            else settings["sender"]
        )
        message["To"] = recipient
        message.set_content(body)

        with smtplib.SMTP(settings["host"], settings["port"], timeout=10) as smtp:
            if settings["tls"]:
                smtp.starttls(context=ssl.create_default_context())
            if settings["username"]:
                smtp.login(settings["username"], settings["password"])
            smtp.send_message(message)


auth_service = AuthService()
