"""Tests for both versions.

Notice how much CoupledOrderServiceTests has to build before it can check anything.
"""

import contextlib
import io
import unittest
from dataclasses import FrozenInstanceError, dataclass
from unittest.mock import Mock

from . import after, before


class CoupledOrderServiceTests(unittest.TestCase):
    """Testing place_order means faking every reaction, even in a test about stock."""

    def setUp(self) -> None:
        self.inventory = before.InventoryService({"mug": 5})
        self.email = Mock(spec=before.EmailService)
        self.warehouse = Mock(spec=before.Warehouse)
        self.analytics = Mock(spec=before.AnalyticsService)
        self.service = before.OrderService(
            self.inventory, self.email, self.warehouse, self.analytics
        )
        self.order = before.Order("A-1", "ada@example.com", [before.OrderLine("mug", 2, 1250)])

    def test_place_order_reserves_stock(self) -> None:
        self.service.place_order(self.order)
        self.assertEqual(self.inventory.stock["mug"], 3)

    def test_place_order_triggers_every_reaction(self) -> None:
        self.service.place_order(self.order)
        self.email.send_confirmation.assert_called_once_with(self.order)
        self.warehouse.create_pick_ticket.assert_called_once_with(self.order)
        self.analytics.record_sale.assert_called_once_with(self.order)

    def test_an_email_outage_fails_the_order(self) -> None:
        self.email.send_confirmation.side_effect = ConnectionError("smtp unreachable")
        with self.assertRaises(ConnectionError):
            self.service.place_order(self.order)
        self.assertEqual(self.inventory.stock["mug"], 3, "stock was taken for an order that failed")
        self.assertIn("A-1", self.service.placed, "and the order is still on file")
        self.warehouse.create_pick_ticket.assert_not_called()
        self.analytics.record_sale.assert_not_called()


@dataclass(frozen=True)
class OrderCancelled(after.Event):
    """A second event type, to show that subscribers of the base class see everything."""

    order_id: str


def placed(order_id: str = "A-1", total_cents: int = 2500) -> after.OrderPlaced:
    return after.OrderPlaced(order_id, "ada@example.com", (), total_cents)


class EventBusTests(unittest.TestCase):
    def test_delivers_to_subscribers_of_that_event_type(self) -> None:
        bus = after.EventBus()
        seen: list[after.Event] = []
        bus.subscribe(after.OrderPlaced, seen.append)
        bus.publish(placed())
        bus.publish(OrderCancelled("A-1"))
        self.assertEqual(seen, [placed()])

    def test_subscribers_of_the_base_class_see_every_event(self) -> None:
        bus = after.EventBus()
        seen: list[after.Event] = []
        bus.subscribe(after.Event, seen.append)
        bus.publish(placed())
        bus.publish(OrderCancelled("A-1"))
        self.assertEqual([type(e).__name__ for e in seen], ["OrderPlaced", "OrderCancelled"])

    def test_a_failing_handler_does_not_stop_the_others(self) -> None:
        failures: list[Exception] = []
        bus = after.EventBus(on_error=lambda event, handler, exc: failures.append(exc))
        seen: list[after.Event] = []

        def explode(event: after.OrderPlaced) -> None:
            raise ConnectionError("smtp unreachable")

        bus.subscribe(after.OrderPlaced, explode)
        bus.subscribe(after.OrderPlaced, seen.append)
        bus.publish(placed())
        self.assertEqual(seen, [placed()])
        self.assertEqual(len(failures), 1)
        self.assertIsInstance(failures[0], ConnectionError)

    def test_events_are_immutable(self) -> None:
        event = placed()
        with self.assertRaises(FrozenInstanceError):
            event.total_cents = 1  # type: ignore[misc]


class DecoupledOrderServiceTests(unittest.TestCase):
    """The same behaviour as the coupled version, tested without a single fake."""

    def order(self, quantity: int = 2) -> after.Order:
        return after.Order("A-1", "ada@example.com", [after.OrderLine("mug", quantity, 1250)])

    def test_place_order_needs_no_downstream_services_at_all(self) -> None:
        service = after.OrderService(after.Inventory({"mug": 5}), after.EventBus())
        event = service.place_order(self.order())
        self.assertEqual(event.total_cents, 2500)
        self.assertEqual(service.inventory.stock["mug"], 3)

    def test_out_of_stock_rejects_the_order_and_publishes_nothing(self) -> None:
        bus = after.EventBus()
        seen: list[after.Event] = []
        bus.subscribe(after.Event, seen.append)
        service = after.OrderService(after.Inventory({"mug": 1}), bus)
        with self.assertRaises(RuntimeError):
            service.place_order(self.order(quantity=2))
        self.assertEqual(seen, [])
        self.assertEqual(service.placed, {})

    def test_a_new_reaction_needs_no_change_to_order_service(self) -> None:
        bus = after.EventBus()
        loyalty = after.LoyaltyProgram()
        bus.subscribe(after.OrderPlaced, loyalty.on_order_placed)
        after.OrderService(after.Inventory({"mug": 5}), bus).place_order(self.order())
        self.assertEqual(loyalty.points["ada@example.com"], 25)

    def test_an_email_outage_does_not_fail_the_order(self) -> None:
        failures: list[Exception] = []
        bus = after.EventBus(on_error=lambda event, handler, exc: failures.append(exc))
        email, warehouse, analytics = after.EmailService(), after.Warehouse(), after.Analytics()
        email.down = True
        bus.subscribe(after.OrderPlaced, email.on_order_placed)
        bus.subscribe(after.OrderPlaced, warehouse.on_order_placed)
        bus.subscribe(after.OrderPlaced, analytics.on_order_placed)
        service = after.OrderService(after.Inventory({"mug": 5}), bus)

        service.place_order(self.order())

        self.assertIn("A-1", service.placed)
        self.assertEqual(len(warehouse.pick_tickets), 1)
        self.assertEqual(analytics.orders, 1)
        self.assertEqual(email.outbox, [])
        self.assertEqual(len(failures), 1)


class SmokeTests(unittest.TestCase):
    """Both demos run end to end."""

    def test_before_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            before.main()

    def test_after_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            after.main()
