from casos_de_uso.ports import PaymentGateway, ReservationRepository, State
from dominio.errors import RuleError
from dominio.guarantee import Guarantee, GuaranteeStatus, Money


class Payments:
    def __init__(self, repository: ReservationRepository, gateway: PaymentGateway) -> None:
        self.repository = repository
        self.gateway = gateway

    def charge(self, state: State, reservation_id: str, amount: Money) -> Guarantee:
        existing = state.guarantees.get(reservation_id)
        if existing is not None:
            if existing.amount != amount:
                raise RuleError("Guarantee already exists with a different amount", 422)
            return existing
        self.gateway.charge(f"charge:{reservation_id}", amount)
        guarantee = Guarantee(reservation_id, amount)
        state.guarantees[reservation_id] = guarantee
        return guarantee

    def work(self) -> bool:
        with self.repository.transaction() as state:
            if not state.cancellations:
                return False
            message = state.cancellations[0]
            reservation_id, outcome = message.payload
            guarantee = state.guarantees.get(reservation_id)
            if guarantee is None:
                amount = self.gateway.charged_amount(f"charge:{reservation_id}")
                if amount is not None:
                    guarantee = Guarantee(reservation_id, amount)
            if guarantee is not None and guarantee.status == GuaranteeStatus.CHARGED:
                settled = guarantee.settle(outcome)
                if settled.status == GuaranteeStatus.REFUNDED:
                    self.gateway.refund(f"refund:{reservation_id}", f"charge:{reservation_id}", guarantee.amount)
                state.guarantees[reservation_id] = settled
            state.cancellations.pop(0)
            return True
