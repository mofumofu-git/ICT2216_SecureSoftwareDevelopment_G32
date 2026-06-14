from dataclasses import dataclass

from .base import RecordMixin


@dataclass
class Thread(RecordMixin):
    id: int = 0
    title: str = ""
    body: str = ""
    topic_id: int = 0
    topic_name: str = ""
    module_id: int = 0
    module_name: str = ""
    author_id: int = 0
    author: str = ""
    author_is_moderator: int | bool = 0
    author_program: str = ""
    author_cohort: str = ""
    created_at: object = None
    likes_count: int = 0
    dislikes_count: int = 0
    reply_count: int = 0
    is_reported: int | bool = 0
    user_vote: int = 0
    user_has_reported: int | bool = 0
    body_preview: str = ""
    author_initial: str = ""
