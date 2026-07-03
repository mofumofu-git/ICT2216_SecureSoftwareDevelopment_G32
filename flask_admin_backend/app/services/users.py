from ..dao.user_repository import UserRepository
from ..models import User
from ..security import hash_password
from ..security_utils.validation import normalize_email, normalize_text, validate_password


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
        name = normalize_text(name, "Display name", 64)
        email = normalize_email(email)
        validate_password(password)
        enrolled_program = normalize_text(enrolled_program, "Programme", 128)
        cohort = normalize_text(cohort, "Cohort", 32)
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
        name = normalize_text(name, "Display name", 64)
        email = normalize_email(email)
        enrolled_program = normalize_text(enrolled_program, "Programme", 128)
        cohort = normalize_text(cohort, "Cohort", 32)

        user = self.user_repository.find_by_id(user_id)
        if user is None:
            raise ValueError("User not found.")
        if self.user_repository.email_exists(email, exclude_user_id=user_id):
            raise ValueError("Another user with that email already exists.")

        changed_fields = []
        if user.user_name != name:
            changed_fields.append("user_name")
        if user.user_email.casefold() != email.casefold():
            changed_fields.append("user_email")
        if user.enrolled_program != enrolled_program:
            changed_fields.append("enrolled_program")
        if user.cohort != cohort:
            changed_fields.append("cohort")

        user.user_name = name
        user.user_email = email
        user.enrolled_program = enrolled_program
        user.cohort = cohort
        self.user_repository.update_user_details(user)
        return {"changed_fields": changed_fields}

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
