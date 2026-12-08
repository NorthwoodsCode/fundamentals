"""Tests for both versions.

The race in before.py is made certain with a barrier that holds every thread at the gap between
the check and the act. The lock in after.py is tested with a probe that counts how many threads
are ever inside that gap at once. No test depends on luck.
"""

import contextlib
import io
import threading
import time
import unittest

from . import after, before


class Probe:
    """Counts how many threads are between the check and the act at the same time."""

    def __init__(self) -> None:
        self.inside = 0
        self.max_inside = 0
        self._guard = threading.Lock()

    def __call__(self) -> None:
        with self._guard:
            self.inside += 1
            self.max_inside = max(self.max_inside, self.inside)
        time.sleep(0.001)  # give every other thread a chance to get in
        with self._guard:
            self.inside -= 1


class CheckThenActTests(unittest.TestCase):
    """Correct on one thread. The barrier is the OS switching threads at the worst moment."""

    def test_on_one_thread_it_is_correct(self) -> None:
        inventory = before.Inventory({"mug": 1})
        self.assertEqual([inventory.reserve("mug", 1), inventory.reserve("mug", 1)], [True, False])
        self.assertEqual(inventory.stock["mug"], 0)

    def test_two_customers_can_both_get_the_last_mug(self) -> None:
        barrier = threading.Barrier(2, timeout=5)
        inventory = before.Inventory({"mug": 1}, between=barrier.wait)
        self.assertEqual(before.rush(inventory, "mug", 1, customers=2), [True, True])
        self.assertEqual(inventory.stock["mug"], -1, "the last mug was sold twice")

    def test_the_whole_rush_can_get_the_last_mug(self) -> None:
        barrier = threading.Barrier(20, timeout=5)
        inventory = before.Inventory({"mug": 1}, between=barrier.wait)
        self.assertEqual(sum(before.rush(inventory, "mug", 1, customers=20)), 20)
        self.assertEqual(inventory.stock["mug"], -19)


class LockedTests(unittest.TestCase):
    def test_only_one_thread_is_ever_between_the_check_and_the_act(self) -> None:
        probe = Probe()
        inventory = after.Inventory({"mug": 10}, between=probe)
        results = after.rush(inventory, "mug", 1, customers=50)
        self.assertEqual(sum(results), 10)
        self.assertEqual(inventory.stock["mug"], 0)
        self.assertEqual(probe.max_inside, 1)

    def test_the_last_mug_is_sold_once(self) -> None:
        inventory = after.Inventory({"mug": 1}, between=after.pause)
        self.assertEqual(sorted(after.rush(inventory, "mug", 1, customers=2)), [False, True])
        self.assertEqual(inventory.stock["mug"], 0)

    def test_a_two_line_order_is_all_or_nothing(self) -> None:
        inventory = after.Inventory({"mug": 1, "beans": 0})
        self.assertFalse(inventory.reserve_many([("mug", 1), ("beans", 1)]))
        self.assertEqual(inventory.stock, {"mug": 1, "beans": 0})
        self.assertTrue(inventory.reserve_many([("mug", 1)]))
        self.assertEqual(inventory.stock["mug"], 0)

    def test_release_puts_stock_back(self) -> None:
        inventory = after.Inventory({"mug": 0})
        inventory.release("mug", 2)
        self.assertEqual(inventory.stock["mug"], 2)

    def test_waiting_for_another_thread_inside_the_lock_is_a_deadlock(self) -> None:
        """The barrier hook from the before tests, under the lock. The first thread holds the lock
        and waits for the second; the second waits for the lock. The barrier's timeout ends it."""
        barrier = threading.Barrier(2, timeout=0.2)
        inventory = after.Inventory({"mug": 1}, between=barrier.wait)
        errors: list[BaseException] = []

        def attempt() -> None:
            try:
                inventory.reserve("mug", 1)
            except threading.BrokenBarrierError as exc:
                errors.append(exc)

        threads = [threading.Thread(target=attempt) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)
        self.assertEqual(len(errors), 2)
        self.assertEqual(
            inventory.stock["mug"], 1, "nobody got it; without the timeout nobody would"
        )


class SmokeTests(unittest.TestCase):
    """Both demos run end to end."""

    def test_before_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            before.main()

    def test_after_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            after.main()
