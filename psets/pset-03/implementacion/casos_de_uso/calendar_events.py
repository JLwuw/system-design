from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from casos_de_uso.ports import State
from dominio.resource_calendar import CalendarEvent, CalendarEventKind


@dataclass(frozen=True)
class CalendarChange:
    event: CalendarEvent
    related_resources: tuple[str, ...]
    affected_scopes: frozenset[str]
    dispatched_at: datetime


CalendarObserver = Callable[[State, CalendarChange], None]


class CalendarEventDispatcher:
    def __init__(self) -> None:
        self._subscribers: dict[CalendarEventKind, list[CalendarObserver]] = {}

    def subscribe(self, kind: CalendarEventKind, observer: CalendarObserver) -> None:
        self._subscribers.setdefault(kind, []).append(observer)

    def dispatch(self, state: State, change: CalendarChange) -> None:
        for observer in self._subscribers.get(change.event.kind, ()):
            observer(state, change)
