from dataclasses import dataclass

from .base import RecordMixin


@dataclass
class Module(RecordMixin):
    id: int = 0
    module_code: str = ""
    module_name: str = ""
    name: str = ""
    module_description: str | None = None
    module_programs: str | None = None
    moderator_names: str | None = None
    topic_count: int = 0
    thread_count: int = 0
    moderator_label: str = ""
