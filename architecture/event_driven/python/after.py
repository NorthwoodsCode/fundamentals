"""After: the order service publishes one fact, and everything else subscribes to it.

Run it:  python3 -m architecture.event_driven.python.after
"""

import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

log = logging.getLogger(__name__)

# --- the same slice of the shop domain as before.py (money is integer cents) -----------


@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price_cents: int

    @property
    def subtotal_cents(self) -> int:
        return self.quantity * self.unit_price_cents


@dataclass
class Order:
    order_id: str
    customer_email: str
    lines: list[OrderLine] = field(default_factory=list)

    @property
    def total_cents(self) -> int:
        return sum(line.subtotal_cents for line in self.lines)


def dollars(cents: int) -> str:
    return f"${cents / 100:,.2f}"


# --- events: immutable facts, named in the past tense ----------------------------------


class Event:
    """Marker base class. Subscribe to it to receive every event (see AuditLog)."""


@dataclass(frozen=True)
class OrderPlaced(Event):
    order_id: str
    customer_email: str
    lines: tuple[OrderLine, ...]
    total_cents: int


# --- the bus ----------------------------------------------------------------------------

Handler = Callable[[Any], None]
ErrorHook = Callable[[Event, Handler, Exception], None]


def log_error(event: Event, handler: Handler, exc: Exception) -> None:
    name = getattr(handler, "__qualname__", repr(handler))
    log.error("%s failed on %s: %r", name, type(event).__name__, exc)


class EventBus:
    """Synchronous and in-process. A message broker has the same shape with a network in it."""

    def __init__(self, on_error: ErrorHook = log_error) -> None:
        self._handlers: dict[type, list[Handler]] = defaultdict(list)
        self._on_error = on_error

    def subscribe[E: Event](self, event_type: type[E], handler: Callable[[E], None]) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: Event) -> None:
        for event_type in type(event).__mro__:  # OrderPlaced, then Event, then object
            for handler in list(self._handlers.get(event_type, ())):
                try:
                    handler(event)
                except Exception as exc:  # one bad subscriber must not sink the rest
                    self._on_error(event, handler, exc)


# --- the reactions. Each one knows the event. None of them knows OrderService. ----------


class Inventory:
    """Still a direct dependency: an order we cannot fulfil must not be accepted at all."""

    def __init__(self, stock: dict[str, int]) -> None:
        self.stock = dict(stock)

    def reserve(self, lines: list[OrderLine]) -> None:
        for line in lines:
            if self.stock.get(line.sku, 0) < line.quantity:
                raise RuntimeError(f"out of stock: {line.sku}")
        for line in lines:
            self.stock[line.sku] -= line.quantity


class EmailService:
    def __init__(self) -> None:
        self.outbox: list[tuple[str, str]] = []
        self.down = False  # flip to simulate an SMTP outage

    def on_order_placed(self, event: OrderPlaced) -> None:
        if self.down:
            raise ConnectionError("smtp unreachable")
        body = f"Order {event.order_id} confirmed: {dollars(event.total_cents)}"
        self.outbox.append((event.customer_email, body))


class Warehouse:
    def __init__(self) -> None:
        self.pick_tickets: list[tuple[str, list[tuple[str, int]]]] = []

    def on_order_placed(self, event: OrderPlaced) -> None:
        picks = [(line.sku, line.quantity) for line in event.lines]
        self.pick_tickets.append((event.order_id, picks))


class Analytics:
    def __init__(self) -> None:
        self.orders = 0
        self.revenue_cents = 0

    def on_order_placed(self, event: OrderPlaced) -> None:
        self.orders += 1
        self.revenue_cents += event.total_cents


class LoyaltyProgram:
    """Added a quarter later. OrderService has never heard of it."""

    def __init__(self) -> None:
        self.points: dict[str, int] = defaultdict(int)

    def on_order_placed(self, event: OrderPlaced) -> None:
        self.points[event.customer_email] += event.total_cents // 100  # a point per dollar


class AuditLog:
    """Subscribes to the base class, so it sees every event the shop will ever publish."""

    def __init__(self) -> None:
        self.entries: list[str] = []

    def record(self, event: Event) -> None:
        self.entries.append(repr(event))


# --- the order service: depends on what it needs to decide, not on who cares -------------


class OrderService:
    def __init__(self, inventory: Inventory, bus: EventBus) -> None:
        self.inventory = inventory
        self.bus = bus
        self.placed: dict[str, Order] = {}

    def place_order(self, order: Order) -> OrderPlaced:
        if not order.lines:
            raise ValueError("an order needs at least one line")
        self.inventory.reserve(order.lines)  # part of accepting the order, so it stays here
        self.placed[order.order_id] = order
        event = OrderPlaced(
            order.order_id, order.customer_email, tuple(order.lines), order.total_cents
        )
        self.bus.publish(event)  # who reacts, and how many of them, is not this class's problem
        return event


def main() -> None:
    def report(event: Event, handler: Handler, exc: Exception) -> None:
        print(f"  [error log] {handler.__qualname__} failed on {type(event).__name__}: {exc!r}")

    bus = EventBus(on_error=report)
    inventory = Inventory({"mug": 10, "beans": 5})
    email, warehouse, analytics = EmailService(), Warehouse(), Analytics()
    bus.subscribe(OrderPlaced, email.on_order_placed)
    bus.subscribe(OrderPlaced, warehouse.on_order_placed)
    bus.subscribe(OrderPlaced, analytics.on_order_placed)
    orders = OrderService(inventory, bus)

    orders.place_order(Order("A-1", "ada@example.com", [OrderLine("mug", 2, 1250)]))
    print(
        f"A-1 placed. stock={inventory.stock} emails={len(email.outbox)} "
        f"pick_tickets={len(warehouse.pick_tickets)} revenue={dollars(analytics.revenue_cents)}"
    )

    print("\nA quarter later: loyalty points and an audit log. OrderService is untouched.")
    loyalty, audit = LoyaltyProgram(), AuditLog()
    bus.subscribe(OrderPlaced, loyalty.on_order_placed)
    bus.subscribe(Event, audit.record)
    orders.place_order(Order("A-2", "ada@example.com", [OrderLine("beans", 1, 1800)]))
    print(f"A-2 placed. points={dict(loyalty.points)}")
    print(f"  audit: {audit.entries[-1]}")

    print("\nSMTP goes down.")
    email.down = True
    orders.place_order(Order("A-3", "grace@example.com", [OrderLine("mug", 1, 1250)]))
    print(
        f"A-3 placed anyway. emails={len(email.outbox)} pick_tickets={len(warehouse.pick_tickets)} "
        f"orders_counted={analytics.orders}"
    )
    print("  The outage is an error for the email team to look at, not a failed sale.")


if __name__ == "__main__":
    main()
