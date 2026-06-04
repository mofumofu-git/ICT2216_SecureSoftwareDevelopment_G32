from ..dao import admin_repository


def get_admin_account(admin_id):
    return admin_repository.find_by_id(admin_id)


def update_admin_profile_details(admin_id, name, email):
    if not name or not email:
        raise ValueError("Name and email are required.")
    if len(name) > 64:
        raise ValueError("Name must be 64 characters or fewer.")
    if len(email) > 64:
        raise ValueError("Email must be 64 characters or fewer.")
    if "@" not in email:
        raise ValueError("Please enter a valid email address.")
    if admin_repository.name_exists_for_other_admin(name, admin_id):
        raise ValueError("Another admin already uses that name.")
    if admin_repository.email_exists_for_other_admin(email, admin_id):
        raise ValueError("Another admin already uses that email.")

    admin = get_admin_account(admin_id)
    if admin is None:
        raise ValueError("Admin account not found.")

    admin.admin_name = name
    admin.admin_email = email
    admin_repository.update_profile(admin)
    return admin


def change_admin_password(admin_id, current_password, new_password, confirm_password):
    if not current_password or not new_password or not confirm_password:
        raise ValueError("Please complete all password fields.")

    admin = get_admin_account(admin_id)
    if admin is None:
        raise ValueError("Admin account not found.")
    if current_password != admin.admin_password:
        raise ValueError("Current password is incorrect.")
    if len(new_password) > 64:
        raise ValueError("Password must be 64 characters or fewer.")
    if new_password != confirm_password:
        raise ValueError("New passwords do not match.")

    admin.admin_password = new_password
    admin_repository.update_password(admin)
    return admin
