from ..dao import admin_repository


def authenticate_admin(email, password):
    if not email or not password:
        raise ValueError("Please enter your email and password.")

    admin = admin_repository.find_by_email(email)
    if admin is None or admin.admin_password != password:
        raise ValueError("Invalid email or password.")

    return admin
