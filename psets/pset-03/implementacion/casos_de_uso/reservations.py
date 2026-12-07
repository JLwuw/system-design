from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from typing import TypedDict

from casos_de_uso.calendar_events import CalendarChange, CalendarEventDispatcher
from casos_de_uso.notifications import notify
from casos_de_uso.payments import Payments
from casos_de_uso.ports import (
    AvailabilityCache, Clock, Message, OperationResult, PaymentDeclined, ReservationRepository, State,
)
from casos_de_uso.waitlist import Waitlist
from dominio.block import BlockTemplate
from dominio.errors import RuleError
from dominio.guarantee import Money
from dominio.recurring_reservation import RecurringReservationBuilder
from dominio.reservation import (
    AdminCancellation, CourtPriority, Reservation, ReservationCategory, ReservationFactory,
    ReservationStatus, booking_category,
)
from dominio.resource import (
    CampusHours, Resource, ResourceGroup, ResourceKind, slot_validation_error, valid_schedule_window, validate_slot,
)
from dominio.resource_calendar import CalendarEvent, CalendarEventKind, ResourceCalendar
from dominio.time_slot import TimeSlot
from dominio.user import Role, StudentStanding, User
from dominio.waitlist import OfferStatus


class CourtChanges(TypedDict, total=False):
    parent_id: str
    campus_id: str
    enabled: bool
    schedule: tuple[tuple[int, time, time], ...]
    photo: str
    building_map: str


def require_admin(user: User) -> None:
    if user.role != Role.ADMIN:
        raise RuleError("Administrator required", 403)


def require_booker(user: User) -> None:
    if user.role not in (Role.STUDENT, Role.CAPTAIN):
        raise RuleError("Only students and team captains can book or join a waitlist", 403)


class Reservations:
    def __init__(
        self, repository: ReservationRepository, clock: Clock, cache: AvailabilityCache,
        hours: Mapping[str, CampusHours], payments: Payments,
    ) -> None:
        self.repository = repository
        self.clock = clock
        self.cache = cache
        self.hours = hours
        self.payments = payments
        self.waitlist = Waitlist(self.available)
        self.calendar_events = CalendarEventDispatcher()
        for kind in (CalendarEventKind.OCCUPIED, CalendarEventKind.RELEASED):
            self.calendar_events.subscribe(kind, self.waitlist.on_calendar_event)
            self.calendar_events.subscribe(kind, self.invalidate_availability)
        self.priority = CourtPriority()

    @staticmethod
    def resource(state: State, resource_id: str) -> Resource:
        node = state.nodes.get(resource_id)
        if not isinstance(node, Resource):
            raise RuleError("Resource not found", 404)
        return node

    @staticmethod
    def calendar(state: State, resource: Resource) -> ResourceCalendar:
        return state.calendars[resource.calendar_id]

    def schedule_allows(self, resource: Resource, slot: TimeSlot) -> bool:
        return (
            resource.enabled and self.hours[resource.campus_id].allows(slot)
            and (not resource.schedule or any(
                weekday == slot.start.weekday() and valid_schedule_window(weekday, start, end)
                and start <= slot.start.time() and slot.end.time() <= end
                for weekday, start, end in resource.schedule
            ))
        )

    def booking_schedule_allows(self, state: State, resource: Resource, slot: TimeSlot) -> bool:
        return self.schedule_allows(resource, slot) and all(
            self.schedule_allows(self.resource(state, part_id), slot)
            for part_id in self.calendar(state, resource).parts(resource.id)
            if part_id != resource.id
        )

    def available(self, state: State, resource: Resource, slot: TimeSlot) -> bool:
        return self.booking_schedule_allows(state, resource, slot) and self.calendar(state, resource).available(
            resource.id, slot,
        )

    def search(self, node_id: str, slot: TimeSlot) -> tuple[str, ...]:
        now = self.clock.now()
        key = (node_id, slot)
        cached, generation = self.cache.lookup(key, now)
        if cached is not None and slot.start > now:
            return cached
        with self.repository.transaction(write=False) as state:
            if node_id not in state.nodes:
                raise RuleError("Search scope not found", 404)
            if slot.start <= now:
                return ()
            self.repository.count_availability_read()
            result = state.nodes[node_id].search(
                lambda resource: slot_validation_error(slot, resource.kind) is None
                and self.available(state, resource, slot)
            )
        self.cache.put(key, now, result, generation)
        return result

    @staticmethod
    def publish(state: State, event: CalendarEvent) -> None:
        state.events.append(event)

    def invalidation_scopes(self, state: State, resource_id: str) -> tuple[tuple[str, ...], set[str]]:
        resource = self.resource(state, resource_id)
        related = self.calendar(state, resource).related(resource.id)
        ancestors = set(related)
        for resource_id in related:
            while resource_id in state.parents:
                resource_id = state.parents[resource_id]
                ancestors.add(resource_id)
        return related, ancestors

    def dispatch(self) -> None:
        with self.repository.transaction() as state:
            now = self.clock.now()
            for reservation_id, offer_id in tuple(state.pending.values()):
                calendar = state.calendars[state.reservation_calendars[reservation_id]]
                item = calendar.reservation(reservation_id)
                if now >= self.hold_deadline(state, item, offer_id):
                    self.release_hold(state, item, "Payment hold expired")
            for event in state.events:
                related, ancestors = self.invalidation_scopes(state, event.resource_id)
                self.calendar_events.dispatch(state, CalendarChange(event, related, frozenset(ancestors), now))
            state.events.clear()
            self.waitlist.expire(state, now)

    def invalidate_availability(self, _state: State, change: CalendarChange) -> None:
        self.cache.invalidate(set(change.affected_scopes), change.event.slot)

    @staticmethod
    def hold_deadline(state: State, item: Reservation, offer_id: str | None) -> datetime:
        deadline = min(item.slot.start, item.requested_at + timedelta(minutes=15))
        return min(deadline, state.offers[offer_id].expires_at) if offer_id is not None else deadline

    def release_hold(self, state: State, item: Reservation, reason: str) -> OperationResult:
        calendar = state.calendars[state.reservation_calendars.pop(item.id)]
        calendar.abandon_pending(item.id)
        operation_id = next(key for key, (reservation_id, _) in state.pending.items() if reservation_id == item.id)
        del state.pending[operation_id]
        result = OperationResult(409, {"error": reason})
        for scope, (fingerprint, key, _) in state.idempotency.items():
            if key == operation_id:
                state.idempotency[scope] = (fingerprint, key, result)
                break
        state.cancellations.append(Message(state.next_id("outcome"), (item.id, ReservationStatus.ADMINISTRATIVE)))
        self.publish(state, CalendarEvent(item.resource_id, item.slot, CalendarEventKind.RELEASED))
        return result

    @staticmethod
    def standing(state: State, user: User) -> StudentStanding:
        return state.standing.setdefault(user.id, StudentStanding())

    def ranks(
        self, requests: Sequence[tuple[str, ReservationCategory, datetime]],
    ) -> list[tuple[bool, int, int, int]]:
        with self.repository.transaction(write=False) as state:
            now = self.clock.now()
            recent = Counter(
                item.user_id for calendar in state.calendars.values() for item in calendar.reservations()
                if item.requested_at >= now - timedelta(days=30) and item.status != ReservationStatus.PENDING
            )
            return [
                self.priority.rank(category, requested_at, state.standing.get(user_id, StudentStanding()).no_shows,
                                   recent[user_id], sequence)
                for sequence, (user_id, category, requested_at) in enumerate(requests)
            ]

    def create_in(
        self, state: State, user: User, resource_id: str, slot: TimeSlot, now: datetime,
        category: ReservationCategory, status: ReservationStatus = ReservationStatus.CONFIRMED, notes: str = "",
    ) -> Reservation:
        require_booker(user)
        self.standing(state, user).check(now)
        resource = self.resource(state, resource_id)
        validate_slot(slot, resource.kind)
        if slot.start <= now:
            raise RuleError("The slot must start in the future", 422)
        if not self.available(state, resource, slot):
            raise RuleError("Slot occupied or outside the resource schedule")
        item = ReservationFactory.create(state.next_id("reservation"), user, resource.id, slot, now, category, notes)
        item = replace(item, status=status)
        event = self.calendar(state, resource).reserve(item)
        state.reservation_calendars[item.id] = resource.calendar_id
        if event is not None:
            self.record_confirmed(state, item, resource, event)
        return item

    def record_confirmed(self, state: State, item: Reservation, resource: Resource, event: CalendarEvent) -> None:
        state.audit.append(("reservation_created", item.user_id, self.clock.now(), item.id))
        notify(state, resource.campus_id, item.user_id, f"Reservation {item.id} confirmed")
        self.publish(state, event)

    def book(
        self, user: User, resource_id: str | None, slot: TimeSlot | None, operation_id: str,
        offer_id: str | None, replay: Callable[[State], OperationResult | None],
        serialize: Callable[[State, Reservation | None], OperationResult],
        requested_category: ReservationCategory | None = None,
    ) -> OperationResult:
        self.dispatch()
        held_slot = None
        with self.repository.transaction() as state:
            if (saved := replay(state)) is not None:
                return saved
            pending = state.pending.get(operation_id)
            if pending is None:
                if offer_id is not None:
                    offer = state.offers.get(offer_id)
                    if offer is None or offer.user_id != user.id:
                        raise RuleError("Offer not found", 404)
                    if offer.status != OfferStatus.OFFERED:
                        raise RuleError("Offer is no longer active")
                    resource_id, slot = offer.resource_id, offer.slot
                    if self.clock.now() >= min(offer.expires_at, slot.start):
                        raise RuleError("Offer has expired")
                assert resource_id is not None and slot is not None
                resource = self.resource(state, resource_id)
                category = booking_category(user, resource.kind, requested_category)
                needs_payment = category is ReservationCategory.STUDENT and resource.kind is ResourceKind.COURT
                item = self.create_in(
                    state, user, resource_id, slot, self.clock.now(), category,
                    ReservationStatus.PENDING if needs_payment else ReservationStatus.CONFIRMED,
                )
                if not needs_payment:
                    if offer_id is not None:
                        self.waitlist.close(state, state.offers[offer_id], OfferStatus.ACCEPTED)
                    result = serialize(state, item)
                else:
                    state.pending[operation_id] = (item.id, offer_id)
                    _, scopes = self.invalidation_scopes(state, item.resource_id)
                    held_slot = (scopes, item.slot)
                    result = None
            else:
                result = None

        if held_slot is not None:
            self.cache.invalidate(*held_slot)
        declined_slot = None
        if result is None:
            with self.repository.transaction() as state:
                if (saved := replay(state)) is not None:
                    return saved
                item_id, accepted_offer = state.pending[operation_id]
                calendar = state.calendars[state.reservation_calendars[item_id]]
                item = calendar.reservation(item_id)
                resource = self.resource(state, item.resource_id)
                deadline = self.hold_deadline(state, item, accepted_offer)
                if self.clock.now() >= deadline:
                    result = self.release_hold(state, item, "Payment hold expired")
                elif not self.booking_schedule_allows(state, resource, item.slot):
                    result = self.release_hold(state, item, "Resource schedule changed during payment")
                else:
                    try:
                        self.payments.charge(state, item.id, Money(500))
                    except PaymentDeclined:
                        calendar.abandon_pending(item.id)
                        del state.reservation_calendars[item.id]
                        related, scopes = self.invalidation_scopes(state, item.resource_id)
                        declined_slot = (scopes, item.slot)
                        for key in tuple(state.waitlists):
                            if key[0] in related and key[1].overlaps(item.slot):
                                self.waitlist.advance(state, key, self.clock.now())
                        result = serialize(state, None)
                        del state.pending[operation_id]
                    else:
                        if self.clock.now() >= deadline:
                            result = self.release_hold(state, item, "Payment hold expired")
                        else:
                            event = calendar.confirm(item.id)
                            item = replace(item, status=ReservationStatus.CONFIRMED)
                            if accepted_offer is not None:
                                self.waitlist.close(state, state.offers[accepted_offer], OfferStatus.ACCEPTED)
                            self.record_confirmed(state, item, resource, event)
                            result = serialize(state, item)
                            del state.pending[operation_id]
        if declined_slot is not None:
            self.cache.invalidate(*declined_slot)
        self.dispatch()
        return result

    def recurring(
        self, user: User, resource_id: str, slot: TimeSlot, weeks: int, equipment: Iterable[str], notes: str,
    ) -> tuple[tuple[Reservation, ...], list[int]]:
        if user.role != Role.CAPTAIN:
            raise RuleError("Team captain required", 403)
        request = RecurringReservationBuilder(resource_id, slot, weeks).with_equipment(equipment).with_notes(notes).build()
        with self.repository.transaction() as state:
            court = self.resource(state, resource_id)
            if court.kind != ResourceKind.COURT:
                raise RuleError("Recurring team bookings require a court", 422)
            targets = (court,) + tuple(self.resource(state, key) for key in request.equipment)
            if any(target.kind != ResourceKind.EQUIPMENT or target.campus_id != court.campus_id for target in targets[1:]):
                raise RuleError("Borrowed equipment must belong to the court campus", 422)
            now = self.clock.now()
            self.standing(state, user).check(now)
            occurrences = tuple(request.occurrences())
            conflicts = [
                week for week, occurrence in occurrences
                if occurrence.start <= now or any(not self.available(state, target, occurrence) for target in targets)
            ]
            if conflicts:
                return (), conflicts
            reservations = tuple(
                self.create_in(state, user, target.id, occurrence, now, ReservationCategory.TEAM, notes=request.notes)
                for _, occurrence in occurrences for target in targets
            )
        self.dispatch()
        return reservations, []

    def read(self, state: State, user: User, reservation_id: str) -> Reservation:
        calendar_id = state.reservation_calendars.get(reservation_id)
        if calendar_id is None:
            raise RuleError("Reservation not found", 404)
        item = state.calendars[calendar_id].reservation(reservation_id)
        if item.status == ReservationStatus.PENDING or (item.user_id != user.id and user.role != Role.ADMIN):
            raise RuleError("Reservation not found", 404)
        return item

    def close_in(self, state: State, actor: User, item: Reservation, outcome: ReservationStatus, now: datetime) -> Reservation:
        resource = self.resource(state, item.resource_id)
        event = self.calendar(state, resource).close(item.id, outcome)
        if outcome == ReservationStatus.NO_SHOW:
            self.standing(state, state.users[item.user_id]).record_no_show(now)
        state.audit.append((outcome.value, actor.id, now, item.id))
        if outcome != ReservationStatus.COMPLETED:
            notify(state, resource.campus_id, item.user_id, f"Reservation {item.id}: {outcome}")
            state.cancellations.append(Message(state.next_id("outcome"), (item.id, outcome)))
        self.publish(state, event)
        return replace(item, status=outcome)

    def close(self, actor: User, reservation_id: str, action: str) -> Reservation:
        with self.repository.transaction() as state:
            item = self.read(state, actor, reservation_id)
            now = self.clock.now()
            if action == "void":
                require_admin(actor)
                outcome = AdminCancellation().outcome(item.slot, now)
            elif action == "complete":
                if now < item.slot.end:
                    raise RuleError("The reservation has not ended")
                outcome = ReservationStatus.COMPLETED
            else:
                if item.user_id != actor.id:
                    raise RuleError("Only the owner can cancel", 403)
                if now > item.slot.start:
                    raise RuleError("The reservation has already started")
                outcome = ReservationFactory.policies[item.category].outcome(item.slot, now)
            result = self.close_in(state, actor, item, outcome, now)
        self.dispatch()
        return result

    def join(self, user: User, resource_id: str, slot: TimeSlot) -> int:
        require_booker(user)
        self.dispatch()
        with self.repository.transaction() as state:
            resource = self.resource(state, resource_id)
            validate_slot(slot, resource.kind)
            if slot.start <= self.clock.now() or not self.hours[resource.campus_id].allows(slot):
                raise RuleError("Choose a future slot within campus hours", 422)
            if self.available(state, resource, slot):
                raise RuleError("Slot is available for direct booking")
            key = (resource_id, slot)
            waiters = state.waitlists.setdefault(key, [])
            active_id = state.active_offers.get(key)
            active = state.offers.get(active_id) if active_id is not None else None
            if user.id in waiters or (active is not None and active.user_id == user.id):
                raise RuleError("Already on this waitlist")
            waiters.append(user.id)
            return len(waiters) + int(active is not None)

    def apply_block(self, admin: User, resource_id: str, day: date, template: BlockTemplate) -> int:
        require_admin(admin)
        block = template.apply_to(resource_id, day)
        with self.repository.transaction() as state:
            resource = self.resource(state, resource_id)
            calendar = self.calendar(state, resource)
            conflicts = calendar.conflicts(resource_id, block.slot)
            for item in conflicts:
                if item.status is ReservationStatus.PENDING:
                    self.release_hold(state, item, "Payment hold cancelled by an administrative block")
                else:
                    self.close_in(state, admin, item, ReservationStatus.ADMINISTRATIVE, self.clock.now())
            self.publish(state, calendar.block(block))
            state.audit.append(("block_applied", admin.id, self.clock.now(), resource_id, block.reason, tuple(block.equipment)))
        self.dispatch()
        return len(conflicts)

    def create_block_template(self, admin: User, template: BlockTemplate) -> str:
        require_admin(admin)
        if template.start >= template.end or not template.reason.strip():
            raise RuleError("A block template requires an ordered slot and a reason", 422)
        with self.repository.transaction() as state:
            template_id = state.next_id("block")
            state.block_templates[template_id] = template
            return template_id

    def block_template(self, admin: User, template_id: str) -> BlockTemplate:
        require_admin(admin)
        with self.repository.transaction(write=False) as state:
            if template_id not in state.block_templates:
                raise RuleError("Block template not found", 404)
            return state.block_templates[template_id]

    def update_court(self, admin: User, resource_id: str, changes: CourtChanges, create: bool = False) -> Resource:
        require_admin(admin)
        with self.repository.transaction() as state:
            if create:
                parent_id = changes["parent_id"]
                campus_id = changes["campus_id"]
                parent = state.nodes.get(parent_id)
                if not isinstance(parent, ResourceGroup) or campus_id not in self.hours:
                    raise RuleError("Invalid court parent or campus", 422)
                ancestor = parent_id
                while ancestor != campus_id and ancestor in state.parents:
                    ancestor = state.parents[ancestor]
                if ancestor != campus_id or resource_id in state.nodes:
                    raise RuleError("Court must be new and belong to its campus", 422)
                resource = Resource(resource_id, campus_id, ResourceKind.COURT, resource_id)
                state.calendars[resource_id] = ResourceCalendar({resource_id: (resource_id,)})
                state.parents[resource_id] = parent_id
            else:
                resource = self.resource(state, resource_id)
                if resource.kind != ResourceKind.COURT:
                    raise RuleError("Only courts can be managed here", 422)
            updated = replace(
                resource, enabled=changes.get("enabled", resource.enabled),
                schedule=changes.get("schedule", resource.schedule), photo=changes.get("photo", resource.photo),
                building_map=changes.get("building_map", resource.building_map),
            )
            state.nodes[resource_id] = updated
            while resource_id in state.parents:
                parent_id = state.parents[resource_id]
                parent = state.nodes[parent_id]
                assert isinstance(parent, ResourceGroup)
                children = tuple(child for child in parent.children if child.id != resource_id)
                state.nodes[parent_id] = replace(parent, children=children + (state.nodes[resource_id],))
                resource_id = parent_id
            scopes = set(state.nodes)
        self.cache.invalidate(scopes, None)
        return updated
