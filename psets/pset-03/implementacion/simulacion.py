from os import PathLike
from typing import Any, cast
from concurrent.futures import ThreadPoolExecutor
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory

from adaptadores.bootstrap import build_system
from adaptadores.http import Request, Response


DAY = "2026-12-07"


class Demo:
    def __init__(self, sqlite_path: str | PathLike[str] | None = None) -> None:
        self.balance = build_system(sqlite_path)
        self.tokens: dict[str, str] = {}
        self.keys = count(1)

    def call(
        self, method: str, path: str, body: dict[str, Any] | None = None, user: str | None = None,
        key: str | None = None, expected: int | None = 200,
    ) -> Response:
        headers = {}
        if user:
            if user not in self.tokens:
                response = self.call(
                    "POST", "/v2/sesiones", {"user_id": user, "password": "university-demo"}, expected=201,
                )
                self.tokens[user] = response.body["token"]
            headers["Authorization"] = f"Bearer {self.tokens[user]}"
        if key is not None:
            headers["Idempotency-Key"] = key
        response = self.balance.send(Request(method, path, body or {}, headers))
        if expected is not None:
            assert response.status == expected, (method, path, response)
        return response

    def book(
        self, user: str, resource: str, start: str, duration: int = 60, expected: int | None = 201,
        key: str | None = None, day: str = DAY,
    ) -> Response:
        return self.call(
            "POST", "/v2/reservas", slot_body(resource, start, duration, day), user,
            key or f"demo-{next(self.keys)}", expected,
        )

    def search(self, scope: str) -> tuple[str, ...]:
        response = self.call("GET", "/v2/disponibilidad", {
            "scope": scope, "fecha": DAY, "inicio": "18:00", "duracion_min": 60,
        }, "alice")
        return cast(tuple[str, ...], response.body["resources"])

    def control(self, action: str, **body: Any) -> dict[str, Any]:
        return self.call("POST", f"/simulation/{action}", body).body

    def metrics(self) -> dict[str, Any]:
        return self.call("GET", "/simulation/metrics").body

    def drain_notifications(self) -> None:
        while self.control("notifications")["outcome"] is not None:
            pass


def slot_body(resource: str, start: str, duration: int = 60, day: str = DAY) -> dict[str, str | int]:
    return {"resource_id": resource, "fecha": day, "inicio": start, "duracion_min": duration}


def daily_limit(demo: Demo) -> str:
    demo.book("alice", "room-a", "09:00")
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(
            lambda start: demo.book("alice", "room-a", start, expected=None), ("10:00", "11:00"),
        ))
    assert sorted(item.status for item in results) == [201, 409], results
    rejected = next(item for item in results if item.status == 409)
    assert "Daily limit" in rejected.body["error"]
    items = demo.call("GET", "/v2/reservas", user="alice").body["reservations"]
    assert len(items) == 2
    return "1 existing booking + 2 concurrent requests: 1 confirmed, 1 rejected, 2 bookings total."


def pay(demo: Demo, key: str, expected: int, amount: int = 500) -> Response:
    return demo.call("POST", "/v2/pagos", {"monto_centavos": amount}, "alice", key, expected)


def run() -> None:
    print("1. Search the same slot at four levels")
    demo = Demo()
    results = []
    for scope in ("north", "library", "floor-1", "room-a"):
        result = demo.search(scope)
        results.append(result)
        print(f"   {scope}: {', '.join(result)}")
    assert all(set(narrower) < set(wider) for wider, narrower in zip(results, results[1:]))
    university = demo.search("university")
    assert set(university) == set(results[0]) | set(demo.search("south"))
    print("   The university root includes the availability of both campuses.")
    short_slot = {**slot_body("room-a", "18:00", 15), "scope": "floor-1"}
    assert demo.call("GET", "/v2/disponibilidad", short_slot, "alice").body["resources"] == ("projector",)
    demo.control("clock", minutes=600)
    assert not demo.search("room-a")
    print("   Search filters unbookable durations per resource and excludes slots that have started.")

    print("2. The occupied east half prevents a whole-court booking")
    demo = Demo()
    demo.book("alice", "east", "18:00")
    print("   East half confirmed.")
    before = demo.search("sports")
    demo.book("bea", "main", "18:00", expected=409)
    assert demo.search("sports") == before and "west" in before and "east" not in before and "main" not in before
    assert demo.metrics()["charges"] == 1
    print("   Whole court rejected. West remains free. No additional charge.")
    demo.call("PATCH", "/v2/canchas/east", {"enabled": False}, "admin")
    demo.book("bea", "main", "19:00", expected=409)
    assert demo.metrics()["charges"] == 1
    print("   Whole court also rejected when the east half is disabled.")
    demo.call("PATCH", "/v2/canchas/west", {"schedule": [[0, "08:00Z", "22:00Z"]]}, "admin", expected=422)
    assert "west" in demo.search("sports")
    print("   Invalid local schedule rejected. The previous schedule remains usable.")

    print("3. Enforce the daily limit with concurrent requests")
    print(f"   {daily_limit(Demo())}")

    print("4. Release a slot, expire the first offer, accept the second")
    demo = Demo()
    booking = demo.book("alice", "room-a", "18:00").body["id"]
    demo.call("POST", "/v2/espera", slot_body("room-a", "18:00"), "admin", expected=403)
    print("   An administrator was rejected from joining the waitlist.")
    for position, user in enumerate(("bea", "carlos"), start=1):
        response = demo.call("POST", "/v2/espera", slot_body("room-a", "18:00"), user, expected=201)
        assert response.body["position"] == position
        print(f"   {user} joined at position {position}.")
    demo.call("POST", f"/v2/reservas/{booking}/cancelar", user="alice")
    first = demo.call("GET", "/v2/ofertas", user="bea").body["offers"][0]
    assert first["status"] == "offered"
    demo.drain_notifications()
    assert any(user == "bea" and first["id"] in text for _, user, text in demo.metrics()["delivered"])
    print("   Booking cancelled. Bea received the first invitation.")
    demo.control("clock", minutes=15)
    first = demo.call("GET", "/v2/ofertas", user="bea").body["offers"][0]
    assert first["status"] == "expired"
    second = demo.call("GET", "/v2/ofertas", user="carlos").body["offers"][0]
    assert second["status"] == "offered"
    demo.drain_notifications()
    assert any(user == "carlos" and second["id"] in text for _, user, text in demo.metrics()["delivered"])
    print("   Bea did not accept within 15 minutes. Her offer expired and Carlos received the next invitation.")
    demo.call("POST", f"/v2/ofertas/{second['id']}/aceptar", user="carlos", expected=201)
    assert demo.call("GET", "/v2/ofertas", user="carlos").body["offers"][0]["status"] == "accepted"
    demo.drain_notifications()
    assert not any(user == "carlos" and "no longer available" in text for _, user, text in demo.metrics()["delivered"])
    print("   Carlos accepted and confirmed. No unavailable notice was sent to Carlos.")

    print("   Separate check: an invitation expires while SMS is down.")
    demo = Demo()
    south_slot = slot_body("room-s", "18:00")
    booking = demo.book("alice", "room-s", "18:00").body["id"]
    demo.drain_notifications()
    demo.call("POST", "/v2/espera", south_slot, "bea", expected=201)
    demo.control("provider", campus="south", up=False)
    demo.call("POST", f"/v2/reservas/{booking}/cancelar", user="alice")
    assert demo.control("notifications")["outcome"] == "retry"
    demo.control("clock", minutes=15)
    demo.control("provider", campus="south", up=True)
    for expected in ("delivered", "superseded", "delivered"):
        assert demo.control("notifications")["outcome"] == expected
    assert [text for _, user, text in demo.metrics()["delivered"] if user == "bea"] == ["Offer expired"]
    print("   SMS recovered. The worker suppressed the expired invitation and sent the expiration notice.")

    print("5. Measure cache hits and invalidate after booking")
    demo = Demo()
    before = demo.metrics()["availability_reads"]
    assert all("room-a" in demo.search("floor-1") for _ in range(50))
    reads = demo.metrics()["availability_reads"] - before
    assert reads == 1
    print(f"   50 availability requests, {reads} repository availability read.")
    assert "room-a" in demo.search("university")
    demo.book("alice", "room-a", "18:00")
    assert "room-a" not in demo.search("floor-1")
    assert "room-a" not in demo.search("university")
    assert demo.metrics()["availability_reads"] == before + 4
    print("   Booking invalidated the floor and university searches. Both now omit room-a.")

    print("6. Campus South SMS outage, recovery, and dead-letter queue")
    demo = Demo()
    demo.control("provider", campus="south", up=False)
    demo.book("alice", "court-s", "18:00")
    assert demo.metrics()["queued_notifications"] == 1
    assert demo.control("notifications")["outcome"] == "retry"
    print("   Reservation confirmed during outage. First delivery failed and remains queued.")
    demo.control("provider", campus="south", up=True)
    assert demo.control("notifications")["outcome"] == "delivered"
    assert demo.metrics()["delivered"][0][0] == "SMS"
    print("   Provider recovered. The worker delivered the queued SMS.")
    demo.control("provider", campus="south", up=False)
    demo.book("bea", "court-s", "19:00")
    for attempt, expected in enumerate(("retry", "retry", "dead_letter"), start=1):
        actual = demo.control("notifications")["outcome"]
        assert actual == expected
        print(f"   Second message attempt {attempt}: {actual}.")
    assert demo.metrics()["dead_letters"] == 1 and demo.metrics()["queued_notifications"] == 0

    print("7. Lose two gateway replies and replay an idempotent charge")
    demo = Demo()
    demo.control("gateway", lost_replies=2)
    for attempt, expected_status in enumerate((503, 503, 201), start=1):
        response = pay(demo, "deposit", expected_status)
        print(f"   Attempt {attempt} via {response.instance}: HTTP {response.status}.")
    assert pay(demo, "deposit", 201).body == response.body
    response.body["status"] = "caller change"
    assert pay(demo, "deposit", 201).body["status"] == "charged"
    assert demo.metrics()["charges"] == 1
    pay(demo, "deposit", 422, 600)
    print("   One gateway charge. Changed amount with the same key returned 422.")

    print("8. Settle on-time and no-show outcomes through the Payments queue")
    demo = Demo()
    for start, outcome, settlement in (("12:00", "on_time", "refunded"), ("09:00", "no_show", "retained")):
        booking = demo.book("alice", "court-n", start).body["id"]
        cancellation = demo.call("POST", f"/v2/reservas/{booking}/cancelar", user="alice")
        assert cancellation.body["status"] == outcome and demo.metrics()["guarantees"][booking] == "charged"
        print(f"   Reservation {booking}: {outcome}, outcome queued.")
        assert demo.control("payments")["processed"]
        assert demo.metrics()["guarantees"][booking] == settlement
        print(f"   Payments processed outcome: {settlement}.")
    assert demo.metrics()["refunds"] == 1

    print("9. Read legacy and current reservations across versions")
    demo = Demo()
    legacy = demo.call("POST", "/v1/reservas", {
        "resource_id": "court-n", "fecha": DAY, "hora": 18,
    }, "alice", expected=201).body
    current = demo.book("alice", "room-a", "18:30", 90).body
    new_view = demo.call("GET", f"/v2/reservas/{legacy['id']}", user="alice").body
    old_view = demo.call("GET", f"/v1/reservas/{current['id']}", user="alice").body
    assert (new_view["inicio"], new_view["duracion_min"]) == ("18:00", 60)
    assert (old_view["hora"], old_view["inicio"], old_view["duracion_min"]) == (18, "18:30", 90)
    print(f"   Legacy booking as v2: {new_view['inicio']} for {new_view['duracion_min']} minutes.")
    print(f"   Current booking as v1: hora={old_view['hora']}, exact start={old_view['inicio']}, duration={old_view['duracion_min']}.")

    print("10. Recover a charge after an API instance failure")
    demo = Demo()
    demo.control("gateway", lost_replies=2)
    first = pay(demo, "failover", 503)
    print(f"   Gateway reply lost on the original request via {first.instance}.")
    demo.control("instance", instance="api-3", crash_on_lost_reply=True)
    failed_retry = pay(demo, "failover", 503)
    assert not demo.control("instance", instance=failed_retry.instance)["healthy"]
    print(f"   {failed_retry.instance} went down while retrying the charge.")
    retry = pay(demo, "failover", 201)
    assert retry.instance != failed_retry.instance and demo.metrics()["charges"] == 1
    print(f"   {retry.instance} recovered the response. One gateway charge.")
    demo = Demo()
    demo.control("gateway", lost_replies=1)
    demo.book("alice", "court-n", "09:00", key="lost-booking", expected=503)
    demo.control("clock", minutes=16)
    demo.book("alice", "court-n", "09:00", key="lost-booking", expected=409)
    assert demo.control("payments")["processed"] and demo.metrics()["refunds"] == 1
    demo.book("bea", "court-n", "09:00")
    print("   Unresolved booking expired, its charge was refunded, and the slot could be booked again.")

    print("11. Compare repository adapters")
    memory = daily_limit(Demo())
    with TemporaryDirectory() as directory:
        path = Path(directory) / "reservau.sqlite3"
        demo = Demo(path)
        sqlite = daily_limit(demo)
        booking = demo.book("alice", "court-n", "18:00").body["id"]
        reopened = Demo(path)
        reopened.call("POST", f"/v2/reservas/{booking}/cancelar", user="alice")
        assert reopened.control("payments")["processed"] and reopened.metrics()["refunds"] == 1
    assert memory == sqlite
    print(f"   Memory: {memory}")
    print(f"   SQLite: {sqlite}")
    print("   A fresh SQLite system instance recovered the original charge and refunded it.")


if __name__ == "__main__":
    run()
