"""Before: an order is a dict, and the rules about it live wherever someone last needed them.

Run it:  python3 -m paradigms.oop.python.before
"""

from typing import Any

# --- an order is a dict. Any code anywhere can read or write any key. --------------------

Order = dict[str, Any]


def new_order(order_id: str, customer_email: str) -> Order:
    return {"id": order_id, "email": customer_email, "lines": [], "status": "pending"}


def add_line(order: Order, sku: str, quantity: int, unit_price_cents: int) -> None:
    order["lines"].append({"sku": sku, "quantity": quantity, "unit_price_cents": unit_price_cents})


def total_cents(order: Order) -> int:
    return sum(line["quantity"] * line["unit_price_cents"] for line in order["lines"])


# --- checkout, written by the payments team ----------------------------------------------


def pay(order: Order, card: str) -> str:
    if order["status"] != "pending":
        raise ValueError(f"order {order['id']} is {order['status']}, not pending")
    if not order["lines"]:
        raise ValueError("nothing to pay for")
    receipt = f"rcpt-{card[-4:]}-{total_cents(order)}"
    order["status"] = "paid"
    order["receipt"] = receipt
    return receipt


# --- the warehouse, written a month later by someone else --------------------------------


def ship(order: Order) -> None:
    order["status"] = "shipped"  # nobody told this function that "paid" exists


# --- the receipt printer, written by a third person ----------------------------------------


def receipt_text(order: Order) -> str:
    amount = sum(line["unit_price_cents"] for line in order["lines"])  # forgot the quantity
    return f"Order {order['id']}: ${amount / 100:.2f} ({order['status']})"


# --- customer support, who needs to cancel things ------------------------------------------


def cancel(order: Order) -> None:
    order["status"] = "cancelled"  # even if it shipped this morning


def main() -> None:
    order = new_order("A-1", "ada@example.com")
    add_line(order, "mug", 2, 1250)
    print(f"A-1 placed: total={total_cents(order)} status={order['status']}")

    print("\nThe warehouse ships whatever it is handed.")
    ship(order)
    print(f"  shipped an unpaid order: status={order['status']} receipt={order.get('receipt')}")

    print("\nSupport adds a line to make up for it, then cancels. It shipped an hour ago.")
    add_line(order, "beans", 1, 1800)
    cancel(order)
    print(f"  lines={len(order['lines'])} status={order['status']}")

    print("\nFinance prints the receipt.")
    print(f"  total_cents says {total_cents(order)}, receipt_text says {receipt_text(order)!r}")

    print("\nFour functions, four opinions about what an order is. The dict agrees with each.")


if __name__ == "__main__":
    main()
