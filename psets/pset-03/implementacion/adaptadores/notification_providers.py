from datetime import time

from dominio.resource import CampusHours


class SimulatedNotifier:
    def __init__(self, channel: str) -> None:
        self.channel = channel
        self.up = True
        self.delivered: dict[str, tuple[str, str, str]] = {}

    def send(self, message_id: str, user_id: str, message: str) -> None:
        if not self.up:
            raise ConnectionError(f"{self.channel} unavailable")
        self.delivered.setdefault(message_id, (self.channel, user_id, message))


class NorthCampusFactory:
    def build(self) -> tuple[CampusHours, SimulatedNotifier]:
        return CampusHours(time(6), time(22)), SimulatedNotifier("institutional email")


class SouthCampusFactory:
    def build(self) -> tuple[CampusHours, SimulatedNotifier]:
        return CampusHours(time(7), time(23)), SimulatedNotifier("SMS")
