import hashlib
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
        if not os.environ.get("SMTP_HOST", "").strip():
            raise ValueError("Password reset email is not configured.")

    def _send_reset_email(self, recipient, reset_url):
        host = os.environ.get("SMTP_HOST", "").strip()
        sender = os.environ.get("SMTP_FROM", "no-reply@coursediscuss.local").strip()
        sender_name = os.environ.get("SMTP_FROM_NAME", "CourseDiscuss Admin").strip()

        message = EmailMessage()
        message["Subject"] = "CourseDiscuss password reset"
        message["From"] = formataddr((sender_name, sender)) if sender_name else sender
        message["To"] = recipient
        message.set_content(
            "We received a request to reset your CourseDiscuss password.\n\n"
            f"Reset your password here: {reset_url}\n\n"
            "This link expires 1 hour after this email was sent. Opening or refreshing the link "
            "does not restart the timer. After your password is reset successfully, the link "
            "cannot be used again.\n\n"
            "If you did not request this, you can ignore this email.\n"
        )

        try:
            port = int(os.environ.get("SMTP_PORT", "587"))
        except ValueError as exc:
            raise ValueError("SMTP_PORT must be a number.") from exc
        username = os.environ.get("SMTP_USER", "")
        password = os.environ.get("SMTP_PASS", "")
        try:
            with smtplib.SMTP(host, port, timeout=10) as smtp:
                if os.environ.get("SMTP_TLS", "0") == "1":
                    smtp.starttls(context=ssl.create_default_context())
                if username:
                    smtp.login(username, password)
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException) as exc:
            logger.exception("Failed to send password reset email to %s", recipient)
            raise ValueError("Unable to send reset email right now. Please try again later.") from exc


auth_service = AuthService()
