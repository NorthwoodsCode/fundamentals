"""Before: one OrderService does everything, so every change to the shop is a change to it.

Run it:  python3 -m principles.solid.python.before
"""

from dataclasses import dataclass, field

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


# --- the collaborators, each shaped in a way the service will trip over -------------------


class CardProvider:
    """The payment provider's client. In production it talks to the network with a live key."""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key
        self.charges: list[tuple[str, int]] = []

    def charge(self, customer_email: str, amount_cents: int) -> str:
        if customer_email.startswith("declined"):
            raise RuntimeError("card declined")
        self.charges.append((customer_email, amount_cents))
        return f"rcpt-{len(self.charges):04d}"


class Notifier:
    """One interface for every channel, whether or not the channel can do it."""

    def send_email(self, to: str, subject: str, body: str) -> None:
        raise NotImplementedError

    def send_sms(self, to: str, text: str) -> None:
        raise NotImplementedError


class EmailNotifier(Notifier):
    def __init__(self) -> None:
        self.outbox: list[tuple[str, str]] = []

    def send_email(self, to: str, subject: str, body: str) -> None:
        self.outbox.append((to, subject))


class SmsNotifier(Notifier):
    """Has no mail server. It still inherits send_email, so it inherits the exception."""

    def __init__(self) -> None:
        self.texts: list[tuple[str, str]] = []

    def send_sms(self, to: str, text: str) -> None:
        self.texts.append((to, text))


class Inventory:
    def __init__(self, stock: dict[str, int]) -> None:
        self.stock = dict(stock)

    def reserve(self, sku: str, quantity: int) -> None:
        if self.stock.get(sku, 0) < quantity:
            raise RuntimeError(f"out of stock: {sku}")
        self.stock[sku] -= quantity

    def release(self, sku: str, quantity: int) -> None:
        self.stock[sku] += quantity


class DropShipInventory(Inventory):
    """The supplier ships direct, so there is nothing to hold. Release looked 'not applicable'."""

    def reserve(self, sku: str, quantity: int) -> None:
        pass  # the supplier always has it

    def release(self, sku: str, quantity: int) -> None:
        raise RuntimeError("drop-ship stock cannot be released")


# --- the service: pricing, stock, payment, email, audit and wording, all in one place -----


class OrderService:
    def __init__(self, inventory: Inventory, notifier: Notifier) -> None:
        self.inventory = inventory
        self.notifier = notifier
        self.payments = CardProvider(api_key="live-key-from-config")  # built here, not handed in
        self.audit: list[str] = []

    def total_cents(self, order: Order, promo_code: str | None) -> int:
        subtotal = sum(line.subtotal_cents for line in order.lines)
        if promo_code == "WELCOME10":
            return subtotal * 90 // 100
        if promo_code == "BEANS3":
            beans = sum(line.quantity for line in order.lines if line.sku == "beans")
            if beans >= 3:
                return subtotal - 1800
        return subtotal  # the next promo code is another branch here

    def place(self, order: Order, promo_code: str | None = None) -> str:
        total = self.total_cents(order, promo_code)
        for line in order.lines:
            self.inventory.reserve(line.sku, line.quantity)
        try:
            receipt = self.payments.charge(order.customer_email, total)
        except RuntimeError:
            for line in order.lines:
                self.inventory.release(line.sku, line.quantity)  # explodes for drop-ship stock
            raise
        order.status = "paid"
        subject = f"Order {order.order_id} confirmed"
        self.notifier.send_email(order.customer_email, subject, f"Thanks! ${total / 100:.2f}")
        self.audit.append(f"{order.order_id} paid {total} with {receipt}")
        return receipt


def main() -> None:
    order = Order("A-1", "ada@example.com", [OrderLine("mug", 2, 1250)])
    service = OrderService(Inventory({"mug": 5}), EmailNotifier())
    print(f"A-1: receipt={service.place(order)} stock={service.inventory.stock}")

    print("\nA customer who prefers texts gets an SmsNotifier.")
    texter = Order("A-2", "grace@example.com", [OrderLine("mug", 1, 1250)])
    try:
        OrderService(Inventory({"mug": 5}), SmsNotifier()).place(texter)
    except NotImplementedError:
        print(f"  NotImplementedError after the card was charged: status={texter.status}")

    print("\nA drop-shipped SKU and a declined card.")
    lamp = Order("A-3", "declined@example.com", [OrderLine("lamp", 1, 4000)])
    try:
        OrderService(DropShipInventory({}), EmailNotifier()).place(lamp)
    except RuntimeError as exc:
        print(f"  RuntimeError: {exc}  (the real problem was the card)")

    print("\nTo test place() at all, you go through the provider the service built for itself.")
    print(f"  service.payments is a {type(service.payments).__name__} nobody asked for")

    print("\nMarketing wants MUGS2. Finance wants the audit in a file. Support wants refunds.")
    print("  Three teams, three reasons to change, one class. Every edit risks the others' work.")


if __name__ == "__main__":
    main()
