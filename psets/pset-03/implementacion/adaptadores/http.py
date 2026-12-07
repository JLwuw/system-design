from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
import json
from secrets import token_urlsafe
from typing import Any, cast

from casos_de_uso.payments import Payments
from casos_de_uso.ports import LostReply, OperationResult, PaymentDeclined, RequestScope, ReservationRepository, State
from casos_de_uso.reservations import CourtChanges, Reservations, require_admin
from dominio.block import BlockTemplate
from dominio.errors import RuleError
from dominio.guarantee import Money
from dominio.reservation import Reservation, ReservationCategory, ReservationStatus
from dominio.resource import ResourceKind
from dominio.time_slot import TimeSlot
from dominio.user import User


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    body: dict[str, Any] = field(default_factory=dict)
    headers: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Response(OperationResult):
    instance: str = ""


def slot_from(body: dict[str, Any], version: str) -> TimeSlot:
    day = date.fromisoformat(body["fecha"])
    if version == "v1":
        hour = body["hora"]
        if type(hour) is not int:
            raise ValueError("hora must be an integer")
        start, duration = time(hour), 60
    else:
        start = time.fromisoformat(body["inicio"])
        duration = body["duracion_min"]
        if type(duration) is not int or duration <= 0 or start.tzinfo is not None:
            raise ValueError("A local start and positive integer duration are required")
    start_at = datetime.combine(day, start)
    return TimeSlot(start_at, start_at + timedelta(minutes=duration))


def slot_body(slot: TimeSlot, version: str) -> dict[str, str | int]:
    result: dict[str, str | int] = {"fecha": slot.start.date().isoformat()}
    if version == "v1":
        result["hora"] = slot.start.hour
    if version == "v2" or slot.start.minute or slot.minutes != 60:
        result.update(inicio=slot.start.strftime("%H:%M"), duracion_min=slot.minutes)
    return result


def reservation_body(item: Reservation, version: str) -> dict[str, str | int]:
    body: dict[str, str | int] = {
        "id": item.id, "resource_id": item.resource_id, "status": item.status.value,
        **slot_body(item.slot, version),
    }
    if version == "v2":
        body["booking_type"] = "team" if item.category is ReservationCategory.TEAM else "personal"
    return body


def requested_booking_category(body: dict[str, Any], version: str) -> ReservationCategory | None:
    if version != "v2" or "booking_type" not in body:
        return None
    value = body["booking_type"]
    if value == "personal":
        return ReservationCategory.STUDENT
    if value == "team":
        return ReservationCategory.TEAM
    raise RuleError("booking_type must be personal or team", 422)


def template_from(body: dict[str, Any]) -> BlockTemplate:
    return BlockTemplate(
        time.fromisoformat(body["inicio"]), time.fromisoformat(body["fin"]), body["reason"],
        tuple(body.get("equipment", ())),
    )


class Idempotency:
    def __init__(
        self, repository: ReservationRepository, scope: RequestScope, body: dict[str, Any], legacy: bool = False,
    ) -> None:
        self.repository = repository
        self.scope = scope
        self.fingerprint = json.dumps(body, sort_keys=True, separators=(",", ":"))
        self.legacy = legacy

    def begin(self) -> tuple[str, OperationResult | None]:
        with self.repository.transaction() as state:
            if self.legacy:
                alias = self.scope
                current = state.legacy_operations.get(alias)
                if current is None or state.idempotency[current][2] is not None:
                    current = (*alias, state.next_id("legacy"))
                    state.legacy_operations[alias] = current
                self.scope = current
            if self.scope not in state.idempotency:
                state.idempotency[self.scope] = (self.fingerprint, state.next_id("operation"), None)
            result = self.replay(state)
            return state.idempotency[self.scope][1], result

    def replay(self, state: State) -> OperationResult | None:
        fingerprint, _, saved = state.idempotency[self.scope]
        if fingerprint != self.fingerprint:
            raise RuleError("Idempotency key reused with a different body", 422)
        return saved

    def save(self, state: State, response: OperationResult) -> OperationResult:
        saved = self.replay(state)
        if saved is not None:
            return saved
        _, operation_id, _ = state.idempotency[self.scope]
        state.idempotency[self.scope] = (self.fingerprint, operation_id, response)
        return response


class Api:
    def __init__(
        self, name: str, repository: ReservationRepository, reservations: Reservations, payments: Payments,
    ) -> None:
        self.name = name
        self.repository = repository
        self.reservations = reservations
        self.payments = payments
        self.healthy = True
        self.crash_on_lost_reply = False

    def authenticate(self, request: Request) -> User:
        token = request.headers.get("Authorization", "").removeprefix("Bearer ")
        with self.repository.transaction(write=False) as state:
            user_id = state.sessions.get(token)
            if user_id is None:
                raise RuleError("Authentication required", 401)
            return state.users[user_id]

    def handle(self, request: Request) -> Response:
        try:
            if not self.healthy:
                raise RuleError("Instance unavailable", 503)
            result = self.route(request)
        except RuleError as error:
            result = Response(error.status, {"error": str(error)})
        except LostReply as error:
            if self.crash_on_lost_reply:
                self.healthy = False
            result = Response(503, {"error": str(error)})
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            result = Response(422, {"error": str(error)})
        return Response(result.status, deepcopy(result.body), self.name)

    def idempotency(self, request: Request, user: User, route: str, fallback: str | None = None) -> Idempotency:
        key = request.headers.get("Idempotency-Key", fallback)
        if not isinstance(key, str) or not key.strip():
            raise RuleError("Idempotency-Key is required", 422)
        legacy = route == "v1/reservas" and "Idempotency-Key" not in request.headers
        return Idempotency(self.repository, (user.id, route, key), request.body, legacy)

    def book(self, request: Request, user: User, version: str, offer_id: str | None = None) -> OperationResult:
        body = request.body
        if offer_id is None:
            resource_id, slot = body["resource_id"], slot_from(body, version)
            default = json.dumps(body, sort_keys=True) if version == "v1" else None
            route = f"{version}/reservas"
        else:
            resource_id, slot = None, None
            default, route = offer_id, f"{version}/ofertas/{offer_id}/aceptar"
        operation = self.idempotency(request, user, route, default)
        operation_id, saved = operation.begin()
        if saved is not None:
            self.reservations.dispatch()
            return saved

        def serialize(state: State, item: Reservation | None) -> OperationResult:
            response = Response(402, {"error": "Guarantee declined"}) if item is None else Response(
                201, reservation_body(item, version),
            )
            return operation.save(state, response)

        try:
            category = requested_booking_category(body, version)
            return self.reservations.book(user, resource_id, slot, operation_id, offer_id, operation.replay, serialize, category)
        except RuleError as error:
            with self.repository.transaction() as state:
                return operation.save(state, Response(error.status, {"error": str(error)}))

    def pay(self, request: Request, user: User) -> OperationResult:
        operation = self.idempotency(request, user, "v2/pagos")
        operation_id, saved = operation.begin()
        if saved is not None:
            return saved
        with self.repository.transaction() as state:
            if (saved := operation.replay(state)) is not None:
                return saved
            try:
                amount = Money(request.body["monto_centavos"])
                guarantee = self.payments.charge(state, f"standalone:{operation_id}", amount)
            except (KeyError, ValueError) as error:
                response = Response(402 if isinstance(error, PaymentDeclined) else 422, {"error": str(error)})
            else:
                response = Response(201, {"id": guarantee.reservation_id, "status": guarantee.status.value})
            return operation.save(state, response)

    def route(self, request: Request) -> OperationResult:
        parts = request.path.strip("/").split("/")
        if len(parts) < 2 or parts[0] not in ("v1", "v2"):
            raise RuleError("Route not found", 404)
        version, collection, *tail = parts
        body = request.body
        method = request.method
        if method == "POST" and collection == "sesiones" and not tail:
            user_id = body["user_id"]
            with self.repository.transaction() as state:
                if user_id not in state.credentials or state.credentials[user_id] != body["password"]:
                    raise RuleError("Invalid university credentials", 401)
                token = token_urlsafe()
                state.sessions[token] = user_id
                return Response(201, {"token": token})
        user = self.authenticate(request)
        if method == "DELETE" and collection == "sesiones" and not tail:
            with self.repository.transaction() as state:
                state.sessions.pop(request.headers["Authorization"].removeprefix("Bearer "), None)
            return Response(200, {"status": "signed_out"})
        if collection == "disponibilidad" and method == "GET" and not tail:
            return Response(200, {"resources": self.reservations.search(body["scope"], slot_from(body, version))})
        if collection == "reservas":
            if method == "POST" and not tail:
                return self.book(request, user, version)
            if method == "POST" and len(tail) == 2 and tail[1] in ("cancelar", "anular", "completar"):
                action = {"cancelar": "cancel", "anular": "void", "completar": "complete"}[tail[1]]
                return Response(200, reservation_body(self.reservations.close(user, tail[0], action), version))
            if method == "GET" and len(tail) <= 1:
                with self.repository.transaction(write=False) as state:
                    if tail:
                        return Response(200, reservation_body(self.reservations.read(state, user, tail[0]), version))
                    items = [
                        reservation_body(item, version)
                        for calendar in state.calendars.values() for item in calendar.reservations()
                        if item.user_id == user.id and item.status is not ReservationStatus.PENDING
                    ]
                    return Response(200, {"reservations": items})
        if version == "v2":
            return self.route_v2(request, user, collection, tail)
        raise RuleError("Route not found", 404)

    def route_v2(self, request: Request, user: User, collection: str, tail: list[str]) -> OperationResult:
        method, body = request.method, request.body
        if collection == "pagos" and method == "POST" and not tail:
            return self.pay(request, user)
        if collection == "espera" and method == "POST" and not tail:
            position = self.reservations.join(user, body["resource_id"], slot_from(body, "v2"))
            return Response(201, {"position": position})
        if collection == "ofertas":
            if method == "POST" and len(tail) == 2 and tail[1] == "aceptar":
                return self.book(request, user, "v2", tail[0])
            if method == "GET" and not tail:
                self.reservations.dispatch()
                with self.repository.transaction(write=False) as state:
                    return Response(200, {"offers": [
                        {"id": offer.id, "status": offer.status.value, "resource_id": offer.resource_id,
                         "expires_at": offer.expires_at.isoformat(), **slot_body(offer.slot, "v2")}
                        for offer in state.offers.values() if offer.user_id == user.id
                    ]})
        if collection == "recurrentes" and method == "POST" and not tail:
            items, conflicts = self.reservations.recurring(
                user, body["resource_id"], slot_from(body, "v2"), body["weeks"], body.get("equipment", ()), body.get("notes", ""),
            )
            return Response(409 if conflicts else 201, {
                "reservations": [reservation_body(item, "v2") for item in items], "conflicting_weeks": conflicts,
            })
        if collection == "bloqueos" and method == "POST" and not tail:
            template = self.reservations.block_template(user, body["template_id"]) if "template_id" in body else template_from(body)
            cancelled = self.reservations.apply_block(user, body["resource_id"], date.fromisoformat(body["fecha"]), template)
            return Response(201, {"cancelled": cancelled})
        if collection == "plantillas" and method == "POST" and not tail:
            template_id = self.reservations.create_block_template(user, template_from(body))
            return Response(201, {"id": template_id})
        if collection == "canchas" and method in ("POST", "PATCH", "DELETE") and len(tail) == 1:
            changes: dict[str, Any] = dict(body) if method != "DELETE" else {"enabled": False}
            if "schedule" in changes:
                changes["schedule"] = tuple(
                    (weekday, time.fromisoformat(start), time.fromisoformat(end))
                    for weekday, start, end in changes["schedule"]
                )
            resource = self.reservations.update_court(user, tail[0], cast(CourtChanges, changes), create=method == "POST")
            return Response(201 if method == "POST" else 200, {"id": resource.id, "enabled": resource.enabled})
        if collection == "recursos" and method == "GET" and len(tail) == 1:
            with self.repository.transaction(write=False) as state:
                resource = self.reservations.resource(state, tail[0])
                return Response(200, {"id": resource.id, "photo": resource.photo, "building_map": resource.building_map})
        if collection == "ocupacion" and method == "GET" and not tail:
            require_admin(user)
            start = date.fromisoformat(body["week_start"])
            end = start + timedelta(days=7)
            with self.repository.transaction(write=False) as state:
                occupied = [
                    item for calendar in state.calendars.values() for item in calendar.reservations()
                    if item.status in ("confirmed", "completed") and start <= item.slot.start.date() < end
                    and self.reservations.resource(state, item.resource_id).campus_id == body["campus_id"]
                ]
                return Response(200, {"bookings": len(occupied), "minutes": sum(item.slot.minutes for item in occupied)})
        raise RuleError("Route not found", 404)
