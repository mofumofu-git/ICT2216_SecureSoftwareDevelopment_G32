from ..dao import user_repository
from ..models import User


def get_users_by_role(is_moderator):
    return user_repository.find_by_role(is_moderator)


def get_moderator_users():
    return user_repository.find_moderators()


def user_email_exists(email):
    return user_repository.email_exists(email)


def create_user(name, email, password, is_moderator):
    if not name or not email or not password:
        raise ValueError("All fields are required.")
    if len(email) > 120:
        raise ValueError("Email must be 120 characters or fewer.")
    if "@" not in email:
        raise ValueError("Please enter a valid email address.")
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")

    user = User(
        user_id=0,
        user_name=name,
        user_email=email,
        user_password_hash=password,
        is_moderator=is_moderator,
        account_status="active",
    )
    return user_repository.insert_user(user)


def delete_user(user_id):
    if user_id <= 0:
        raise ValueError("Invalid user.")

    thread_ids, comment_ids, own_comment_ids = user_repository.collect_user_delete_graph(user_id)
    return user_repository.delete_user_graph(user_id, thread_ids, comment_ids, own_comment_ids)
