from ..dao.admin_repository import AdminRepository
from ..security import hash_password, verify_password


class AccountService:
    def __init__(self, admin_repository=None):
        self.admin_repository = admin_repository or AdminRepository()

    def get_admin_account(self, admin_id):
        return self.admin_repository.find_by_id(admin_id)

    def update_admin_profile_details(self, admin_id, name, email):
        if not name or not email:
            raise ValueError("Name and email are required.")
        if len(name) > 64:
            raise ValueError("Name must be 64 characters or fewer.")
        if len(email) > 64:
            raise ValueError("Email must be 64 characters or fewer.")
        if "@" not in email:
            raise ValueError("Please enter a valid email address.")
        if self.admin_repository.name_exists_for_other_admin(name, admin_id):
            raise ValueError("Another admin already uses that name.")
        if self.admin_repository.email_exists_for_other_admin(email, admin_id):
            raise ValueError("Another admin already uses that email.")

        admin = self.get_admin_account(admin_id)
        if admin is None:
            raise ValueError("Admin account not found.")

        admin.admin_name = name
        admin.admin_email = email
        self.admin_repository.update_profile(admin)
        return admin

    def change_admin_password(self, admin_id, current_password, new_password, confirm_password):
        if not current_password or not new_password or not confirm_password:
            raise ValueError("Please complete all password fields.")

        admin = self.get_admin_account(admin_id)
        if admin is None:
            raise ValueError("Admin account not found.")
        if not verify_password(admin.admin_password, current_password):
            raise ValueError("Current password is incorrect.")
        if len(new_password) > 64:
            raise ValueError("Password must be 64 characters or fewer.")
        if new_password != confirm_password:
            raise ValueError("New passwords do not match.")

        admin.admin_password = hash_password(new_password)
        self.admin_repository.update_password(admin)
        return admin


account_service = AccountService()
