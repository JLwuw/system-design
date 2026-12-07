from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from threading import Event, Lock
from time import sleep

from adaptadores.http import Api, Request, Response, requested_booking_category
from dominio.errors import RuleError
from dominio.reservation import ReservationCategory, booking_category
from dominio.resource import ResourceKind


@dataclass
class PendingRequest:
    api: Api
    request: Request
    user_id: str
    category: ReservationCategory
    requested_at: datetime
    ready: Event = field(default_factory=Event)
    response: Response | None = None


class LoadBalancer:
    def __init__(self, instances: Iterable[Api], controls: Callable[[Request], Response]) -> None:
        self.instances = tuple(instances)
        self.controls = controls
        self._index = 0
        self._lock = Lock()
        self._arbitration_lock = Lock()
        self._pending: list[PendingRequest] = []

    def send(self, request: Request) -> Response:
        if request.path.startswith("/simulation/"):
            return self.controls(request)
        with self._lock:
            api = None
            for _ in self.instances:
                candidate = self.instances[self._index]
                self._index = (self._index + 1) % len(self.instances)
                if candidate.healthy:
                    api = candidate
                    break
        if api is None:
            return Response(503, {"error": "No healthy instance"})
        path = request.path.strip("/")
        if request.method != "POST" or path not in ("v1/reservas", "v2/reservas"):
            return api.handle(request)
        requested_at = api.reservations.clock.now()
        try:
            user = api.authenticate(request)
            resource_id = request.body["resource_id"]
            with api.repository.transaction(write=False) as state:
                resource = api.reservations.resource(state, resource_id)
            if resource.kind is not ResourceKind.COURT:
                return api.handle(request)
            category = booking_category(user, resource.kind, requested_booking_category(request.body, path[:2]))
        except (RuleError, ValueError, TypeError, KeyError, OverflowError):
            return api.handle(request)
        pending = PendingRequest(api, request, user.id, category, requested_at)
        with self._lock:
            leader = not self._pending
            self._pending.append(pending)
        if leader:
            sleep(0.01)
            with self._arbitration_lock:
                with self._lock:
                    batch, self._pending = self._pending, []
                try:
                    ranks = api.reservations.ranks([
                        (entry.user_id, entry.category, entry.requested_at) for entry in batch
                    ])
                    for _, entry in sorted(zip(ranks, batch), key=lambda pair: pair[0]):
                        entry.response = entry.api.handle(entry.request)
                finally:
                    for entry in batch:
                        if entry.response is None:
                            entry.response = Response(500, {"error": "Booking arbitration failed"}, entry.api.name)
                        entry.ready.set()
        pending.ready.wait()
        assert pending.response is not None
        return pending.response
