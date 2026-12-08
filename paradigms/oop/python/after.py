"""After: the order owns its rules; the checkout owns the collaborators those rules do not need.

Run it:  python3 -m paradigms.oop.python.after
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class OrderError(Exception):
    """An order, or one of its lines, was asked for something its rules do not allow."""


class Status(StrEnum):
    PENDING = "pending"
    PAID = "paid"
    SHIPPED = "shipped"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price_cents: int

    def __post_init__(self) -> None:
        if self.quantity < 1 or self.unit_price_cents < 0:
            raise OrderError(f"bad line: {self}")

    @property
    def subtotal_cents(self) -> int:
        return self.quantity * self.unit_price_cents


# --- the order: its data plus the rules that keep it valid, and nothing that needs anyone else


class Order:
    """Every way to change an order is a method, and every method checks the rule first.

    There is no setter for status. Callers say what happened (paid, shipped, cancelled) and
    the order decides whether that is allowed from where it is.
    """

    def __init__(self, order_id: str, customer_email: str) -> None:
        self.order_id = order_id
        self.customer_email = customer_email
        self._lines: list[OrderLine] = []
        self._status = Status.PENDING
        self._receipt_id: str | None = None

    @property
    def status(self) -> Status:
        return self._status

    @property
    def lines(self) -> tuple[OrderLine, ...]:
        return tuple(self._lines)  # a copy: nobody appends behind the order's back

    @property
    def total_cents(self) -> int:
        return sum(line.subtotal_cents for line in self._lines)  # one definition for everyone

    @property
    def receipt_id(self) -> str | None:
        return self._receipt_id

    def add_line(self, line: OrderLine) -> None:
        self._require(Status.PENDING, "add a line to")
        self._lines.append(line)

    def ensure_payable(self) -> None:
        """The check `mark_paid` makes, offered up front so a caller can ask before money moves."""
        self._require(Status.PENDING, "pay")
        if not self._lines:
            raise OrderError(f"order {self.order_id} has nothing to pay for")

    def mark_paid(self, receipt_id: str) -> None:
        self.ensure_payable()
        self._receipt_id = receipt_id
        self._status = Status.PAID

    def mark_shipped(self) -> None:
        self._require(Status.PAID, "ship")
        self._status = Status.SHIPPED

    def cancel(self) -> None:
        if self._status is Status.SHIPPED:
            raise OrderError(f"order {self.order_id} has shipped and cannot be cancelled")
        self._status = Status.CANCELLED

    def _require(self, status: Status, verb: str) -> None:
        if self._status is not status:
            raise OrderError(
                f"cannot {verb} order {self.order_id}: it is {self._status}, not {status}"
            )

    def __repr__(self) -> str:
        return (
            f"Order({self.order_id!r}, {self._status}, "
            f"{len(self._lines)} lines, {self.total_cents} cents)"
        )


# --- collaborators: work the order needs done by parts of the shop that are not the order ---


class Payments(Protocol):
    def charge(self, customer_email: str, amount_cents: int) -> str:
        """Charge the customer and return a receipt id."""


class Inventory:
    def __init__(self, stock: dict[str, int]) -> None:
        self.stock = dict(stock)

    def reserve(self, lines: tuple[OrderLine, ...]) -> None:
        for line in lines:
            if self.stock.get(line.sku, 0) < line.quantity:
                raise RuntimeError(f"out of stock: {line.sku}")
        for line in lines:
            self.stock[line.sku] -= line.quantity

    def release(self, lines: tuple[OrderLine, ...]) -> None:
        for line in lines:
            self.stock[line.sku] = self.stock.get(line.sku, 0) + line.quantity


class CardPayments:
    """Stands in for a payment provider. It declines one customer so the demo can show a failure."""

    def __init__(self) -> None:
        self.charges: list[tuple[str, int]] = []

    def charge(self, customer_email: str, amount_cents: int) -> str:
        if customer_email.startswith("declined"):
            raise RuntimeError("card declined")
        self.charges.append((customer_email, amount_cents))
        return f"rcpt-{len(self.charges):04d}"


class Checkout:
    """Knows the shop. Asks the order, reserves stock, takes the money, then tells the order."""

    def __init__(self, inventory: Inventory, payments: Payments) -> None:
        self.inventory = inventory
        self.payments = payments

    def pay(self, order: Order) -> str:
        order.ensure_payable()  # the order's rule, checked before anything moves
        self.inventory.reserve(order.lines)
        try:
            receipt_id = self.payments.charge(order.customer_email, order.total_cents)
            order.mark_paid(receipt_id)
        except Exception:
            self.inventory.release(order.lines)
            raise
        return receipt_id


def main() -> None:
    inventory = Inventory({"mug": 10, "beans": 5})
    checkout = Checkout(inventory, CardPayments())

    order = Order("A-1", "ada@example.com")
    order.add_line(OrderLine("mug", 2, 1250))
    print(f"A-1 placed: {order}")

    print("\nThe warehouse tries to ship it before it is paid.")
    try:
        order.mark_shipped()
    except OrderError as exc:
        print(f"  refused: {exc}")

    print("\nCheckout takes the payment: ask the order, then stock, then the card, then tell it.")
    receipt = checkout.pay(order)
    print(f"  receipt={receipt} status={order.status} stock={inventory.stock}")
    order.mark_shipped()
    print(f"  shipped: {order}")

    print("\nSupport tries to add a line, then to cancel. It shipped an hour ago.")
    try:
        order.add_line(OrderLine("beans", 1, 1800))
    except OrderError as exc:
        print(f"  refused: {exc}")
    try:
        order.cancel()
    except OrderError as exc:
        print(f"  refused: {exc}")

    print("\nA declined card: the stock that was reserved comes back.")
    declined = Order("A-2", "declined@example.com")
    declined.add_line(OrderLine("beans", 5, 1800))
    try:
        checkout.pay(declined)
    except RuntimeError as exc:
        print(f"  {exc}: status={declined.status} stock={inventory.stock}")

    print("\nThe rules live in Order, so every caller gets them whether or not they remembered.")


if __name__ == "__main__":
    main()
