from ..dao.module_repository import ModuleRepository
from ..models import Module, ModuleAssignment, ModeratorOption, UserAccessOption
from ..security_utils.validation import normalize_text
from .users import user_service


class ModuleService:
    def __init__(self, module_repository=None, user_service_dependency=None):
        self.module_repository = module_repository or ModuleRepository()
        self.user_service = user_service_dependency or user_service

    def get_modules(self):
        return self.module_repository.find_all_with_counts()

    def get_module_assignments(self):
        assignments = self.module_repository.find_assignments()
        assigned_ids = {}
        assigned_names = {}
        for assignment in assignments:
            assigned_ids.setdefault(assignment.module_id, []).append(assignment.user_id)
            assigned_names.setdefault(assignment.module_id, []).append(assignment.user_name)
        return assigned_ids, assigned_names

    def get_module_access_assignments(self):
        assignments = self.module_repository.find_access_assignments()
        access_ids = {}
        access_names = {}
        for assignment in assignments:
            access_ids.setdefault(assignment.module_id, []).append(assignment.user_id)
            access_names.setdefault(assignment.module_id, []).append(assignment.user_name)
        return access_ids, access_names

    def get_program_options(self):
        return self.module_repository.find_program_options()

    def get_module_program_assignments(self):
        assignments = self.module_repository.find_program_assignments()
        programs = {}
        for module_id, program_name in assignments:
            programs.setdefault(module_id, []).append(program_name)
        return programs

    def get_module_page_data(self):
        modules = self.get_modules()
        moderator_users = self.user_service.get_moderator_users()
        all_users = self.user_service.get_users()
        assigned_ids, assigned_names = self.get_module_assignments()
        access_ids, access_names = self.get_module_access_assignments()
        program_map = self.get_module_program_assignments()
        program_options = self.get_program_options()

        for module in modules:
            module.assigned_ids = assigned_ids.get(module.module_id, [])
            module.assigned_names = assigned_names.get(module.module_id, [])
            module.access_ids = access_ids.get(module.module_id, [])
            module.access_names = access_names.get(module.module_id, [])
            module.module_programs = program_map.get(module.module_id, [])
            module.moderators = [
                ModeratorOption(
                    user_id=user.user_id,
                    user_name=user.user_name,
                    data_name=user.user_name.lower(),
                    is_assigned=user.user_id in module.assigned_ids,
                )
                for user in moderator_users
            ]
            module.access_users = [
                UserAccessOption(
                    user_id=user.user_id,
                    user_name=user.user_name,
                    data_name=user.user_name.lower(),
                    has_access=user.user_id in module.access_ids,
                    enrolled_program=user.enrolled_program,
                    cohort=user.cohort,
                )
                for user in all_users
            ]

        return modules, moderator_users, program_options

    def _validate_programs(self, program_names):
        cleaned = []
        seen = set()
        for raw in program_names or []:
            program = (raw or "").strip()
            if not program or program in seen:
                continue
            seen.add(program)
            cleaned.append(program)
        if not cleaned:
            raise ValueError("Select at least one programme for the module.")
        valid_programs = set(self.module_repository.find_program_options())
        invalid = [program for program in cleaned if program not in valid_programs]
        if invalid:
            raise ValueError("One or more selected programmes are not recognised.")
        return cleaned

    def create_module(self, name, program_names):
        if not name:
            raise ValueError("Module name is required.")
        name = normalize_text(name, "Module name", 128)
        programs = self._validate_programs(program_names)

        module = Module(
            module_id=0,
            module_code=self._unique_module_code(name),
            module_name=name,
            module_description="",
        )
        module_id = self.module_repository.insert_module(module)
        self.module_repository.replace_programs(module_id, programs)
        return module_id

    def update_module(self, module_id, code, name, description, program_names):
        if module_id <= 0:
            raise ValueError("Invalid module.")
        if not code or not name:
            raise ValueError("Module code and name are required.")
        code = normalize_text(code.upper(), "Module code", 32)
        name = normalize_text(name, "Module name", 128)
        description = normalize_text(description, "Module description", 2048, multiline=True, required=False)
        programs = self._validate_programs(program_names)
        if self.module_repository.module_code_exists(code, exclude_module_id=module_id):
            raise ValueError("Another module already uses that code.")

        module = self.module_repository.find_by_id(module_id)
        if module is None:
            raise ValueError("Module not found.")
        module.module_code = code
        module.module_name = name
        module.module_description = description
        self.module_repository.update_module(module)
        self.module_repository.replace_programs(module_id, programs)
        return module_id

    def update_module_moderators(self, module_id, moderator_ids):
        if module_id <= 0:
            raise ValueError("Invalid module.")
        if self.module_repository.find_by_id(module_id) is None:
            raise ValueError("Module not found.")

        active_moderator_ids = {
            user.user_id
            for user in self.user_service.get_moderator_users()
            if user.account_status == "active"
        }
        invalid_ids = set(moderator_ids) - active_moderator_ids
        if invalid_ids:
            raise ValueError("Only active moderator users can be assigned to moderate modules.")

        assignments = [
            ModuleAssignment(module_id=module_id, user_id=moderator_id, user_name="")
            for moderator_id in moderator_ids
        ]
        return self.module_repository.replace_moderators(module_id, assignments)

    def update_module_access_users(self, module_id, user_ids):
        if module_id <= 0:
            raise ValueError("Invalid module.")
        if self.module_repository.find_by_id(module_id) is None:
            raise ValueError("Module not found.")

        active_user_ids = {
            user.user_id
            for user in self.user_service.get_users()
            if user.account_status == "active"
        }
        invalid_ids = set(user_ids) - active_user_ids
        if invalid_ids:
            raise ValueError("Only active users can be assigned module access.")

        assignments = [
            ModuleAssignment(module_id=module_id, user_id=user_id, user_name="")
            for user_id in user_ids
        ]
        return self.module_repository.replace_access_users(module_id, assignments)

    def delete_module(self, module_id):
        if module_id <= 0:
            raise ValueError("Invalid module.")
        if self.module_repository.find_by_id(module_id) is None:
            raise ValueError("Module not found.")

        thread_ids, comment_ids = self.module_repository.collect_module_delete_graph(module_id)
        return self.module_repository.delete_module_graph(module_id, thread_ids, comment_ids)

    def _unique_module_code(self, name):
        base_code = self._module_code_from_name(name)
        code = base_code
        suffix = 2
        while self.module_repository.module_code_exists(code):
            suffix_text = str(suffix)
            code = f"{base_code[:32 - len(suffix_text)]}{suffix_text}"
            suffix += 1
        return code

    def _module_code_from_name(self, name):
        raw_code = "".join(ch for ch in name.upper().split()[0] if ch.isalnum()) if name.split() else "MOD"
        return (raw_code or "MOD")[:32]


module_service = ModuleService()
