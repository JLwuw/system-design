from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from enum import StrEnum

from dominio.block import AppliedBlock
from dominio.errors import RuleError
from dominio.reservation import Reservation, ReservationCategory, ReservationStatus
from dominio.time_slot import TimeSlot


class CalendarEventKind(StrEnum):
    OCCUPIED = "occupied"
    RELEASED = "released"



@dataclass(frozen=True)
class CalendarEvent:
    resource_id: str
    slot: TimeSlot
    kind: CalendarEventKind

    def __post_init__(self) -> None:
        if not isinstance(self.kind, CalendarEventKind):
            raise ValueError("Calendar event kind must be a CalendarEventKind")



class ResourceCalendar:
    def __init__(self, coverage: Mapping[str, Iterable[str]]) -> None:
        self._coverage = {key: frozenset(parts) for key, parts in coverage.items()}
        self._reservations: dict[str, Reservation] = {}
        self._blocks: list[tuple[str, TimeSlot]] = []

    def reservations(self) -> tuple[Reservation, ...]:
        return tuple(self._reservations.values())

    def related(self, resource_id: str) -> tuple[str, ...]:
        return tuple(key for key in self._coverage if self._shares_space(key, resource_id))

    def parts(self, resource_id: str) -> frozenset[str]:
        return self._coverage[resource_id]

    def reservation(self, reservation_id: str) -> Reservation:
        return self._reservations[reservation_id]

    def _shares_space(self, first: str, second: str) -> bool:
        return bool(self._coverage[first] & self._coverage[second])

    def conflicts(self, resource_id: str, slot: TimeSlot) -> tuple[Reservation, ...]:
        return tuple(
            item for item in self._reservations.values()
            if item.status in (ReservationStatus.CONFIRMED, ReservationStatus.PENDING) and item.slot.overlaps(slot)
            and self._shares_space(resource_id, item.resource_id)
        )

    def available(self, resource_id: str, slot: TimeSlot) -> bool:
        return not self.conflicts(resource_id, slot) and not any(
            self._shares_space(resource_id, target) and slot.overlaps(blocked_slot)
            for target, blocked_slot in self._blocks
        )

    def reserve(self, reservation: Reservation) -> CalendarEvent | None:
        if reservation.id in self._reservations:
            raise RuleError("Reservation ID already exists")
        if not self.available(reservation.resource_id, reservation.slot):
            raise RuleError("Slot occupied")
        count = sum(
            item.user_id == reservation.user_id and item.resource_id == reservation.resource_id
            and item.slot.start.date() == reservation.slot.start.date()
            and item.category is ReservationCategory.STUDENT
            and item.status in (ReservationStatus.CONFIRMED, ReservationStatus.COMPLETED, ReservationStatus.PENDING)
            for item in self._reservations.values()
        )
        if reservation.category is ReservationCategory.STUDENT and count >= 2:
            raise RuleError("Daily limit of two reservations reached")
        self._reservations[reservation.id] = reservation
        if reservation.status == ReservationStatus.CONFIRMED:
            return CalendarEvent(reservation.resource_id, reservation.slot, CalendarEventKind.OCCUPIED)
        return None

    def confirm(self, reservation_id: str) -> CalendarEvent:
        item = self._reservations[reservation_id]
        if item.status != ReservationStatus.PENDING:
            raise RuleError("Only a pending reservation can be confirmed")
        self._reservations[item.id] = replace(item, status=ReservationStatus.CONFIRMED)
        return CalendarEvent(item.resource_id, item.slot, CalendarEventKind.OCCUPIED)

    def abandon_pending(self, reservation_id: str) -> None:
        if self._reservations[reservation_id].status != ReservationStatus.PENDING:
            raise RuleError("Only a pending reservation can be abandoned")
        del self._reservations[reservation_id]

    def close(self, reservation_id: str, outcome: ReservationStatus) -> CalendarEvent:
        item = self._reservations[reservation_id]
        self._reservations[item.id] = item.with_outcome(outcome)
        return CalendarEvent(item.resource_id, item.slot, CalendarEventKind.RELEASED)

    def block(self, block: AppliedBlock) -> CalendarEvent:
        if self.conflicts(block.resource_id, block.slot):
            raise RuleError("Resolve conflicting bookings before applying the block")
        self._blocks.append((block.resource_id, block.slot))
        return CalendarEvent(block.resource_id, block.slot, CalendarEventKind.OCCUPIED)

