from dataclasses import dataclass


@dataclass
class DashboardStats:
    modules: int
    topics: int
    threads: int
    comments: int
    users: int
    moderators: int
    admins: int
