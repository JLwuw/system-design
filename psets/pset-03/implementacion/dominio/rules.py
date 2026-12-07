from dataclasses import dataclass
from datetime import time, timedelta


@dataclass(frozen=True)
class Rules:
    priority_cutoff: time = time(18)
    student_notice: timedelta = timedelta(hours=2)
    captain_notice: timedelta = timedelta(hours=24)
    no_show_limit: int = 3
    suspension: timedelta = timedelta(days=7)
    min_weeks: int = 2
    max_weeks: int = 8



RULES = Rules()

