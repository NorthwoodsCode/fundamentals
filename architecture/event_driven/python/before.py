"""Before: an order service that calls every downstream reaction by name.

Run it:  python3 -m architecture.event_driven.python.before
"""

from dataclasses import dataclass, field

# --- a slice of the shop domain (money is integer cents everywhere in this repo) --------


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


# --- everything that has to happen when an order is placed -----------------------------


class InventoryService:
    def __init__(self, stock: dict[str, int]) -> None:
        self.stock = dict(stock)

    def reserve(self, order: Order) -> None:
        for line in order.lines:
            if self.stock.get(line.sku, 0) < line.quantity:
                raise RuntimeError(f"out of stock: {line.sku}")
        for line in order.lines:
            self.stock[line.sku] -= line.quantity


class EmailService:
    def __init__(self) -> None:
        self.outbox: list[tuple[str, str]] = []
        self.down = False  # flip to simulate an SMTP outage

    def send_confirmation(self, order: Order) -> None:
        if self.down:
            raise ConnectionError("smtp unreachable")
        body = f"Order {order.order_id} confirmed: {dollars(order.total_cents)}"
        self.outbox.append((order.customer_email, body))


class Warehouse:
    def __init__(self) -> None:
        self.pick_tickets: list[tuple[str, list[tuple[str, int]]]] = []

    def create_pick_ticket(self, order: Order) -> None:
        picks = [(line.sku, line.quantity) for line in order.lines]
        self.pick_tickets.append((order.order_id, picks))


class AnalyticsService:
    def __init__(self) -> None:
        self.orders = 0
        self.revenue_cents = 0

    def record_sale(self, order: Order) -> None:
        self.orders += 1
        self.revenue_cents += order.total_cents


# --- the order service, which has to know all of them ----------------------------------


class OrderService:
    """Placing an order means knowing every reaction to it, by name, in order."""

    def __init__(
        self,
        inventory: InventoryService,
        email: EmailService,
        warehouse: Warehouse,
        analytics: AnalyticsService,
    ) -> None:
        self.inventory = inventory
        self.email = email
        self.warehouse = warehouse
        self.analytics = analytics
        self.placed: dict[str, Order] = {}

    def place_order(self, order: Order) -> None:
        if not order.lines:
            raise ValueError("an order needs at least one line")
        self.inventory.reserve(order)
        self.placed[order.order_id] = order
        # Every new reaction is another line here, another constructor argument,
        # and another fake in every test that builds an OrderService.
        self.email.send_confirmation(order)
        self.warehouse.create_pick_ticket(order)
        self.analytics.record_sale(order)


def main() -> None:
    inventory = InventoryService({"mug": 10, "beans": 5})
    email, warehouse, analytics = EmailService(), Warehouse(), AnalyticsService()
    orders = OrderService(inventory, email, warehouse, analytics)

    orders.place_order(Order("A-1", "ada@example.com", [OrderLine("mug", 2, 1250)]))
    print(
        f"A-1 placed. stock={inventory.stock} emails={len(email.outbox)} "
        f"pick_tickets={len(warehouse.pick_tickets)} revenue={dollars(analytics.revenue_cents)}"
    )

    print("\nSMTP goes down.")
    email.down = True
    try:
        orders.place_order(Order("A-2", "grace@example.com", [OrderLine("beans", 1, 1800)]))
    except ConnectionError as exc:
        print(f"A-2 failed with {exc!r}. The customer sees an error, and yet:")
        print(f"  stock was already taken: {inventory.stock}")
        print(f"  the order is on file as placed: {sorted(orders.placed)}")
        print(f"  the warehouse never heard of it: {len(warehouse.pick_tickets)} pick ticket(s)")
        print("  A notification problem became a sales problem and a data problem.")


if __name__ == "__main__":
    main()
