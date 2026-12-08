"""After: each pricing rule is a small object behind one interface, and the pricer is handed one.

Run it:  python3 -m patterns.strategy.python.after
"""

from dataclasses import dataclass
from typing import Protocol

# --- the slice of the shop domain this needs (money is integer cents) --------------------


@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price_cents: int

    @property
    def subtotal_cents(self) -> int:
        return self.quantity * self.unit_price_cents


def subtotal_cents(lines: tuple[OrderLine, ...]) -> int:
    return sum(line.subtotal_cents for line in lines)


# --- the strategy interface: one question, answered differently by each rule ------------


class PricingRule(Protocol):
    def discount_cents(self, lines: tuple[OrderLine, ...]) -> int:
        """How much to take off the subtotal for these lines. Never negative."""


# --- the rules. Each knows one thing and nothing about the others. ---------------------


@dataclass(frozen=True)
class NoDiscount:
    def discount_cents(self, lines: tuple[OrderLine, ...]) -> int:
        return 0


@dataclass(frozen=True)
class PercentOff:
    percent: int

    def discount_cents(self, lines: tuple[OrderLine, ...]) -> int:
        return subtotal_cents(lines) * self.percent // 100


@dataclass(frozen=True)
class BulkOnSku:
    """Buy at least min_quantity of one SKU and free_units of it are free, at today's price."""

    sku: str
    min_quantity: int
    free_units: int

    def discount_cents(self, lines: tuple[OrderLine, ...]) -> int:
        mine = [line for line in lines if line.sku == self.sku]
        if sum(line.quantity for line in mine) < self.min_quantity:
            return 0
        return min(line.unit_price_cents for line in mine) * self.free_units


@dataclass(frozen=True)
class PercentOffSku:
    sku: str
    min_quantity: int
    percent: int

    def discount_cents(self, lines: tuple[OrderLine, ...]) -> int:
        mine = [line for line in lines if line.sku == self.sku]
        if sum(line.quantity for line in mine) < self.min_quantity:
            return 0
        return sum(line.subtotal_cents for line in mine) * self.percent // 100


# --- composites are rules too, so the policy question "stack or best?" is one line -------


@dataclass(frozen=True)
class Stacked:
    rules: tuple[PricingRule, ...]

    def discount_cents(self, lines: tuple[OrderLine, ...]) -> int:
        return sum(rule.discount_cents(lines) for rule in self.rules)


@dataclass(frozen=True)
class Best:
    rules: tuple[PricingRule, ...]

    def discount_cents(self, lines: tuple[OrderLine, ...]) -> int:
        return max((rule.discount_cents(lines) for rule in self.rules), default=0)


# --- the pricer: does not know which rule it holds, only how to ask it -----------------


NO_DISCOUNT = NoDiscount()


class Pricer:
    def __init__(self, rule: PricingRule = NO_DISCOUNT) -> None:
        self.rule = rule

    def total_cents(self, lines: tuple[OrderLine, ...]) -> int:
        subtotal = subtotal_cents(lines)
        discount = min(max(self.rule.discount_cents(lines), 0), subtotal)  # 0 <= total <= subtotal
        return subtotal - discount


# --- selection: the one place that maps codes and tiers to rules ---------------------------

PROMO_CODES: dict[str, PricingRule] = {
    "WELCOME10": PercentOff(10),
    "BEANS3": BulkOnSku("beans", 3, 1),
    "MUGS2": PercentOffSku("mug", 2, 10),
}
LOYALTY: dict[str, PricingRule] = {"standard": NO_DISCOUNT, "gold": PercentOff(5)}


def rule_for(promo_code: str | None, loyalty_tier: str) -> PricingRule:
    """Promo and loyalty stack. If marketing changes its mind, only this function changes."""
    promo = PROMO_CODES.get(promo_code or "", NO_DISCOUNT)
    return Stacked((promo, LOYALTY.get(loyalty_tier, NO_DISCOUNT)))


def main() -> None:
    cart = (OrderLine("mug", 2, 1250), OrderLine("beans", 3, 1800))
    print(f"cart subtotal={subtotal_cents(cart)}")
    for code, tier in [(None, "standard"), ("WELCOME10", "standard"), ("BEANS3", "gold")]:
        total = Pricer(rule_for(code, tier)).total_cents(cart)
        print(f"  code={code!s:10} tier={tier:8} total={total}")

    print("\nMarketing: can gold customers use WELCOME10 and keep their 5%?")
    print(f"  WELCOME10 + gold = {Pricer(rule_for('WELCOME10', 'gold')).total_cents(cart)}")
    print("  yes, because rule_for stacks them, and that policy lives in one line")

    print("\nThe price of beans drops to 1500. BEANS3 reads the price from the line.")
    cheaper = (OrderLine("mug", 2, 1250), OrderLine("beans", 3, 1500))
    pricer = Pricer(PROMO_CODES["BEANS3"])
    print(f"  subtotal={subtotal_cents(cheaper)} BEANS3 total={pricer.total_cents(cheaper)}")

    print("\nMarketing: next week, buy two mugs and the cheaper one is half price.")

    @dataclass(frozen=True)
    class CheaperMugHalfPrice:
        def discount_cents(self, lines: tuple[OrderLine, ...]) -> int:
            mugs = [line for line in lines if line.sku == "mug"]
            if sum(line.quantity for line in mugs) < 2:
                return 0
            return min(line.unit_price_cents for line in mugs) // 2

    pricer.rule = CheaperMugHalfPrice()
    print(f"  a new class, no edit to Pricer: total={pricer.total_cents(cart)}")
    half, ten = pricer.rule.discount_cents(cart), PercentOff(10).discount_cents(cart)
    pricer.rule = Best((CheaperMugHalfPrice(), PercentOff(10)))
    print(f"  Best() of {half} and {ten} off: total={pricer.total_cents(cart)}, the larger won")


if __name__ == "__main__":
    main()
