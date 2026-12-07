from datetime import datetime, timedelta


class SimulatedClock:
    def __init__(self, start: datetime) -> None:
        self._now = start

    def now(self) -> datetime:
        return self._now

    def advance(self, minutes: int) -> datetime:
        if type(minutes) is not int or minutes < 0:
            raise ValueError("Advance requires a nonnegative integer")
        self._now += timedelta(minutes=minutes)
        return self._now
