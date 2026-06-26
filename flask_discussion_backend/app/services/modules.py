from ..dao.module_repository import ModuleRepository
from ..security_utils.validation import normalize_search_query


class ModuleService:
    def __init__(self, module_repository=None):
        self.module_repository = module_repository or ModuleRepository()

    def get_modules(self, search=None, user_id=None):
        search = normalize_search_query(search) if search is not None else None
        modules = self.module_repository.find_all(search, user_id)
        for module in modules:
            module["moderator_label"] = (
                f"Moderators: {module['moderator_names']}"
                if module["moderator_names"]
                else "No moderators assigned."
            )
        return modules

    def get_module(self, module_id):
        return self.module_repository.find_by_id(module_id)

    def is_module_moderator(self, module_id, user_id):
        return self.module_repository.is_module_moderator(module_id, user_id)

    def user_has_module_access(self, module_id, user_id):
        return self.module_repository.user_has_module_access(module_id, user_id)


module_service = ModuleService()
