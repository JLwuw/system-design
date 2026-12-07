from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import timedelta
from typing import Self

from dominio.errors import RuleError
from dominio.rules import RULES
from dominio.time_slot import TimeSlot


@dataclass(frozen=True)
class RecurringBooking:
    resource_id: str
    slot: TimeSlot
    weeks: int
    equipment: tuple[str, ...]
    notes: str

    def occurrences(self) -> Iterator[tuple[int, TimeSlot]]:
        for index in range(self.weeks):
            offset = timedelta(weeks=index)
            yield index + 1, TimeSlot(self.slot.start + offset, self.slot.end + offset)



class RecurringReservationBuilder:
    def __init__(self, resource_id: str, slot: TimeSlot, weeks: int) -> None:
        if type(weeks) is not int or not RULES.min_weeks <= weeks <= RULES.max_weeks:
            raise RuleError("A recurring reservation must last 2 to 8 weeks", 422)
        self.resource_id, self.slot, self.weeks = resource_id, slot, weeks
        self.equipment: tuple[str, ...] = ()
        self.notes = ""

    def with_equipment(self, equipment: Iterable[str]) -> Self:
        self.equipment = tuple(dict.fromkeys(equipment))
        return self

    def with_notes(self, notes: str) -> Self:
        self.notes = notes
        return self

    def build(self) -> RecurringBooking:
        return RecurringBooking(self.resource_id, self.slot, self.weeks, self.equipment, self.notes)

