import hashlib
import os
import secrets
import smtplib
from datetime import datetime, timedelta
from email.message import EmailMessage

from ..dao.user_repository import UserRepository
from ..security_utils.validation import normalize_email, normalize_text, validate_password
from ..models import User
from ..security import hash_password, verify_password


class AuthService:
    def __init__(self, user_repository=None):
        self.user_repository = user_repository or UserRepository()

    def get_user_by_email(self, email):
        try:
            email = normalize_email(email)
        except ValueError:
            return None
        return self.user_repository.find_by_email(email)

    def create_user(self, email, password, name, enrolled_program, cohort):
        email = normalize_email(email)
        name = normalize_text(name, "Name", 64)
        enrolled_program = normalize_text(enrolled_program, "Program", 64)
        cohort = normalize_text(cohort, "Cohort", 32)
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
            raise ValueError("Please enter your email and password.")
        user = self.get_user_by_email(email)
        if user is None or not verify_password(user["user_password"], password):
            raise ValueError("Invalid email or password.")
        if user.get("account_status") != "active":
            raise ValueError("Invalid email or password.")
        return user

    def create_password_reset(self, email, base_url):
        user = self.get_user_by_email(email)
        if user is None or user.get("account_status") != "active":
            return None

        token = secrets.token_urlsafe(32)
        token_hash = self._hash_token(token)
        expires_at = datetime.now() + timedelta(hours=1)
        self.user_repository.create_password_reset_token(user["user_id"], token_hash, expires_at)

        reset_url = f"{base_url.rstrip('/')}/reset-password/{token}"
        self._send_reset_email(user["user_email"], reset_url)
        return reset_url

    def reset_password(self, token, password, confirm_password):
        if not token:
            raise ValueError("Invalid reset link.")
        if not password or not confirm_password:
            raise ValueError("Please complete all password fields.")
        validate_password(password)
        if password != confirm_password:
            raise ValueError("Passwords do not match.")

        reset = self.user_repository.find_valid_password_reset_token(self._hash_token(token))
        if reset is None:
            raise ValueError("This reset link is invalid or expired.")

        user = User(user_id=reset["user_id"], user_password=hash_password(password))
        self.user_repository.update_password_and_use_reset_token(user, reset["token_id"])

    def _hash_token(self, token):
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _send_reset_email(self, recipient, reset_url):
        host = os.environ.get("SMTP_HOST", "").strip()
        sender = os.environ.get("SMTP_FROM", "no-reply@coursediscuss.local")
        if not host:
            print(f"Password reset link for {recipient}: {reset_url}")
            return

        message = EmailMessage()
        message["Subject"] = "CourseDiscuss password reset"
        message["From"] = sender
        message["To"] = recipient
        message.set_content(f"Use this link to reset your password: {reset_url}")

        port = int(os.environ.get("SMTP_PORT", "25"))
        username = os.environ.get("SMTP_USER", "")
        password = os.environ.get("SMTP_PASS", "")
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            if os.environ.get("SMTP_TLS", "0") == "1":
                smtp.starttls()
            if username:
                smtp.login(username, password)
            smtp.send_message(message)


auth_service = AuthService()
