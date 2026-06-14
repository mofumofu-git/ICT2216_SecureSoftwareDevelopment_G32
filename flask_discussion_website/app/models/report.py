from dataclasses import dataclass

from .base import RecordMixin


@dataclass
class Report(RecordMixin):
    report_id: int = 0
    target_type: str = ""
    target_id: int = 0
    reason: str = ""
    created_at: object = None
    reporter_name: str = ""
    module_id: int = 0
    module_name: str = ""
    topic_id: int = 0
    topic_name: str = ""
    thread_id: int = 0
    thread_title: str = ""
    content_preview: str = ""
    comment_is_deleted: int | bool = 0
    content_created_at: object = None
    is_thread: bool = False
    is_comment: bool = False
    target_label: str = ""
    can_hide_comment: bool = False
    content_text: str = ""
