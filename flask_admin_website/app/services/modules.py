from ..dao import module_repository
from ..models import Module, ModuleAssignment, ModeratorOption
from .users import get_moderator_users


def get_modules():
    return module_repository.find_all_with_counts()


def get_module_assignments():
    assignments = module_repository.find_assignments()
    assigned_ids = {}
    assigned_names = {}
    for assignment in assignments:
        assigned_ids.setdefault(assignment.module_id, []).append(assignment.user_id)
        assigned_names.setdefault(assignment.module_id, []).append(assignment.user_name)
    return assigned_ids, assigned_names


def get_module_page_data():
    modules = get_modules()
    moderator_users = get_moderator_users()
    assigned_ids, assigned_names = get_module_assignments()

    for module in modules:
        module.assigned_ids = assigned_ids.get(module.module_id, [])
        module.assigned_names = assigned_names.get(module.module_id, [])
        module.moderators = [
            ModeratorOption(
                user_id=user.user_id,
                user_name=user.user_name,
                data_name=user.user_name.lower(),
                is_assigned=user.user_id in module.assigned_ids,
            )
            for user in moderator_users
        ]

    return modules, moderator_users


def create_module(name):
    if not name:
        raise ValueError("Module name is required.")

    module = Module(
        module_id=0,
        module_code=_unique_module_code(name),
        module_name=name,
        module_description="",
    )
    return module_repository.insert_module(module)


def update_module_moderators(module_id, moderator_ids):
    if module_id <= 0:
        raise ValueError("Invalid module.")

    assignments = [
        ModuleAssignment(module_id=module_id, user_id=moderator_id, user_name="")
        for moderator_id in moderator_ids
    ]
    return module_repository.replace_moderators(module_id, assignments)


def delete_module(module_id):
    if module_id <= 0:
        raise ValueError("Invalid module.")

    thread_ids, comment_ids = module_repository.collect_module_delete_graph(module_id)
    return module_repository.delete_module_graph(module_id, thread_ids, comment_ids)


def _unique_module_code(name):
    base_code = _module_code_from_name(name)
    code = base_code
    suffix = 2
    while module_repository.module_code_exists(code):
        suffix_text = str(suffix)
        code = f"{base_code[:32 - len(suffix_text)]}{suffix_text}"
        suffix += 1
    return code


def _module_code_from_name(name):
    raw_code = "".join(ch for ch in name.upper().split()[0] if ch.isalnum()) if name.split() else "MOD"
    return (raw_code or "MOD")[:32]
