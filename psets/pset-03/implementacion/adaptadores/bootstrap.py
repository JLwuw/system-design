from os import PathLike
from datetime import datetime
from pathlib import Path

from adaptadores.availability_cache import MemoryAvailabilityCache
from adaptadores.clock import SimulatedClock
from adaptadores.http import Api, Request, Response
from adaptadores.load_balancer import LoadBalancer
from adaptadores.notification_providers import NorthCampusFactory, SouthCampusFactory
from adaptadores.payment_gateway import SimulatedPaymentGateway, SQLitePaymentGateway
from adaptadores.repositories import MemoryRepository, SQLiteRepository
from casos_de_uso.notifications import NotificationWorker
from casos_de_uso.payments import Payments
from casos_de_uso.ports import LostReply, ReservationRepository, State
from casos_de_uso.reservations import Reservations
from dominio.resource import Resource, ResourceGroup, ResourceKind
from dominio.resource_calendar import ResourceCalendar
from dominio.user import Role, User


def add_university_root(state: State) -> None:
    if "university" in state.nodes:
        return
    campuses = tuple(node for node_id, node in state.nodes.items() if node_id not in state.parents)
    state.nodes["university"] = ResourceGroup("university", campuses)
    state.parents.update((campus.id, "university") for campus in campuses)


def initial_state() -> State:
    state = State()

    def resource(resource_id: str, campus: str, kind: ResourceKind, calendar_id: str | None = None) -> Resource:
        calendar_id = calendar_id or resource_id
        if calendar_id == resource_id:
            state.calendars[calendar_id] = ResourceCalendar({resource_id: (resource_id,)})
        node = Resource(
            resource_id, campus, kind, calendar_id, f"/assets/{resource_id}.jpg", f"/assets/{campus}-{kind}-map.png",
        )
        state.nodes[resource_id] = node
        return node

    def group(group_id: str, *children: Resource | ResourceGroup) -> ResourceGroup:
        node = ResourceGroup(group_id, children)
        state.nodes[group_id] = node
        state.parents.update((child.id, group_id) for child in children)
        return node

    state.calendars["main"] = ResourceCalendar({"main": ("east", "west"), "east": ("east",), "west": ("west",)})
    main = Resource("main", "north", ResourceKind.COURT, "main", "/assets/main.jpg", "/assets/sports-map.png")
    state.nodes[main.id] = main
    sports = group(
        "sports", main, resource("east", "north", ResourceKind.COURT, "main"), resource("west", "north", ResourceKind.COURT, "main"),
        resource("ball", "north", ResourceKind.EQUIPMENT), resource("court-n", "north", ResourceKind.COURT),
    )
    floor = group("floor-1", resource("room-a", "north", ResourceKind.ROOM), resource("projector", "north", ResourceKind.EQUIPMENT))
    library = group("library", floor, group("floor-2", resource("room-b", "north", ResourceKind.ROOM)))
    group("north", sports, library)
    group("south", group("south-sports", resource("court-s", "south", ResourceKind.COURT)), resource("room-s", "south", ResourceKind.ROOM))
    add_university_root(state)
    state.users.update((name, User(name)) for name in ("alice", "bea", "carlos", "dani"))
    state.users.update(captain=User("captain", Role.CAPTAIN), admin=User("admin", Role.ADMIN))
    state.credentials.update((user_id, "university-demo") for user_id in state.users)
    return state


def build_system(sqlite_path: str | PathLike[str] | None = None) -> LoadBalancer:
    seed = initial_state()
    repository: ReservationRepository = MemoryRepository(seed) if sqlite_path is None else SQLiteRepository(sqlite_path, seed)
    clock = SimulatedClock(datetime(2026, 12, 7, 8))
    gateway: SimulatedPaymentGateway
    if sqlite_path is None:
        gateway = SimulatedPaymentGateway()
    else:
        database = Path(sqlite_path)
        with repository.transaction() as state:
            add_university_root(state)
        gateway = SQLitePaymentGateway(database.with_name(f"{database.name}.gateway.sqlite3"))
    campus_adapters = {"north": NorthCampusFactory().build(), "south": SouthCampusFactory().build()}
    hours = {campus: pair[0] for campus, pair in campus_adapters.items()}
    notifiers = {campus: pair[1] for campus, pair in campus_adapters.items()}
    payments = Payments(repository, gateway)
    reservations = Reservations(repository, clock, MemoryAvailabilityCache(), hours, payments)
    worker = NotificationWorker(repository, notifiers, clock)
    instances = [Api(f"api-{index}", repository, reservations, payments) for index in range(1, 4)]

    def controls(request: Request) -> Response:
        body = request.body
        path = request.path
        if request.method == "POST":
            if path == "/simulation/clock":
                now = clock.advance(body["minutes"])
                reservations.dispatch()
                return Response(200, {"now": now.isoformat()})
            if path == "/simulation/provider":
                notifiers[body["campus"]].up = body["up"]
            elif path == "/simulation/gateway":
                gateway.lost_replies = body.get("lost_replies", 0)
                gateway.decline = body.get("decline", False)
            elif path == "/simulation/instance":
                instance = next(api for api in instances if api.name == body["instance"])
                if "up" in body:
                    instance.healthy = body["up"]
                if "crash_on_lost_reply" in body:
                    instance.crash_on_lost_reply = body["crash_on_lost_reply"]
                return Response(200, {"healthy": instance.healthy})
            elif path == "/simulation/notifications":
                return Response(200, {"outcome": worker.work()})
            elif path == "/simulation/payments":
                try:
                    return Response(200, {"processed": payments.work()})
                except LostReply:
                    return Response(503, {"error": "Payment worker will retry"})
            else:
                return Response(404, {"error": "Simulation route not found"})
            return Response(200, {})
        if request.method == "GET" and path == "/simulation/metrics":
            with repository.transaction(write=False) as state:
                return Response(200, {
                    "availability_reads": repository.read_count(),
                    "charges": len(gateway.charges),
                    "refunds": len(gateway.refunds),
                    "guarantees": {key: value.status.value for key, value in state.guarantees.items()},
                    "queued_notifications": len(state.notifications),
                    "dead_letters": len(state.dead_letters),
                    "delivered": [record for notifier in notifiers.values() for record in notifier.delivered.values()],
                })
        return Response(404, {"error": "Simulation route not found"})

    return LoadBalancer(instances, controls)
