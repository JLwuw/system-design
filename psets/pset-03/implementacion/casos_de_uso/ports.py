from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Generic, Protocol, TypeVar

from dominio.block import BlockTemplate
from dominio.guarantee import Guarantee, Money
from dominio.reservation import ReservationStatus
from dominio.resource import Resource, ResourceGroup
from dominio.resource_calendar import CalendarEvent, ResourceCalendar
from dominio.time_slot import TimeSlot
from dominio.user import StudentStanding, User
from dominio.waitlist import Offer


WaitlistKey = tuple[str, TimeSlot]
CacheKey = tuple[str, TimeSlot]
RequestScope = tuple[str, ...]
Cancellation = tuple[str, ReservationStatus]
AuditEntry = tuple[str, str, datetime, str] | tuple[str, str, datetime, str, str, tuple[str, ...]]
Payload = TypeVar("Payload")


@dataclass(frozen=True)
class Notification:
    campus_id: str
    user_id: str
    text: str
    offer_id: str | None = None


NotificationPayload = Notification | tuple[str, str, str]


@dataclass(frozen=True)
class OperationResult:
    status: int
    body: dict[str, Any]


class LostReply(ConnectionError):
    pass


class PaymentDeclined(ValueError):
    pass


@dataclass
class Message(Generic[Payload]):
    id: str
    payload: Payload
    attempts: int = 0


@dataclass
class State:
    users: dict[str, User] = field(default_factory=dict)
    credentials: dict[str, str] = field(default_factory=dict)
    sessions: dict[str, str] = field(default_factory=dict)
    nodes: dict[str, Resource | ResourceGroup] = field(default_factory=dict)
    parents: dict[str, str] = field(default_factory=dict)
    calendars: dict[str, ResourceCalendar] = field(default_factory=dict)
    reservation_calendars: dict[str, str] = field(default_factory=dict)
    standing: dict[str, StudentStanding] = field(default_factory=dict)
    audit: list[AuditEntry] = field(default_factory=list)
    waitlists: dict[WaitlistKey, list[str]] = field(default_factory=dict)
    offers: dict[str, Offer] = field(default_factory=dict)
    active_offers: dict[WaitlistKey, str] = field(default_factory=dict)
    block_templates: dict[str, BlockTemplate] = field(default_factory=dict)
    events: list[CalendarEvent] = field(default_factory=list)
    notifications: list[Message[NotificationPayload]] = field(default_factory=list)
    dead_letters: list[Message[NotificationPayload]] = field(default_factory=list)
    cancellations: list[Message[Cancellation]] = field(default_factory=list)
    guarantees: dict[str, Guarantee] = field(default_factory=dict)
    idempotency: dict[RequestScope, tuple[str, str, OperationResult | None]] = field(default_factory=dict)
    legacy_operations: dict[RequestScope, RequestScope] = field(default_factory=dict)
    pending: dict[str, tuple[str, str | None]] = field(default_factory=dict)
    sequence: int = 0

    def next_id(self, prefix: str) -> str:
        self.sequence += 1
        return f"{prefix}-{self.sequence}"


class ReservationRepository(Protocol):
    def transaction(self, *, write: bool = True) -> AbstractContextManager[State]: ...
    def read_count(self) -> int: ...
    def count_availability_read(self) -> None: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class Notifier(Protocol):
    def send(self, message_id: str, user_id: str, message: str) -> None: ...


class PaymentGateway(Protocol):
    def charge(self, key: str, amount: Money) -> None: ...
    def charged_amount(self, key: str) -> Money | None: ...
    def refund(self, key: str, charge_key: str, amount: Money) -> None: ...


class AvailabilityCache(Protocol):
    def lookup(self, key: CacheKey, now: datetime) -> tuple[tuple[str, ...] | None, int]: ...
    def put(self, key: CacheKey, now: datetime, result: tuple[str, ...], generation: int) -> None: ...
    def invalidate(self, resource_ids: set[str], slot: TimeSlot | None) -> None: ...
