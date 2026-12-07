from collections.abc import Mapping
from typing import Literal

from casos_de_uso.ports import Clock, Message, Notification, NotificationPayload, Notifier, ReservationRepository, State
from dominio.waitlist import OfferStatus


def notify(state: State, campus_id: str, user_id: str, text: str, *, offer_id: str | None = None) -> None:
    state.notifications.append(Message(state.next_id("notice"), Notification(campus_id, user_id, text, offer_id)))


def read_notification(payload: NotificationPayload) -> Notification:
    if isinstance(payload, Notification):
        return payload
    campus_id, user_id, text = payload
    # Older SQLite snapshots store invitation IDs inside the notification text.
    invitation, separator, _ = text.partition(" for ")
    offer_id = invitation.removeprefix("Offer ") if separator and invitation.startswith("Offer offer-") else None
    return Notification(campus_id, user_id, text, offer_id)


class NotificationWorker:
    def __init__(self, repository: ReservationRepository, notifiers: Mapping[str, Notifier], clock: Clock) -> None:
        self.repository = repository
        self.notifiers = notifiers
        self.clock = clock

    def work(self) -> Literal["retry", "dead_letter", "delivered", "superseded"] | None:
        with self.repository.transaction() as state:
            if not state.notifications:
                return None
            message = state.notifications[0]
            notice = read_notification(message.payload)
            if notice.offer_id is not None:
                now = self.clock.now()
                offer = state.offers.get(notice.offer_id)
                if offer is None or offer.status is not OfferStatus.OFFERED or now >= min(offer.expires_at, offer.slot.start):
                    state.audit.append(("offer_notice_superseded", "system", now, notice.offer_id))
                    state.notifications.pop(0)
                    return "superseded"
            result: Literal["dead_letter", "delivered"]
            try:
                self.notifiers[notice.campus_id].send(message.id, notice.user_id, notice.text)
            except ConnectionError:
                message.attempts += 1
                if message.attempts < 3:
                    return "retry"
                state.dead_letters.append(message)
                result = "dead_letter"
            else:
                result = "delivered"
            state.notifications.pop(0)
            return result
