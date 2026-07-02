from dataclasses import dataclass

from .base import RecordMixin


@dataclass
class User(RecordMixin):
    user_id: int = 0
    user_email: str = ""
    user_password: str = ""
    user_name: str = ""
    is_moderator: int | bool = 0
    points_count: int = 0
    enrolled_program: str = ""
    cohort: str = ""
    account_status: str = "active"


@dataclass
class ContributionSummary(RecordMixin):
    thread_count: int = 0
    comment_count: int = 0
    thread_likes: int = 0
    comment_likes: int = 0
    best_answer_count: int = 0
    thread_creation_points: int = 0
    comment_creation_points: int = 0
    like_points: int = 0
    best_answer_points: int = 0
    calculated_points: int = 0


@dataclass
class UserSessionStatus(RecordMixin):
    points_count: int = 0
    account_status: str = "active"
    is_moderator: int | bool = 0


@dataclass
class PasswordResetToken(RecordMixin):
    token_id: int = 0
    user_id: int = 0
    seconds_remaining: int = 0
