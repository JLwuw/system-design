from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from dominio.reservation import ReservationStatus


class Currency(StrEnum):
    USD = "USD"



class GuaranteeStatus(StrEnum):
    CHARGED = "charged"
    REFUNDED = "refunded"
    RETAINED = "retained"



@dataclass(frozen=True)
class Money:
    cents: int
    currency: Currency = Currency.USD

    def __post_init__(self) -> None:
        if type(self.cents) is not int or self.cents <= 0 or self.currency is not Currency.USD:
            raise ValueError("Money requires positive integer USD cents")



@dataclass(frozen=True)
class Guarantee:
    reservation_id: str
    amount: Money
    status: GuaranteeStatus = GuaranteeStatus.CHARGED

    def __post_init__(self) -> None:
        if not isinstance(self.status, GuaranteeStatus):
            raise ValueError("Guarantee status must be a GuaranteeStatus")

    def settle(self, outcome: ReservationStatus) -> Guarantee:
        if self.status != GuaranteeStatus.CHARGED:
            return self
        return replace(self, status=GuaranteeStatus.RETAINED if outcome == ReservationStatus.NO_SHOW else GuaranteeStatus.REFUNDED)

