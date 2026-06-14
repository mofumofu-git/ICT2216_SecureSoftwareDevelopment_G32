from dataclasses import dataclass, field

from .base import RecordMixin


@dataclass
class Comment(RecordMixin):
    id: int = 0
    thread_id: int = 0
    thread_title: str = ""
    user_id: int = 0
    topic_id: int = 0
    topic_name: str = ""
    module_id: int = 0
    module_name: str = ""
    reply_comment_id: int | None = None
    body: str = ""
    created_at: object = None
    is_deleted: int | bool = 0
    likes_count: int = 0
    dislikes_count: int = 0
    is_best_answer: int | bool = 0
    author: str = ""
    is_moderator: int | bool = 0
    enrolled_program: str = ""
    cohort: str = ""
    user_vote: int = 0
    user_has_reported: int | bool = 0
    children: list = field(default_factory=list)
    author_initial: str = ""
    comment_class: str = "comment"
    avatar_class: str = "thread-avatar"
    author_class: str = "comment-author"
    body_class: str = "comment-body"
    status_label: str = ""


@dataclass
class CommentContext(RecordMixin):
    comment_id: int = 0
    thread_id: int = 0
    user_id: int = 0
    is_deleted: int | bool = 0
    module_id: int = 0


@dataclass
class BestAnswer(RecordMixin):
    thread_id: int = 0
    comment_id: int = 0
    comment_author_id: int = 0
