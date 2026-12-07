from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class TimeSlot:
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.start, datetime) or not isinstance(self.end, datetime):
            raise ValueError("A time slot requires two timestamps")
        if self.start >= self.end or self.start.date() != self.end.date():
            raise ValueError("A time slot must have a positive duration within one day")

    @property
    def minutes(self) -> int:
        return (self.end - self.start) // timedelta(minutes=1)

    def overlaps(self, other: TimeSlot) -> bool:
        return self.start < other.end and other.start < self.end
