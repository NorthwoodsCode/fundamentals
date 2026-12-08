"""After: five boundaries, one per letter, and an OrderPlacer that only places orders.

Run it:  python3 -m principles.solid.python.after
"""

from dataclasses import dataclass, field
from typing import Protocol

# --- the slice of the shop domain this needs (money is integer cents) --------------------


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
    status: str = "pending"


# --- O: pricing is open to new rules and closed to edits ----------------------------------


class DiscountRule(Protocol):
    def discount_cents(self, order: Order) -> int: ...


@dataclass(frozen=True)
class PercentOff:
    percent: int

    def discount_cents(self, order: Order) -> int:
        return sum(line.subtotal_cents for line in order.lines) * self.percent // 100


@dataclass(frozen=True)
class FreeUnit:
    sku: str
    min_quantity: int

    def discount_cents(self, order: Order) -> int:
        mine = [line for line in order.lines if line.sku == self.sku]
        if sum(line.quantity for line in mine) < self.min_quantity:
            return 0
        return min(line.unit_price_cents for line in mine)


# --- S: pricing changes when pricing changes, and nothing else lives here -----------------


class Pricing:
    def __init__(self, promo_codes: dict[str, DiscountRule]) -> None:
        self.promo_codes = promo_codes

    def total_cents(self, order: Order, promo_code: str | None) -> int:
        subtotal = sum(line.subtotal_cents for line in order.lines)
        rule = self.promo_codes.get(promo_code or "")
        return subtotal - min(rule.discount_cents(order) if rule else 0, subtotal)


# --- L: a subtype keeps every promise of its base class ------------------------------------


class Inventory:
    """The contract: reserve raises if it cannot; release after a reserve always succeeds."""

    def __init__(self, stock: dict[str, int]) -> None:
        self.stock = dict(stock)

    def reserve(self, lines: list[OrderLine]) -> None:
        for line in lines:
            if self.stock.get(line.sku, 0) < line.quantity:
                raise RuntimeError(f"out of stock: {line.sku}")
        for line in lines:
            self.stock[line.sku] -= line.quantity

    def release(self, lines: list[OrderLine]) -> None:
        for line in lines:
            self.stock[line.sku] = self.stock.get(line.sku, 0) + line.quantity


class DropShipInventory(Inventory):
    """The supplier always has it, so reserve and release both succeed and hold nothing."""

    def reserve(self, lines: list[OrderLine]) -> None:
        pass

    def release(self, lines: list[OrderLine]) -> None:
        pass


# --- I: one small interface per capability, so a phone never pretends to be a mailbox -----


class EmailSender(Protocol):
    def send_email(self, to: str, subject: str, body: str) -> None: ...


class SmsSender(Protocol):
    def send_sms(self, to: str, text: str) -> None: ...


class Mailbox:
    def __init__(self) -> None:
        self.outbox: list[tuple[str, str]] = []

    def send_email(self, to: str, subject: str, body: str) -> None:
        self.outbox.append((to, subject))


class Phone:
    def __init__(self) -> None:
        self.texts: list[tuple[str, str]] = []

    def send_sms(self, to: str, text: str) -> None:
        self.texts.append((to, text))


# --- D: the placer depends on abstractions and is handed the concrete ones -----------------


class PaymentGateway(Protocol):
    def charge(self, customer_email: str, amount_cents: int) -> str: ...


class CardProvider:
    """The real client, built once at the composition root with the key from config."""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key
        self.charges: list[tuple[str, int]] = []

    def charge(self, customer_email: str, amount_cents: int) -> str:
        if customer_email.startswith("declined"):
            raise RuntimeError("card declined")
        self.charges.append((customer_email, amount_cents))
        return f"rcpt-{len(self.charges):04d}"


class AuditLog:
    def __init__(self) -> None:
        self.entries: list[str] = []

    def record(self, entry: str) -> None:
        self.entries.append(entry)


class OrderPlacer:
    """Changes only when the steps of placing an order change. Everything else is handed in."""

    def __init__(
        self,
        pricing: Pricing,
        inventory: Inventory,
        payments: PaymentGateway,
        mail: EmailSender,
        audit: AuditLog,
    ) -> None:
        self.pricing = pricing
        self.inventory = inventory
        self.payments = payments
        self.mail = mail
        self.audit = audit

    def place(self, order: Order, promo_code: str | None = None) -> str:
        total = self.pricing.total_cents(order, promo_code)
        self.inventory.reserve(order.lines)
        try:
            receipt = self.payments.charge(order.customer_email, total)
        except Exception:
            self.inventory.release(order.lines)  # safe for every Inventory, by contract
            raise
        order.status = "paid"
        subject = f"Order {order.order_id} confirmed"
        self.mail.send_email(order.customer_email, subject, f"Thanks! ${total / 100:.2f}")
        self.audit.record(f"{order.order_id} paid {total} with {receipt}")
        return receipt


def main() -> None:
    pricing = Pricing({"WELCOME10": PercentOff(10), "BEANS3": FreeUnit("beans", 3)})
    mail, audit = Mailbox(), AuditLog()
    card = CardProvider("live-key-from-config")  # the one place that knows about the key
    placer = OrderPlacer(pricing, Inventory({"mug": 5}), card, mail, audit)
    order = Order("A-1", "ada@example.com", [OrderLine("mug", 2, 1250)])
    receipt = placer.place(order, "WELCOME10")
    print(f"A-1: receipt={receipt} emails={len(mail.outbox)} audit={audit.entries}")

    print("\nA drop-shipped SKU and a declined card: the real error comes through.")
    drop_ship = OrderPlacer(pricing, DropShipInventory({}), card, mail, audit)
    lamp = Order("A-2", "declined@example.com", [OrderLine("lamp", 1, 4000)])
    try:
        drop_ship.place(lamp)
    except RuntimeError as exc:
        print(f"  RuntimeError: {exc}  status={lamp.status}")

    print("\nMarketing wants MUGS2. That is a new table entry, not an edit to the placer.")

    @dataclass(frozen=True)
    class PercentOffSku:
        sku: str
        min_quantity: int
        percent: int

        def discount_cents(self, order: Order) -> int:
            mine = [line for line in order.lines if line.sku == self.sku]
            if sum(line.quantity for line in mine) < self.min_quantity:
                return 0
            return sum(line.subtotal_cents for line in mine) * self.percent // 100

    pricing.promo_codes["MUGS2"] = PercentOffSku("mug", 2, 10)
    print(f"  A-1 again with MUGS2: total={pricing.total_cents(order, 'MUGS2')}")

    print("\nA test wants to place an order with no card provider at all.")

    class FreeForTesting:
        def charge(self, customer_email: str, amount_cents: int) -> str:
            return "free"

    stock = Inventory({"mug": 5})
    test_placer = OrderPlacer(pricing, stock, FreeForTesting(), Mailbox(), AuditLog())
    grace = Order("A-3", "grace@example.com", [OrderLine("mug", 1, 1250)])
    print(f"  receipt={test_placer.place(grace)}")

    print("\nEach class has one reason to change. The placer has not changed since the first run.")


if __name__ == "__main__":
    main()
