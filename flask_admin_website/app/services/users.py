from ..dao.user_repository import UserRepository
from ..models import User
from ..security import hash_password


class UserService:
    def __init__(self, user_repository=None):
        self.user_repository = user_repository or UserRepository()

    def get_users_by_role(self, is_moderator):
        return self.user_repository.find_by_role(is_moderator)

    def get_users(self):
        return self.user_repository.find_all()

    def get_moderator_users(self):
        return self.user_repository.find_moderators()

    def get_user(self, user_id):
        return self.user_repository.find_by_id(user_id)

    def user_email_exists(self, email):
        return self.user_repository.email_exists(email)

    def create_user(self, name, email, password, is_moderator, enrolled_program, cohort):
        if not name or not email or not password or not enrolled_program or not cohort:
            raise ValueError("All fields are required.")
        if len(name) > 64:
            raise ValueError("Display name must be 64 characters or fewer.")
        if len(email) > 120:
            raise ValueError("Email must be 120 characters or fewer.")
        if "@" not in email:
            raise ValueError("Please enter a valid email address.")
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters.")
        if len(enrolled_program) > 128:
            raise ValueError("Programme must be 128 characters or fewer.")
        if len(cohort) > 16:
            raise ValueError("Cohort must be 16 characters or fewer.")
        if self.user_repository.email_exists(email):
            raise ValueError("A user with that email already exists.")

        user = User(
            user_id=0,
            user_name=name,
            user_email=email,
            user_password_hash=hash_password(password),
            is_moderator=is_moderator,
            account_status="active",
            enrolled_program=enrolled_program,
            cohort=cohort,
        )
        return self.user_repository.insert_user(user)

    def update_user_moderator_status(self, user_id, is_moderator):
        if user_id <= 0:
            raise ValueError("Invalid user.")
        user = self.user_repository.find_by_id(user_id)
        if user is None:
            raise ValueError("User not found.")

        user.is_moderator = bool(is_moderator)
        return self.user_repository.update_moderator_status(user)

    def update_user_details(self, user_id, name, email, enrolled_program, cohort):
        if user_id <= 0:
            raise ValueError("Invalid user.")
        if not name or not email or not enrolled_program or not cohort:
            raise ValueError("All user details are required.")
        if len(name) > 64:
            raise ValueError("Display name must be 64 characters or fewer.")
        if len(email) > 120:
            raise ValueError("Email must be 120 characters or fewer.")
        if "@" not in email:
            raise ValueError("Please enter a valid email address.")
        if len(enrolled_program) > 128:
            raise ValueError("Programme must be 128 characters or fewer.")
        if len(cohort) > 16:
            raise ValueError("Cohort must be 16 characters or fewer.")

        user = self.user_repository.find_by_id(user_id)
        if user is None:
            raise ValueError("User not found.")
        if self.user_repository.email_exists(email, exclude_user_id=user_id):
            raise ValueError("Another user with that email already exists.")

        user.user_name = name
        user.user_email = email
        user.enrolled_program = enrolled_program
        user.cohort = cohort
        return self.user_repository.update_user_details(user)

    def update_user_account_status(self, user_id, account_status):
        if user_id <= 0:
            raise ValueError("Invalid user.")
        if account_status not in {"active", "disabled"}:
            raise ValueError("Invalid account status.")
        user = self.user_repository.find_by_id(user_id)
        if user is None:
            raise ValueError("User not found.")
        user.account_status = account_status
        return self.user_repository.update_account_status(user)

    def delete_user(self, user_id):
        if user_id <= 0:
            raise ValueError("Invalid user.")
        if self.user_repository.find_by_id(user_id) is None:
            raise ValueError("User not found.")

        thread_ids, comment_ids, own_comment_ids = self.user_repository.collect_user_delete_graph(user_id)
        return self.user_repository.delete_user_graph(user_id, thread_ids, comment_ids, own_comment_ids)


user_service = UserService()
