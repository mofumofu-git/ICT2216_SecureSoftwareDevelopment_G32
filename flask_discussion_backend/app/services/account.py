from ..dao.user_repository import UserRepository
from ..models import User
from ..security import hash_password, verify_password
from ..security_utils.validation import normalize_email, normalize_text, validate_password


class AccountService:
    def __init__(self, user_repository=None):
        self.user_repository = user_repository or UserRepository()

    def get_user_account(self, user_id):
        return self.user_repository.find_account_by_id(user_id)

    def get_user_contribution_summary(self, user_id):
        summary = self.user_repository.get_contribution_summary(user_id)
        if summary is None:
            return {}
        summary["thread_creation_points"] = int(summary["thread_count"]) * 1
        summary["comment_creation_points"] = int(summary["comment_count"]) * 1
        summary["like_points"] = int(summary["thread_likes"]) + int(summary["comment_likes"])
        summary["best_answer_points"] = int(summary["best_answer_count"]) * 50
        summary["calculated_points"] = (
            summary["thread_creation_points"]
            + summary["comment_creation_points"]
            + summary["like_points"]
            + summary["best_answer_points"]
        )
        return summary

    def update_user_profile(self, user_id, name, email, enrolled_program, cohort):
        user = self.get_user_account(user_id)
        if user is None:
            raise ValueError("Account not found.")
        name = normalize_text(name, "Name", 64)
        email = normalize_email(email)
        enrolled_program = normalize_text(enrolled_program, "Program", 64)
        cohort = normalize_text(cohort, "Cohort", 32)
        user.user_name = name
        user.user_email = email
        user.enrolled_program = enrolled_program
        user.cohort = cohort
        return self.user_repository.update_profile(user)

    def update_user_password(self, user_id, password):
        user = User(user_id=user_id, user_password=hash_password(password))
        return self.user_repository.update_password(user)

    def change_user_password(self, user_id, current_password, new_password, confirm_password):
        if not current_password or not new_password or not confirm_password:
            raise ValueError("Please complete all password fields.")
        account = self.get_user_account(user_id)
        if account is None:
            raise ValueError("Account not found.")
        if not verify_password(account["user_password"], current_password):
            raise ValueError("Current password is incorrect.")
        if new_password != confirm_password:
            raise ValueError("New passwords do not match.")
        validate_password(new_password)
        self.update_user_password(user_id, new_password)
        return self.get_user_account(user_id)


account_service = AccountService()
