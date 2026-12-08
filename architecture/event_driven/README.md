<!-- status: done -->
# Event-driven architecture

> Components publish facts about what happened; whoever cares subscribes. The code that did the work never has to know who is listening.

## The problem

When a customer places an order, several unrelated things should happen. The warehouse needs a pick ticket, the customer gets a confirmation email, analytics counts the revenue, and next quarter someone will want loyalty points. The obvious design puts all of that inside `OrderService.place_order`, and it works right up until it doesn't:

- Every new reaction means editing `OrderService`, adding a constructor argument, and updating every test that builds one.
- `OrderService` can only be tested with a fake for every downstream service, even in a test that is only about stock levels.
- The reactions are sequenced by accident. Email before analytics is not a business rule; it is the order someone typed them in.
- One failing reaction fails the whole operation, and usually half way through. If SMTP is down, customers cannot buy things, and the orders that did get written are in a state nobody designed.

## Before

[python/before.py](python/before.py): `OrderService` takes `InventoryService`, `EmailService`, `Warehouse` and `AnalyticsService`, and calls each one by name after saving the order.

The test file shows the cost. `CoupledOrderServiceTests.setUp` builds three mocks before it can check anything, and `test_an_email_outage_fails_the_order` proves that a notification problem blocks sales and leaves stock reserved for an order the customer was told failed.

## After

[python/after.py](python/after.py) makes three changes:

1. An `OrderPlaced` event: a frozen dataclass holding a snapshot of the order. Past tense, because it records something that already happened. Immutable, because many subscribers will read it and none of them should be able to change it for the others.
2. An `EventBus` with `subscribe(event_type, handler)` and `publish(event)`. Synchronous, in-process, about twenty lines. A message broker has the same shape with a network in the middle.
3. `OrderService` now depends on `Inventory` and the bus. It still reserves stock itself, because an order that cannot be fulfilled should not be accepted, and that decision belongs in the command path. Then it publishes one event and is done.

What did not change: the email, warehouse and analytics code. Each gained an `on_order_placed` method and got subscribed at the composition root in `main()`. `LoyaltyProgram` and `AuditLog` were added afterwards without touching `OrderService` at all, and `AuditLog` subscribes to the base `Event` class so it will see every event the shop ever publishes.

Because the bus isolates each handler, an email outage is now a logged error rather than a failed sale. `test_an_email_outage_does_not_fail_the_order` is the mirror image of the earlier test, and `DecoupledOrderServiceTests` as a whole uses no mocks.

```
before                                        after
------                                        -----
place_order --+-> inventory.reserve           place_order --+-> inventory.reserve
              +-> email.send_confirmation                   +-> bus.publish(OrderPlaced)
              +-> warehouse.create_pick_ticket                    |
              +-> analytics.record_sale                           +-> email.on_order_placed
                                                                  +-> warehouse.on_order_placed
                                                                  +-> analytics.on_order_placed
                                                                  +-> loyalty.on_order_placed   (added later)
                                                                  +-> audit.record              (subscribed to Event)
```

## When to use it

- Several independent reactions to one fact, especially when the list keeps growing. Order placed, payment captured, shipment delivered, account closed.
- The publisher must not fail or slow down because a consumer did. Notifications, analytics, search indexing, cache invalidation, webhooks.
- Teams or services that should ship independently. The event is the contract; nobody has to coordinate a deploy to add a consumer.
- You want an audit trail or replay almost for free. The events are the history.

## When not to use it

- The caller needs the result. Payment authorisation is not a reaction to an order, it is a precondition for one. That is a request and a response, not an event.
- Invariants. Anything that must succeed for the operation to be valid belongs in the command, which is why `Inventory` stayed a direct dependency instead of becoming a subscriber.
- A linear workflow with two or three steps that will never grow. A function calling three functions is easier to read than a bus, and readability is exactly what this pattern spends.
- Scripts and small tools. The bus costs nothing in lines, but it costs every reader a search for "who handles this?".

## Tradeoffs

- **Local readability for extensibility.** In `before.py` you read `place_order` and know everything that happens. In `after.py` you have to find the subscribers. Keep subscriptions in one obvious place, the composition root, to limit the damage.
- **Ordering stops being a promise.** This bus calls handlers in subscription order, but as soon as you move to a broker or a thread pool, that is gone. If two reactions depend on each other, they are one reaction.
- **Failure handling moves to the edges.** The publisher cannot retry on a subscriber's behalf. Each handler needs its own policy: ignore, log, retry, dead-letter. The `on_error` hook is where that starts.
- **Delivery semantics appear the moment you leave the process.** At-least-once delivery means every handler must be idempotent. Exactly-once is a marketing term.
- **Events are a public API.** Renaming a field on `OrderPlaced` breaks every subscriber, including the ones you do not know about. Version events like any other contract.
- **Debugging needs tooling.** A stack trace no longer tells the whole story. Correlation IDs and an audit log pay for themselves early.

## Run it

```bash
python3 -m architecture.event_driven.python.before
python3 -m architecture.event_driven.python.after
python3 -m unittest architecture.event_driven.python.test_event_driven -v
```

## Related

- [Learning How to Learn: event-driven exercise](../../learning/learning_how_to_learn/README.md#event-driven-architecture) adds recall practice and an order-cancellation challenge.
- Observer (planned, `patterns/observer/`) is the same idea at object scale: one subject, its observers, no bus. Event-driven architecture is Observer with the subject replaced by infrastructure.
- Pub/sub (planned, `architecture/pub_sub/`) is the transport this grows into. The bus becomes a broker and the handlers become processes.
- CQRS (planned, `architecture/cqrs/`) uses events like `OrderPlaced` to keep a separate read model up to date.
- Dependency inversion (planned, `principles/solid/`) is what the bus does for `OrderService`: it depends on an abstraction instead of on the concrete reactions.
