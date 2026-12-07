# PSet 3


## Facade

In PSet 2, `SportsComplexFacade` was the entry point which coordinated all the functionality of the app such as finding courts, making and cancelling reservations, etc. In PSet 3, the HTTP adapter is the entry point. It translates requests and redirects them to focused use case methods such as `Reservations.search`, `book`, `close`, etc.

## Peak Traffic Estimation
12,000 students * (20 availability requests + 1.5 reservations) = 258000 requests on average during peak hour. The peak minute receives 10% of the peak hour traffic, so 258000/10 = 25800 requests, or 25800/60 = 430 requests per second. Since each instance can handle 500 requests per second, one can serve the peak minute. But we want to be able to tolerate faults, so we need an additional instance as a backup in case the other fails to prevent long periods of downtime
   
## Balancing 
Round robin is used for 2 main reasons. First, all instances have equal capacity. Second, the information needed to handle requests is shared by all instances, so the same client doesnt need to hit the same instance during a session. Because of this, evenly distributing requests among healthy instances is a perfectly valid solution. A single load balancer outage would stop routing even with healthy instances. For this, we use redundant load balancers with health checks, so that if one load balancer fails, another one can immediatly take its place. 

## Partition Key
calendar ID is chosen as the partition key for 2 main reasons. First, resource/date lookups are the most common requests. With calendar ID as the key, resource/date lookups target one shard. Second,calendar ID spreads across shards more evenly compared to other keys. If one campus has more available resources it could create a very uneven distribution. The main tradeoff is that Students checking their own reservations and the weelky report have to check multiple shards. Another potential issue is that very popular resources could end up creating hotspots. Adding two campuses only adds new calendar IDs, so it doesnt affect preexisting data unless the shard count changes.

## Replicas

In production, resource availability reads can use a replica on a cache miss when replication lag fits the 30-second freshness budget. Replica lag and time spent in the cache both count toward that budget. The API reads from the primary when a replica is too far behind. Weekly reports use replicas because they can tolerate a short delay. Booking verification and the booking write run in one transaction on the owning primary. A student's reservation list reads from primaries so a confirmed booking appears immediately.

## Cache and CDN

The simulator uses cache-aside with a 30-second TTL. The cache stores available resource IDs keyed by search scope and time slot. A committed booking or cancellation invalidates overlapping entries for the affected resources and their ancestor scopes. Without invalidation, a search could show stale availability until expiry. Booking confirmation always checks the authoritative calendar.

The proposed CDN serves photos and building maps from versioned asset URLs. These assets change infrequently and can be reused across users. The simulator returns their paths as metadata.

### Observer and queues

| Event or operation | Mechanism | Receiver and failure behavior |
|---|---|---|
| A slot becomes occupied after a confirmed booking or administrative block | Observer| The cache subscriber invalidates affected availability entries, and the waitlist subscriber closes any active offer displaced by the change. An offer accepted by the person who just booked is already closed as accepted. |
| A slot is released after a cancellation, administrative void, completion, or the expiry or administrative release of a payment hold | Observer | The cache subscriber invalidates affected entries, and the waitlist subscriber offers the slot to the next requester if it is bookable. |
| A waitlist offer reaches its deadline | Clock-driven check then notification queue for notices | The deadline check expires the offer and advances the waitlist when the slot is bookable. The next dispatch can process an overdue offer if the deadline check was delayed. A delayed invitation is marked superseded if its offer has already closed or expired. |
| A booking confirmation, cancellation, waitlist invitation, expiration, or unavailable notice is ready to send | Notification queue | The notification worker can run on another server and uses the resource campus's email or SMS channel. A provider outage leaves the booking intact. A sendable notice is acknowledged after delivery or moved to the dead-letter queue after three failed attempts. |
| A cancellation outcome or released payment hold needs settlement | Payments queue | The Payments worker can run on another server and receives the reservation ID and outcome. It refunds on-time or administrative cancellations, retains the guarantee for a no-show, and reconciles any charge for a released hold. The outcome stays available if the worker fails before completing it. Stable refund keys prevent duplicate refunds on retry. |
| A personal court booking needs its USD 5 guarantee | Direct payment port call | The booking waits for a successful charge. A lost reply leaves a hold for up to 15 minutes, capped by the slot start and any offer deadline. Retrying uses the same charge key. Expiry and administrative blocks release the hold and queue any recorded charge for reconciliation. |


## REST API contract

Routes marked as `/{v}/` exist both in `/v1/` and `/v2/`

| Method | Route | Body | Possible responses | Idempotent? |
|---|---|---|---|---|
| POST | `/{v}/sesiones` | `user_id`, `password` | `201` token, `401` invalid credentials | No |
| DELETE | `/{v}/sesiones` | Bearer token | `200` signed out, `401` unauthenticated | Yes |
| GET | `/{v}/disponibilidad` | `scope`, slot | `200` resources, `404` unknown scope | Yes |
| GET | `/{v}/reservas` | Bearer token | `200` own reservations | Yes |
| GET | `/{v}/reservas/{id}` | Reservation ID | `200` reservation, `404` missing or inaccessible | Yes |
| POST | `/v1/reservas` | `resource_id`, legacy slot, optional `Idempotency-Key` | `201` confirmed, `402` declined, `403` forbidden, `404` unknown resource, `409` conflict | Yes with an explicit key |
| POST | `/v2/reservas` | `resource_id`, current slot, `Idempotency-Key`, optional `booking_type` | `201` confirmed, `402` declined, `403` forbidden, `404` unknown resource, `409` conflict, `422` key/body mismatch or invalid request | Yes |
| POST | `/{v}/reservas/{id}/cancelar` | Reservation ID | `200` outcome, `403` forbidden, `404` inaccessible, `409` invalid transition | Yes, repeated calls have no side effects |
| POST | `/{v}/reservas/{id}/anular` | Reservation ID, admin token | `200` outcome, `403` forbidden, `404` inaccessible, `409` invalid transition | Yes, repeated calls have no side effects |
| POST | `/{v}/reservas/{id}/completar` | Reservation ID | `200` completed, `404` inaccessible, `409` too early or already closed | Yes, repeated calls have no side effects |
| POST | `/v2/pagos` | `monto_centavos`, `Idempotency-Key` | `201` charged, `402` declined, `422` key/body mismatch or invalid request | Yes |
| POST | `/v2/espera` | `resource_id`, current slot, student or captain token | `201` queue position, `403` administrator account, `404` unknown resource, `409` already waiting or slot free | No. A duplicate active entry is rejected. |
| GET | `/v2/ofertas` | Bearer token | `200` own offers | Yes |
| POST | `/v2/ofertas/{id}/aceptar` | Offer ID, optional `Idempotency-Key` and `booking_type` | `201` confirmed, `402` declined, `403` forbidden, `404` inaccessible, `409` closed or conflict | Yes. The offer ID is the default key. |
| POST | `/v2/recurrentes` | `resource_id`, current slot, `weeks`, optional `equipment` and `notes` | `201` series, `403` forbidden, `404` unknown resource, `409` unavailable with conflicting week numbers | No |
| POST | `/v2/plantillas` | `inicio`, `fin`, `reason`, optional `equipment` | `201` block template ID, `403` forbidden | No |
| POST | `/v2/bloqueos` | `resource_id`, `fecha`, template ID or inline template fields | `201` block applied, `403` forbidden, `404` unknown resource or template, `409` conflict | No |
| POST | `/v2/canchas/{id}` | `parent_id`, `campus_id`, optional court fields | `201` created, `403` forbidden, `422` invalid court or parent | No |
| PATCH | `/v2/canchas/{id}` | Optional `enabled`, `schedule` as weekday and local start/end triples, `photo`, `building_map` | `200` updated, `403` forbidden, `404` unknown court, `422` invalid schedule or fields | Yes |
| DELETE | `/v2/canchas/{id}` | Admin token | `200` disabled, `403` forbidden, `404` unknown court | Yes |
| GET | `/v2/recursos/{id}` | Resource ID | `200` media paths, `404` unknown resource | Yes |
| GET | `/v2/ocupacion` | `week_start`, `campus_id`, admin token | `200` occupied bookings and minutes, `403` forbidden | Yes |


* **Version change:** The change that warranted v2 was the move from an integer hour to an explicit start time and duration. In v1, only the starting hour was specified and it was assumed that the duration of a booking was always 1 hour. In v2, the starting time and duration are both specified.


## Decision traceability

| Decision | Requirement | Alternative considered | Failure prevented | Classes and methods |
|---|---|---|---|---|
| Hexagonal | RNF-17 | Infrastructure calls inside policies | Changing storage or SMS changes domain logic | `Reservations`, repository/clock/notifier/gateway ports |
| Calendar aggregate | RF-23, RF-24, RNF-06, RNF-08, RNF-13 | Check availability in the HTTP handler | Overlaps, a third daily booking, or partial whole-court booking | `ResourceCalendar.reserve`, repository `transaction` |
| Student standing aggregate | RF-19 | Recount this month on each request | Suspension ends early at the month boundary | `StudentStanding.record_no_show`, `check` |
| Guarantee aggregate | RF-28–30, RNF-09 | Store payment status on the reservation | Reservations mutates Payments state or repeats settlement | `Guarantee.settle`, `Payments.work` |
| Waitlist offer transitions | RF-25–27 | Treat a sent message as the offer state | Expired acceptance or an unavailable notice after acceptance | `Offer.close`, `Waitlist`, `Reservations.book` |
| Composite | RF-20, RF-21, RNF-16 | Switch on campus/building/floor type | Adding a wing requires rewriting search | `ResourceGroup.search`, `Resource.search`, `add_university_root` |
| Observer | RF-26, RNF-12 | Calendar calls waitlist and cache directly | Domain depends on concrete observers and observers may see uncommitted changes | `CalendarEventDispatcher.subscribe`, `CalendarEventDispatcher.dispatch`, `Reservations.dispatch` |
| Cache-aside | RNF-01, RNF-12, RNF-13 | Query storage on every search or book against cached data | Read load spikes or stale data confirms a booking | `Reservations.search`, `MemoryAvailabilityCache` |
| Queues | RF-16, RF-30, RNF-10 | Synchronous SMS and settlement in cancellation HTTP | Provider failure turns a successful booking into a client error | `NotificationWorker.work`, `Payments.work` |
| Idempotency | RNF-09, RNF-14 | Keys stored on each API instance | Retries repeat charges or book again after failover | `Idempotency`, `Payments.charge` |
| Versioning | RF-33 | Replace `hora` in place | Older clients cannot reserve courts | `slot_from`, `slot_body` |
| Load balancing | RNF-11 | One API server, or session affinity | Instance failure causes an outage or loses session progress | `LoadBalancer.send` |
| Hash calendar partition key | RNF-18, RNF-13 | Campus-sized shards or user-ID partitioning | Hot campus shards or fan-out for booking verification | Production design, calendar grouping in `ResourceCalendar` |
| Replicas | RNF-11, RNF-12, RNF-15 | All reads on the primary, or all reads on replicas | Read spikes consume write capacity, or recent writes disappear from user views | Production read-routing policy |

