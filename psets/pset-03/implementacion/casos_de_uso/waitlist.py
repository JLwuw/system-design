from collections.abc import Callable
from datetime import datetime, timedelta

from casos_de_uso.calendar_events import CalendarChange
from casos_de_uso.notifications import notify
from casos_de_uso.ports import State, WaitlistKey
from dominio.resource import Resource
from dominio.resource_calendar import CalendarEventKind
from dominio.time_slot import TimeSlot
from dominio.waitlist import Offer, OfferStatus


class Waitlist:
    def __init__(self, available: Callable[[State, Resource, TimeSlot], bool]) -> None:
        self.available = available

    def advance(self, state: State, key: WaitlistKey, now: datetime) -> None:
        resource_id, slot = key
        if key in state.active_offers or not state.waitlists.get(key) or slot.start <= now:
            return
        resource = state.nodes[resource_id]
        assert isinstance(resource, Resource)
        if not self.available(state, resource, slot):
            return
        user_id = state.waitlists[key].pop(0)
        offer = Offer(state.next_id("offer"), user_id, resource_id, slot, now + timedelta(minutes=15))
        state.offers[offer.id] = offer
        state.active_offers[key] = offer.id
        notify(state, resource.campus_id, user_id, f"Offer {offer.id} for {resource_id}", offer_id=offer.id)

    def close(self, state: State, offer: Offer, status: OfferStatus) -> None:
        state.offers[offer.id] = offer.close(status)
        state.active_offers.pop((offer.resource_id, offer.slot))
        if status != OfferStatus.ACCEPTED:
            text = "Offer expired" if status == OfferStatus.EXPIRED else "Slot no longer available"
            resource = state.nodes[offer.resource_id]
            assert isinstance(resource, Resource)
            notify(state, resource.campus_id, offer.user_id, text)

    def expire(self, state: State, now: datetime) -> None:
        accepting = {offer_id for _, offer_id in state.pending.values()}
        for key, offer_id in tuple(state.active_offers.items()):
            offer = state.offers[offer_id]
            if now >= min(offer.expires_at, offer.slot.start) and offer_id not in accepting:
                self.close(state, offer, OfferStatus.EXPIRED)
                self.advance(state, key, now)

    def on_calendar_event(self, state: State, change: CalendarChange) -> None:
        event = change.event
        for key in tuple(state.waitlists):
            resource_id, slot = key
            if resource_id not in change.related_resources or not slot.overlaps(event.slot):
                continue
            offer_id = state.active_offers.get(key)
            if (event.kind == CalendarEventKind.OCCUPIED and offer_id is not None
                    and not any(accepting == offer_id for _, accepting in state.pending.values())):
                self.close(state, state.offers[offer_id], OfferStatus.UNAVAILABLE)
            if event.kind == CalendarEventKind.RELEASED:
                self.advance(state, key, change.dispatched_at)
