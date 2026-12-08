"""Tests for both versions.

GodServiceTests cannot reach OrderService.place without the CardProvider the service builds for
itself, and two of its tests exist only to pin down crashes. The after tests take one letter each.
"""

import contextlib
import io
import unittest

from . import after, before


def before_order(email: str = "ada@example.com", sku: str = "mug") -> before.Order:
    return before.Order("A-1", email, [before.OrderLine(sku, 2, 1250)])


class GodServiceTests(unittest.TestCase):
    """One class, five reasons to change, and a test suite that has to care about all of them."""

    def test_place_goes_through_the_card_provider_you_did_not_choose(self) -> None:
        service = before.OrderService(before.Inventory({"mug": 5}), before.EmailNotifier())
        service.place(before_order())
        self.assertIsInstance(service.payments, before.CardProvider)
        self.assertEqual(service.payments.charges, [("ada@example.com", 2500)])

    def test_an_sms_customer_is_charged_and_then_the_confirmation_crashes(self) -> None:
        service = before.OrderService(before.Inventory({"mug": 5}), before.SmsNotifier())
        order = before_order()
        with self.assertRaises(NotImplementedError):
            service.place(order)
        self.assertEqual(order.status, "paid", "the money was taken")
        self.assertEqual(service.payments.charges, [("ada@example.com", 2500)])

    def test_a_declined_card_on_drop_ship_stock_reports_the_wrong_error(self) -> None:
        service = before.OrderService(before.DropShipInventory({}), before.EmailNotifier())
        with self.assertRaisesRegex(RuntimeError, "cannot be released"):
            service.place(before_order(email="declined@example.com", sku="lamp"))

    def test_a_new_promo_code_is_an_edit_to_the_service(self) -> None:
        service = before.OrderService(before.Inventory({"mug": 5}), before.EmailNotifier())
        self.assertEqual(service.total_cents(before_order(), "MUGS2"), 2500, "unknown code")


def order(order_id: str = "A-1", email: str = "ada@example.com") -> after.Order:
    return after.Order(order_id, email, [after.OrderLine("mug", 2, 1250)])


class FreeForTesting:
    def charge(self, customer_email: str, amount_cents: int) -> str:
        return "free"


def placer(**overrides: object) -> after.OrderPlacer:
    parts: dict[str, object] = {
        "pricing": after.Pricing({"WELCOME10": after.PercentOff(10)}),
        "inventory": after.Inventory({"mug": 5}),
        "payments": FreeForTesting(),
        "mail": after.Mailbox(),
        "audit": after.AuditLog(),
    }
    parts.update(overrides)
    return after.OrderPlacer(**parts)  # type: ignore[arg-type]


class SingleResponsibilityTests(unittest.TestCase):
    def test_the_placer_runs_the_steps_and_owns_none_of_them(self) -> None:
        mail, audit, inventory = after.Mailbox(), after.AuditLog(), after.Inventory({"mug": 5})
        an_order = order()
        receipt = placer(mail=mail, audit=audit, inventory=inventory).place(an_order, "WELCOME10")
        self.assertEqual(receipt, "free")
        self.assertEqual(an_order.status, "paid")
        self.assertEqual(inventory.stock["mug"], 3)
        self.assertEqual(mail.outbox, [("ada@example.com", "Order A-1 confirmed")])
        self.assertEqual(audit.entries, ["A-1 paid 2250 with free"])

    def test_pricing_can_be_tested_without_placing_anything(self) -> None:
        rules = {"WELCOME10": after.PercentOff(10), "BEANS3": after.FreeUnit("beans", 3)}
        pricing = after.Pricing(rules)
        self.assertEqual(pricing.total_cents(order(), "WELCOME10"), 2250)
        self.assertEqual(pricing.total_cents(order(), "BEANS3"), 2500)
        self.assertEqual(pricing.total_cents(order(), None), 2500)


class OpenClosedTests(unittest.TestCase):
    def test_a_new_rule_is_an_entry_not_an_edit(self) -> None:
        class HalfOff:
            def discount_cents(self, an_order: after.Order) -> int:
                return sum(line.subtotal_cents for line in an_order.lines) // 2

        pricing = after.Pricing({})
        pricing.promo_codes["HALF"] = HalfOff()
        self.assertEqual(pricing.total_cents(order(), "HALF"), 1250)

    def test_a_discount_never_takes_the_total_below_zero(self) -> None:
        pricing = after.Pricing({"BIG": after.PercentOff(300)})
        self.assertEqual(pricing.total_cents(order(), "BIG"), 0)


class LiskovTests(unittest.TestCase):
    def check_contract(self, inventory: after.Inventory) -> None:
        lines = [after.OrderLine("mug", 2, 1250)]
        inventory.reserve(lines)
        inventory.release(lines)  # must not raise after a successful reserve
        self.assertTrue(all(count >= 0 for count in inventory.stock.values()))

    def test_every_inventory_keeps_the_contract(self) -> None:
        for inventory in (after.Inventory({"mug": 5}), after.DropShipInventory({})):
            with self.subTest(type(inventory).__name__):
                self.check_contract(inventory)

    def test_a_declined_card_on_drop_ship_stock_reports_the_real_error(self) -> None:
        drop_ship = placer(inventory=after.DropShipInventory({}), payments=after.CardProvider("k"))
        an_order = order(email="declined@example.com")
        with self.assertRaisesRegex(RuntimeError, "card declined"):
            drop_ship.place(an_order)
        self.assertEqual(an_order.status, "pending")


class InterfaceSegregationTests(unittest.TestCase):
    def test_the_placer_needs_only_send_email(self) -> None:
        class JustMail:
            def __init__(self) -> None:
                self.sent = 0

            def send_email(self, to: str, subject: str, body: str) -> None:
                self.sent += 1

        just_mail = JustMail()
        placer(mail=just_mail).place(order())
        self.assertEqual(just_mail.sent, 1)

    def test_python_does_not_stop_a_phone_being_handed_in_as_mail(self) -> None:
        """A type checker refuses this. Python does not, and the money moves before the crash."""
        card = after.CardProvider("k")
        with self.assertRaises(AttributeError):
            placer(payments=card, mail=after.Phone()).place(order())
        self.assertEqual(card.charges, [("ada@example.com", 2500)])


class DependencyInversionTests(unittest.TestCase):
    def test_the_placer_is_handed_its_gateway(self) -> None:
        charged: list[tuple[str, int]] = []

        class Recording:
            def charge(self, customer_email: str, amount_cents: int) -> str:
                charged.append((customer_email, amount_cents))
                return "rec-1"

        self.assertEqual(placer(payments=Recording()).place(order()), "rec-1")
        self.assertEqual(charged, [("ada@example.com", 2500)])

    def test_the_real_provider_plugs_into_the_same_slot(self) -> None:
        card = after.CardProvider("test-key")
        placer(payments=card).place(order())
        self.assertEqual(card.charges, [("ada@example.com", 2500)])


class SmokeTests(unittest.TestCase):
    """Both demos run end to end."""

    def test_before_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            before.main()

    def test_after_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            after.main()
