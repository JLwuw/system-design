from datetime import datetime, timedelta
from threading import RLock

from casos_de_uso.ports import CacheKey
from dominio.time_slot import TimeSlot


class MemoryAvailabilityCache:
    def __init__(self, ttl: timedelta = timedelta(seconds=30)) -> None:
        self._values: dict[CacheKey, tuple[datetime, tuple[str, ...]]] = {}
        self._ttl = ttl
        self._lock = RLock()
        self._generation = 0

    def lookup(self, key: CacheKey, now: datetime) -> tuple[tuple[str, ...] | None, int]:
        with self._lock:
            entry = self._values.get(key)
            if entry is not None and now < entry[0]:
                return entry[1], self._generation
            self._values.pop(key, None)
            return None, self._generation

    def put(self, key: CacheKey, now: datetime, result: tuple[str, ...], generation: int) -> None:
        with self._lock:
            if generation != self._generation:
                return
            self._values = {key: entry for key, entry in self._values.items() if entry[0] > now}
            self._values[key] = (now + self._ttl, result)

    def invalidate(self, resource_ids: set[str], slot: TimeSlot | None) -> None:
        with self._lock:
            self._generation += 1
            for key in tuple(self._values):
                scope, cached_slot = key
                if scope in resource_ids and (slot is None or slot.overlaps(cached_slot)):
                    del self._values[key]
