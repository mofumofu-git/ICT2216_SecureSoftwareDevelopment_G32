from ..dao.admin_repository import AdminRepository
from ..security import verify_password


class AuthService:
    def __init__(self, admin_repository=None):
        self.admin_repository = admin_repository or AdminRepository()

    def authenticate_admin(self, email, password):
        # TODO: password verification temporarily disabled — re-enable the
        # verify_password() check once the password feature is implemented.
        if not email:
            raise ValueError("Please enter your email.")

        admin = self.admin_repository.find_by_email(email)
        if admin is None:
            raise ValueError("Invalid email or password.")

        return admin

auth_service = AuthService()
