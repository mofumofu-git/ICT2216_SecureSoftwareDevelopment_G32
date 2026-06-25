ROLE_STUDENT = "student"
ROLE_MODERATOR = "moderator"
ROLE_ADMINISTRATOR = "administrator"


def normalize_principal_id(value):
    try:
        normalized = int(value)
    except (TypeError, ValueError):
        return None
    return normalized if normalized > 0 else None


def discussion_role_for_user(user):
    return ROLE_MODERATOR if bool(user.get("is_moderator", False)) else ROLE_STUDENT


def is_discussion_role(role):
    return role in {ROLE_STUDENT, ROLE_MODERATOR}


def can_access_module(module_service, module_id, user_id):
    normalized_user_id = normalize_principal_id(user_id)
    normalized_module_id = normalize_principal_id(module_id)
    if normalized_user_id is None or normalized_module_id is None:
        return False
    return module_service.user_has_module_access(normalized_module_id, normalized_user_id)


def can_moderate_module(module_service, module_id, user_id):
    normalized_user_id = normalize_principal_id(user_id)
    normalized_module_id = normalize_principal_id(module_id)
    if normalized_user_id is None or normalized_module_id is None:
        return False
    return (
        module_service.user_has_module_access(normalized_module_id, normalized_user_id)
        and module_service.is_module_moderator(normalized_module_id, normalized_user_id)
    )


def owns_record(record, user_id, owner_field):
    normalized_user_id = normalize_principal_id(user_id)
    if normalized_user_id is None or record is None:
        return False
    try:
        owner_id = int(record[owner_field])
    except (KeyError, TypeError, ValueError):
        return False
    return owner_id == normalized_user_id


def can_manage_owned_content(module_service, record, user_id, owner_field, module_field="module_id"):
    if record is None:
        return False
    try:
        module_id = int(record[module_field])
    except (KeyError, TypeError, ValueError):
        return False
    return can_access_module(module_service, module_id, user_id) and owns_record(record, user_id, owner_field)


def can_delete_content(module_service, record, user_id, owner_field, module_field="module_id"):
    if record is None:
        return False
    try:
        module_id = int(record[module_field])
    except (KeyError, TypeError, ValueError):
        return False
    return can_manage_owned_content(
        module_service,
        record,
        user_id,
        owner_field,
        module_field=module_field,
    ) or can_moderate_module(module_service, module_id, user_id)
