"""Before: one agent scouts, builds, tests and reviews its own work, then reports "done".

Run it:  python3 -m workflows.four_agent_coding.python.before
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

# --- the repository the agent works on: a slice of the shop, kept as source text ---------

Repo = dict[str, str]  # path -> source
Lines = list[tuple[int, int]]  # (quantity, unit price in cents)

SHOP: Repo = {
    "pricing.py": (
        "def total_cents(lines):\n"
        "    return sum(qty * unit_price_cents for qty, unit_price_cents in lines)\n"
    ),
    "checkout.py": (
        "from pricing import total_cents\n"
        "\n"
        "\n"
        "def charge(card, lines):\n"
        "    return card.charge(total_cents(lines))\n"
    ),
}


def load_total_cents(source: str) -> Callable[[Lines], int]:
    """Run candidate pricing code the way CI would. Demo only: never exec untrusted input."""
    namespace: dict[str, object] = {}
    exec(source, namespace)
    return cast(Callable[[Lines], int], namespace["total_cents"])


@dataclass(frozen=True)
class Criterion:
    name: str
    lines: Lines
    expected_cents: int


@dataclass(frozen=True)
class Task:
    """Written by the human. The acceptance criteria are the contract."""

    requirement: str
    acceptance: tuple[Criterion, ...]


# --- one agent, four hats ----------------------------------------------------------------


class SoloAgent:
    """Scouts, builds, tests and reviews in one pass. Every hat shares the same blind spot."""

    ATTEMPT = (
        "def total_cents(lines):\n"
        "    subtotal = sum(qty * unit_price_cents for qty, unit_price_cents in lines)\n"
        "    if subtotal > 10000:\n"
        "        return subtotal * 90 // 100\n"
        "    return subtotal\n"
    )

    def do(self, repo: Repo, task: Task) -> tuple[Repo, str]:
        # scout: skims the one file it was pointed at. Nobody checks what it skipped.
        assert "total_cents" in repo["pricing.py"]
        # build: reads "$100 or more" as "over $100". A reasonable mind, a wrong reading.
        new_source = self.ATTEMPT
        # test: the cases it thought of while writing the code. Same reading, same gap.
        total = load_total_cents(new_source)
        assert total([(1, 5000)]) == 5000, "under the threshold: full price"
        assert total([(3, 5000)]) == 13500, "over the threshold: 10% off"
        # review: re-reads its own code and agrees with itself.
        # report: a verdict, not evidence. The human can only take its word.
        return {**repo, "pricing.py": new_source}, "Implemented, tested, reviewed. Ready to merge."


def main() -> None:
    task = Task(
        requirement="Orders of $100 or more get 10% off.",
        acceptance=(
            Criterion("under the threshold pays full price", [(1, 5000)], 5000),
            Criterion("exactly $100 gets 10% off", [(2, 5000)], 9000),
            Criterion("well over the threshold gets 10% off", [(3, 5000)], 13500),
        ),
    )
    print(f"human: {task.requirement}")
    merged, report = SoloAgent().do(SHOP, task)
    print(f"agent: {report}")
    print("human: merged on the agent's word.\n")

    print("a week later, support asks why a $100 order paid full price. someone finally checks:")
    total = load_total_cents(merged["pricing.py"])
    for criterion in task.acceptance:
        got = total(criterion.lines)
        verdict = "ok  " if got == criterion.expected_cents else "FAIL"
        print(f"  {verdict} {criterion.name}: expected {criterion.expected_cents}, got {got}")
    print("\nthe only independent check happened after the merge, and a customer ran it.")


if __name__ == "__main__":
    main()
