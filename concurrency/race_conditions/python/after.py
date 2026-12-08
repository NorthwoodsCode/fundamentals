"""After: the check and the act happen under one lock, so no other thread can run between them.

Run it:  python3 -m concurrency.race_conditions.python.after
"""

import threading
import time
from collections.abc import Callable


def nothing() -> None:
    """The default pause between the check and the act: none."""


class Inventory:
    """Check and act as one step.

    `reserve` is before.py's with one new line, the lock. `reserve_many` and `release` are new.
    """

    def __init__(self, stock: dict[str, int], between: Callable[[], object] = nothing) -> None:
        self.stock = dict(stock)
        self._between = between
        self._lock = threading.Lock()

    def reserve(self, sku: str, quantity: int) -> bool:
        with self._lock:  # from here to the end of the block, no other reserve() runs
            if self.stock.get(sku, 0) < quantity:
                return False
            self._between()  # still a pause, but nobody can get in during it
            self.stock[sku] -= quantity
            return True

    def reserve_many(self, lines: list[tuple[str, int]]) -> bool:
        """All or nothing, under the same lock, so a two-line order cannot half succeed."""
        with self._lock:
            if any(self.stock.get(sku, 0) < quantity for sku, quantity in lines):
                return False
            for sku, quantity in lines:
                self.stock[sku] -= quantity
            return True

    def release(self, sku: str, quantity: int) -> None:
        with self._lock:
            self.stock[sku] = self.stock.get(sku, 0) + quantity


def rush(inventory: Inventory, sku: str, quantity: int, customers: int) -> list[bool]:
    """Every customer tries to reserve at the same moment. Returns who got it."""
    results = [False] * customers

    def attempt(i: int) -> None:
        results[i] = inventory.reserve(sku, quantity)

    threads = [threading.Thread(target=attempt, args=(i,)) for i in range(customers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)
    return results


def pause() -> None:
    time.sleep(0.001)  # long enough for every other thread to want the lock


def main() -> None:
    print("Two customers, one mug, the OS switching threads between the check and the act.")
    inventory = Inventory({"mug": 1}, between=pause)
    results = rush(inventory, "mug", 1, customers=2)
    print(f"  {sum(results)} got it, stock={inventory.stock['mug']}")

    print("\nFifty customers, ten mugs, the same pause.")
    inventory = Inventory({"mug": 10}, between=pause)
    started = time.perf_counter()
    results = rush(inventory, "mug", 1, customers=50)
    elapsed_ms = (time.perf_counter() - started) * 1000
    print(f"  {sum(results)} got it, stock={inventory.stock['mug']}, in {elapsed_ms:.0f} ms")
    print("  Fifty customers queued for one lock, and the ten who got in paused one at a time.")

    print("\nA two-line order is all or nothing.")
    inventory = Inventory({"mug": 1, "beans": 0})
    got_both = inventory.reserve_many([("mug", 1), ("beans", 1)])
    print(f"  mug and beans: {got_both}  stock={inventory.stock}")

    print("\nThe lock makes the check and the act one step. It also makes everyone wait for it.")


if __name__ == "__main__":
    main()
