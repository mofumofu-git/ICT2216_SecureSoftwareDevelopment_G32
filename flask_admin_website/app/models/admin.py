from dataclasses import dataclass


@dataclass
class Admin:
    admin_id: int
    admin_email: str
    admin_password: str
    admin_name: str
