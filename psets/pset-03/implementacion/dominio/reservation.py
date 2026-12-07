from __future__ import annotations

from collections.abc import Mapping, Sized
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from typing import ClassVar

from dominio.errors import RuleError
from dominio.resource import ResourceKind
from dominio.rules import RULES
from dominio.time_slot import TimeSlot
from dominio.user import Role, User


class ReservationCategory(StrEnum):
    STUDENT = "student"
    TEAM = "team"



class ReservationStatus(StrEnum):
    CONFIRMED = "confirmed"
    PENDING = "pending"
    COMPLETED = "completed"
    ON_TIME = "on_time"
    ADMINISTRATIVE = "administrative"
    NO_SHOW = "no_show"



@dataclass(frozen=True)
class Reservation:
    id: str
    user_id: str
    resource_id: str
    slot: TimeSlot
    category: ReservationCategory
    requested_at: datetime
    status: ReservationStatus = ReservationStatus.CONFIRMED
    notes: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.category, ReservationCategory) or not isinstance(self.status, ReservationStatus):
            raise ValueError("Reservation category and status must use their enum types")

    def with_outcome(self, outcome: ReservationStatus) -> Reservation:
        if self.status != ReservationStatus.CONFIRMED:
            raise RuleError("Only confirmed reservations can change status")
        return replace(self, status=outcome)



class StudentCancellation:
    def outcome(self, slot: TimeSlot, now: datetime) -> ReservationStatus:
        return ReservationStatus.NO_SHOW if slot.start - now < RULES.student_notice else ReservationStatus.ON_TIME



class CaptainCancellation:
    def outcome(self, slot: TimeSlot, now: datetime) -> ReservationStatus:
        return ReservationStatus.NO_SHOW if slot.start - now < RULES.captain_notice else ReservationStatus.ON_TIME



class AdminCancellation:
    def outcome(self, slot: TimeSlot, now: datetime) -> ReservationStatus:
        return ReservationStatus.ADMINISTRATIVE



class ReservationFactory:
    policies: ClassVar[Mapping[ReservationCategory, StudentCancellation | CaptainCancellation]] = {
        ReservationCategory.STUDENT: StudentCancellation(), ReservationCategory.TEAM: CaptainCancellation(),
    }

    @classmethod
    def create(
        cls, reservation_id: str, user: User, resource_id: str, slot: TimeSlot, now: datetime,
        category: ReservationCategory, notes: str = "",
    ) -> Reservation:
        return Reservation(reservation_id, user.id, resource_id, slot, category, now, notes=notes)


def booking_category(
    user: User, kind: ResourceKind, requested: ReservationCategory | None,
) -> ReservationCategory:
    if requested is ReservationCategory.TEAM and user.role is not Role.CAPTAIN:
        raise RuleError("Only team captains can make official team bookings", 403)
    if requested is ReservationCategory.TEAM and kind is not ResourceKind.COURT:
        raise RuleError("Direct team bookings require a court", 422)
    if requested is not None:
        return requested
    if user.role is Role.CAPTAIN and kind is ResourceKind.COURT:
        return ReservationCategory.TEAM
    return ReservationCategory.STUDENT



class CourtPriority:
    def rank(
        self, category: ReservationCategory, requested_at: datetime, no_shows: Sized, recent: int, sequence: int,
    ) -> tuple[bool, int, int, int]:
        official_priority = category is ReservationCategory.TEAM and requested_at.time() < RULES.priority_cutoff
        return (not official_priority, len(no_shows), recent, sequence)

