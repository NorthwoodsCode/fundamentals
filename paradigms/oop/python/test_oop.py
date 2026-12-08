"""Tests for both versions.

DictOrderTests can only document the damage. There is no object to stop a caller, so each test
records something that happens to work until someone writes a fifth function.
"""

import contextlib
import io
import unittest

from . import after, before


class DictOrderTests(unittest.TestCase):
    """Every rule is a convention. A test can check a function follows it, not that it holds."""

    def setUp(self) -> None:
        self.order = before.new_order("A-1", "ada@example.com")
        before.add_line(self.order, "mug", 2, 1250)

    def test_pay_checks_the_rules_it_knows_about(self) -> None:
        before.pay(self.order, "4242")
        with self.assertRaises(ValueError):
            before.pay(self.order, "4242")

    def test_but_ship_does_not_know_about_paid(self) -> None:
        before.ship(self.order)
        self.assertEqual(self.order["status"], "shipped", "an unpaid order shipped")

    def test_and_nothing_stops_a_paid_order_from_growing(self) -> None:
        before.pay(self.order, "4242")
        before.add_line(self.order, "beans", 1, 1800)
        self.assertEqual(before.total_cents(self.order), 4300, "the customer paid 2500")

    def test_two_functions_disagree_about_the_total(self) -> None:
        self.assertEqual(before.total_cents(self.order), 2500)
        self.assertIn("$12.50", before.receipt_text(self.order), "the receipt forgot the quantity")

    def test_anyone_can_write_any_key(self) -> None:
        self.order["status"] = "shipped"  # no function was even called
        self.order["lines"] = "oops"
        with self.assertRaises(TypeError):
            before.total_cents(self.order)


def line(sku: str = "mug", quantity: int = 2, unit_price_cents: int = 1250) -> after.OrderLine:
    return after.OrderLine(sku, quantity, unit_price_cents)


def pending_order(order_id: str = "A-1", email: str = "ada@example.com") -> after.Order:
    order = after.Order(order_id, email)
    order.add_line(line())
    return order


class OrderTests(unittest.TestCase):
    """The rules hold no matter who is calling, because there is no other way in."""

    def test_total_has_one_definition(self) -> None:
        order = pending_order()
        order.add_line(line("beans", 1, 1800))
        self.assertEqual(order.total_cents, 4300)

    def test_state_and_lines_cannot_be_written_from_outside(self) -> None:
        order = pending_order()
        with self.assertRaises(AttributeError):
            order.status = after.Status.SHIPPED  # type: ignore[misc]
        with self.assertRaises(AttributeError):
            order.lines = ()  # type: ignore[misc]
        self.assertIs(order.status, after.Status.PENDING)

    def test_cannot_ship_before_paying(self) -> None:
        order = pending_order()
        with self.assertRaises(after.OrderError):
            order.mark_shipped()
        self.assertIs(order.status, after.Status.PENDING)

    def test_cannot_pay_for_nothing(self) -> None:
        with self.assertRaises(after.OrderError):
            after.Order("A-2", "ada@example.com").mark_paid("rcpt-0001")

    def test_a_paid_order_cannot_grow(self) -> None:
        order = pending_order()
        order.mark_paid("rcpt-0001")
        with self.assertRaises(after.OrderError):
            order.add_line(line("beans", 1, 1800))
        self.assertEqual(order.total_cents, 2500)

    def test_a_shipped_order_cannot_be_cancelled(self) -> None:
        order = pending_order()
        order.mark_paid("rcpt-0001")
        order.mark_shipped()
        with self.assertRaises(after.OrderError):
            order.cancel()
        self.assertIs(order.status, after.Status.SHIPPED)

    def test_pending_and_paid_orders_can_be_cancelled(self) -> None:
        pending = pending_order()
        pending.cancel()
        paid = pending_order("A-2")
        paid.mark_paid("rcpt-0001")
        paid.cancel()
        self.assertEqual([pending.status, paid.status], [after.Status.CANCELLED] * 2)

    def test_a_bad_line_never_exists(self) -> None:
        with self.assertRaises(after.OrderError):
            after.OrderLine("mug", 0, 1250)
        with self.assertRaises(after.OrderError):
            after.OrderLine("mug", 1, -1)


class CheckoutTests(unittest.TestCase):
    """The collaborators are passed in, so each one can be real, fake or absent."""

    def test_reserves_then_charges_then_tells_the_order(self) -> None:
        inventory = after.Inventory({"mug": 5})
        payments = after.CardPayments()
        order = pending_order()
        receipt = after.Checkout(inventory, payments).pay(order)
        self.assertEqual(payments.charges, [("ada@example.com", 2500)])
        self.assertEqual(inventory.stock["mug"], 3)
        self.assertIs(order.status, after.Status.PAID)
        self.assertEqual(order.receipt_id, receipt)

    def test_a_declined_card_releases_the_stock_and_leaves_the_order_pending(self) -> None:
        inventory = after.Inventory({"mug": 5})
        order = pending_order(email="declined@example.com")
        with self.assertRaises(RuntimeError):
            after.Checkout(inventory, after.CardPayments()).pay(order)
        self.assertEqual(inventory.stock["mug"], 5)
        self.assertIs(order.status, after.Status.PENDING)

    def test_out_of_stock_never_reaches_the_card(self) -> None:
        payments = after.CardPayments()
        order = after.Order("A-1", "ada@example.com")
        order.add_line(line(quantity=9))
        with self.assertRaises(RuntimeError):
            after.Checkout(after.Inventory({"mug": 5}), payments).pay(order)
        self.assertEqual(payments.charges, [])

    def test_paying_twice_charges_once(self) -> None:
        inventory = after.Inventory({"mug": 5})
        payments = after.CardPayments()
        checkout = after.Checkout(inventory, payments)
        order = pending_order()
        checkout.pay(order)
        with self.assertRaises(after.OrderError):
            checkout.pay(order)
        self.assertEqual((len(payments.charges), inventory.stock["mug"]), (1, 3))

    def test_a_cancelled_order_is_refused_before_anything_moves(self) -> None:
        inventory = after.Inventory({"mug": 5})
        payments = after.CardPayments()
        order = pending_order()
        order.cancel()
        with self.assertRaises(after.OrderError):
            after.Checkout(inventory, payments).pay(order)
        self.assertEqual((payments.charges, inventory.stock["mug"]), ([], 5))

    def test_any_payments_collaborator_will_do(self) -> None:
        class FreeForTesting:
            def charge(self, customer_email: str, amount_cents: int) -> str:
                return "free"

        order = pending_order()
        receipt = after.Checkout(after.Inventory({"mug": 5}), FreeForTesting()).pay(order)
        self.assertEqual((receipt, order.status), ("free", after.Status.PAID))


class SmokeTests(unittest.TestCase):
    """Both demos run end to end."""

    def test_before_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            before.main()

    def test_after_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            after.main()
