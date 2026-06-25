from dataclasses import dataclass, field


@dataclass
class ModeratorOption:
    user_id: int
    user_name: str
    data_name: str
    is_assigned: bool = False


@dataclass
class UserAccessOption:
    user_id: int
    user_name: str
    data_name: str
    has_access: bool = False
    enrolled_program: str = ""
    cohort: str = ""


@dataclass
class ModuleAssignment:
    module_id: int
    user_id: int
    user_name: str


@dataclass
class Module:
    module_id: int
    module_code: str
    module_name: str
    module_description: str | None = None
    module_programs: list[str] = field(default_factory=list)
    topic_count: int = 0
    thread_count: int = 0
    assigned_ids: list[int] = field(default_factory=list)
    assigned_names: list[str] = field(default_factory=list)
    moderators: list[ModeratorOption] = field(default_factory=list)
    access_ids: list[int] = field(default_factory=list)
    access_names: list[str] = field(default_factory=list)
    access_users: list[UserAccessOption] = field(default_factory=list)

    @property
    def has_assigned_moderators(self):
        return bool(self.assigned_names)

    @property
    def has_access_users(self):
        return bool(self.access_names)
