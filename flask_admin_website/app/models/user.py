from dataclasses import dataclass


@dataclass
class User:
    user_id: int
    user_name: str
    user_email: str = ""
    user_password_hash: str = ""
    is_moderator: bool = False
    account_status: str = "active"
    enrolled_program: str = ""
    cohort: str = ""
