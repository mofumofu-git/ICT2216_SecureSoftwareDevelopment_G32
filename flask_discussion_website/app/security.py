from werkzeug.security import check_password_hash, generate_password_hash


def hash_password(password):
    return generate_password_hash(password)


def verify_password(stored_password, submitted_password):
    if not stored_password or not submitted_password:
        return False
    return check_password_hash(stored_password, submitted_password)
