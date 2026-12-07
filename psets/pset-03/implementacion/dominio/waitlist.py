from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from dominio.errors import RuleError
from dominio.time_slot import TimeSlot


class OfferStatus(StrEnum):
    OFFERED = "offered"
    ACCEPTED = "accepted"
    EXPIRED = "expired"
    UNAVAILABLE = "unavailable"



@dataclass(frozen=True)
class Offer:
    id: str
    user_id: str
    resource_id: str
    slot: TimeSlot
    expires_at: datetime
    status: OfferStatus = OfferStatus.OFFERED

    def __post_init__(self) -> None:
        if not isinstance(self.status, OfferStatus):
            raise ValueError("Offer status must be an OfferStatus")

    def close(self, outcome: OfferStatus) -> Offer:
        if self.status != OfferStatus.OFFERED:
            raise RuleError("Offer is already closed")
        return replace(self, status=outcome)

