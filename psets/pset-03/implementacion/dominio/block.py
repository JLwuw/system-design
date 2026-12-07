from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time

from dominio.time_slot import TimeSlot


@dataclass(frozen=True)
class BlockTemplate:
    start: time
    end: time
    reason: str
    equipment: tuple[str, ...] = ()

    def apply_to(self, resource_id: str, day: date) -> AppliedBlock:
        slot = TimeSlot(datetime.combine(day, self.start), datetime.combine(day, self.end))
        return AppliedBlock(resource_id, slot, self.reason, list(self.equipment))



@dataclass
class AppliedBlock:
    resource_id: str
    slot: TimeSlot
    reason: str
    equipment: list[str]

