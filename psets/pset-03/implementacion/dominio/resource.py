from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import time
from enum import StrEnum

from dominio.errors import RuleError
from dominio.time_slot import TimeSlot


class ResourceKind(StrEnum):
    COURT = "court"
    ROOM = "room"
    EQUIPMENT = "equipment"



@dataclass(frozen=True)
class CampusHours:
    opens: time
    closes: time

    def allows(self, slot: TimeSlot) -> bool:
        return self.opens <= slot.start.time() and slot.end.time() <= self.closes


def valid_schedule_window(weekday: int, start: time, end: time) -> bool:
    return (
        type(weekday) is int and 0 <= weekday <= 6
        and start.tzinfo is None and end.tzinfo is None and start < end
    )


@dataclass(frozen=True)
class Resource:
    id: str
    campus_id: str
    kind: ResourceKind
    calendar_id: str
    photo: str = ""
    building_map: str = ""
    enabled: bool = True
    schedule: tuple[tuple[int, time, time], ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.kind, ResourceKind):
            raise ValueError("Resource kind must be a ResourceKind")
        if type(self.enabled) is not bool:
            raise ValueError("enabled must be a boolean")
        if any(not valid_schedule_window(*window) for window in self.schedule):
            raise ValueError("Schedules require weekdays 0–6 and ordered local start and end times")

    def search(self, available: Callable[[Resource], bool]) -> tuple[str, ...]:
        return (self.id,) if available(self) else ()



@dataclass(frozen=True)
class ResourceGroup:
    id: str
    children: tuple[Resource | ResourceGroup, ...]

    def search(self, available: Callable[[Resource], bool]) -> tuple[str, ...]:
        return tuple(result for child in self.children for result in child.search(available))



def slot_validation_error(slot: TimeSlot, kind: ResourceKind) -> str | None:
    if any(value.second or value.microsecond for value in (slot.start, slot.end)):
        return "Slots must start and end on a minute boundary"
    if kind == ResourceKind.COURT and (slot.start.minute or slot.end.minute):
        return "Courts require whole-hour slots"
    if kind == ResourceKind.ROOM and (slot.start.minute not in (0, 30) or slot.minutes not in (30, 60, 90)):
        return "Rooms require 30, 60, or 90 minutes starting on a half-hour boundary"
    return None


def validate_slot(slot: TimeSlot, kind: ResourceKind) -> None:
    error = slot_validation_error(slot, kind)
    if error is not None:
        raise RuleError(error, 422)
