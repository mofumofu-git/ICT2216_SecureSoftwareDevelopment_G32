from ..dao.admin_repository import AdminRepository
from ..security_utils.validation import normalize_email
from ..security import verify_password


class AuthService:
    def __init__(self, admin_repository=None):
        self.admin_repository = admin_repository or AdminRepository()

    def authenticate_admin(self, email, password):
        if not email or not password:
            raise ValueError("Please enter your email and password.")
        try:
            email = normalize_email(email)
        except ValueError:
            raise ValueError("Invalid email or password.") from None

        admin = self.admin_repository.find_by_email(email)
        if admin is None or not verify_password(admin.admin_password, password):
            raise ValueError("Invalid email or password.")

        return admin

auth_service = AuthService()
