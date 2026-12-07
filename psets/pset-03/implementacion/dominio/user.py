from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from dominio.errors import RuleError
from dominio.rules import RULES


class Role(StrEnum):
    STUDENT = "student"
    CAPTAIN = "captain"
    ADMIN = "admin"



@dataclass(frozen=True)
class User:
    id: str
    role: Role = Role.STUDENT

    def __post_init__(self) -> None:
        if not isinstance(self.role, Role):
            raise ValueError("User role must be a Role")



@dataclass
class StudentStanding:
    no_shows: list[datetime] = field(default_factory=list)
    suspended_until: datetime | None = None

    def record_no_show(self, now: datetime) -> None:
        self.no_shows.append(now)
        monthly_count = sum((item.year, item.month) == (now.year, now.month) for item in self.no_shows)
        if monthly_count == RULES.no_show_limit:
            self.suspended_until = now + RULES.suspension

    def check(self, now: datetime) -> None:
        if self.suspended_until is not None and now < self.suspended_until:
            raise RuleError("Requester is suspended")

