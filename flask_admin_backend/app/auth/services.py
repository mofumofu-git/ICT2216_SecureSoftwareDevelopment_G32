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


auth_service = AuthService()
