from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from os import PathLike
import pickle
import sqlite3
from threading import RLock
from typing import cast

from casos_de_uso.ports import State


class RepositoryMetrics:
    def __init__(self) -> None:
        self._reads = 0

    def read_count(self) -> int:
        return self._reads

    def count_availability_read(self) -> None:
        self._reads += 1


class MemoryRepository(RepositoryMetrics):
    def __init__(self, initial_state: State) -> None:
        super().__init__()
        self._state = deepcopy(initial_state)
        self._lock = RLock()

    @contextmanager
    def transaction(self, *, write: bool = True) -> Iterator[State]:
        with self._lock:
            state = deepcopy(self._state) if write else self._state
            yield state
            if write:
                self._state = state


class SQLiteRepository(RepositoryMetrics):
    def __init__(self, path: str | PathLike[str], initial_state: State) -> None:
        super().__init__()
        self._path = path
        with self._connect() as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS application_state (id INTEGER PRIMARY KEY, snapshot BLOB NOT NULL)")
            connection.execute("INSERT OR IGNORE INTO application_state VALUES (1, ?)", (pickle.dumps(initial_state),))

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self._path, timeout=10)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    @contextmanager
    def transaction(self, *, write: bool = True) -> Iterator[State]:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            snapshot = connection.execute("SELECT snapshot FROM application_state WHERE id = 1").fetchone()[0]
            # This database contains only snapshots created locally by the simulator.
            state = cast(State, pickle.loads(snapshot))
            yield state
            if write:
                connection.execute("UPDATE application_state SET snapshot = ? WHERE id = 1", (pickle.dumps(state),))
