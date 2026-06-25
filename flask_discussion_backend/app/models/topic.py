from dataclasses import dataclass

from .base import RecordMixin


@dataclass
class Topic(RecordMixin):
    id: int = 0
    name: str = ""
    module_id: int = 0
    module_name: str = ""
    user_id: int = 0
    author: str = ""
    created_at: object = None
    thread_count: int = 0
    reply_count: int = 0
