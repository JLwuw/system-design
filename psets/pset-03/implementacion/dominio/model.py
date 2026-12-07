"""Keep the original domain imports and persisted SQLite class paths available."""

from dominio.block import AppliedBlock, BlockTemplate
from dominio.errors import RuleError
from dominio.guarantee import Currency, Guarantee, GuaranteeStatus, Money
from dominio.recurring_reservation import RecurringBooking, RecurringReservationBuilder
from dominio.reservation import AdminCancellation, CaptainCancellation, CourtPriority, Reservation, ReservationCategory, ReservationFactory, ReservationStatus, StudentCancellation
from dominio.resource import CampusHours, Resource, ResourceGroup, ResourceKind
from dominio.resource_calendar import CalendarEvent, CalendarEventKind, ResourceCalendar
from dominio.rules import RULES, Rules
from dominio.time_slot import TimeSlot
from dominio.user import Role, StudentStanding, User
from dominio.waitlist import Offer, OfferStatus

__all__ = [
    "AdminCancellation",
    "AppliedBlock",
    "BlockTemplate",
    "CalendarEvent",
    "CalendarEventKind",
    "CampusHours",
    "CaptainCancellation",
    "CourtPriority",
    "Currency",
    "Guarantee",
    "GuaranteeStatus",
    "Money",
    "Offer",
    "OfferStatus",
    "RULES",
    "RecurringBooking",
    "RecurringReservationBuilder",
    "Reservation",
    "ReservationCategory",
    "ReservationFactory",
    "ReservationStatus",
    "Resource",
    "ResourceCalendar",
    "ResourceGroup",
    "ResourceKind",
    "Role",
    "RuleError",
    "Rules",
    "StudentCancellation",
    "StudentStanding",
    "TimeSlot",
    "User",
]
