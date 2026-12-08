"""Before: reserve() checks the stock and then changes it, and another thread can run in between.

Run it:  python3 -m concurrency.race_conditions.python.before
"""

import threading
from collections.abc import Callable


def nothing() -> None:
    """The default pause between the check and the act: none. The OS can still switch there."""


class Inventory:
    """Check, then act. Correct on one thread. On two, the check can be stale by the time we act."""

    def __init__(self, stock: dict[str, int], between: Callable[[], object] = nothing) -> None:
        self.stock = dict(stock)
        self._between = between  # stands for "the OS switched threads right here"

    def reserve(self, sku: str, quantity: int) -> bool:
        if self.stock.get(sku, 0) < quantity:  # the check
            return False
        self._between()  # another customer's thread can run now, and pass the same check
        self.stock[sku] -= quantity  # the act, on a check that may no longer be true
        return True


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


def main() -> None:
    print("200 customers, one mug, no pause between the check and the act.")
    inventory = Inventory({"mug": 1})
    results = rush(inventory, "mug", 1, customers=200)
    print(f"  {sum(results)} got it, stock={inventory.stock['mug']}")
    print("  (usually 1 and 0: the window is too small to hit by luck, which is the trap)")

    print("\nThe same code, with the OS switching threads between the check and the act.")
    print(
        "  (a barrier holds both customers at that spot, so the race is certain instead of likely)"
    )
    barrier = threading.Barrier(2, timeout=5)
    inventory = Inventory({"mug": 1}, between=barrier.wait)
    results = rush(inventory, "mug", 1, customers=2)
    print(f"  {sum(results)} got it, stock={inventory.stock['mug']}")

    print("\nTwenty customers, one mug, all held at the same spot.")
    barrier = threading.Barrier(20, timeout=5)
    inventory = Inventory({"mug": 1}, between=barrier.wait)
    results = rush(inventory, "mug", 1, customers=20)
    print(f"  {sum(results)} got it, stock={inventory.stock['mug']}")

    print("\nThe race is in the code, not in the luck. Testing found nothing because it got lucky.")


if __name__ == "__main__":
    main()
