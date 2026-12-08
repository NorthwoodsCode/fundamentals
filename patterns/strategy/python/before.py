"""Before: one function knows every pricing rule, and every new rule is another branch in it.

Run it:  python3 -m patterns.strategy.python.before
"""

from dataclasses import dataclass

# --- the slice of the shop domain this needs (money is integer cents) --------------------


@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price_cents: int

    @property
    def subtotal_cents(self) -> int:
        return self.quantity * self.unit_price_cents


def subtotal_cents(lines: list[OrderLine]) -> int:
    return sum(line.subtotal_cents for line in lines)


# --- the pricing function. Every rule marketing has ever asked for is a branch here. -------


def total_cents(lines: list[OrderLine], promo_code: str | None, loyalty_tier: str) -> int:
    subtotal = subtotal_cents(lines)
    if promo_code == "WELCOME10":
        return subtotal * 90 // 100  # returns early: a gold customer with a code loses the 5%
    elif promo_code == "BEANS3":
        beans = sum(line.quantity for line in lines if line.sku == "beans")
        if beans >= 3:
            return subtotal - 1800  # one bag free, priced the day the branch was written
    elif promo_code == "MUGS2":
        mugs = sum(line.quantity for line in lines if line.sku == "mug")
        if mugs >= 2:
            mug_cents = sum(line.subtotal_cents for line in lines if line.sku == "mug")
            subtotal -= mug_cents * 10 // 100
    if loyalty_tier == "gold":
        return subtotal * 95 // 100
    return subtotal


def main() -> None:
    cart = [OrderLine("mug", 2, 1250), OrderLine("beans", 3, 1800)]
    print(f"cart subtotal={subtotal_cents(cart)}")
    for code, tier in [(None, "standard"), ("WELCOME10", "standard"), ("BEANS3", "gold")]:
        print(f"  code={code!s:10} tier={tier:8} total={total_cents(cart, code, tier)}")

    print("\nMarketing: can gold customers use WELCOME10 and keep their 5%?")
    total = total_cents(cart, "WELCOME10", "gold")
    print(f"  WELCOME10 + gold = {total}  (the WELCOME10 branch returned early)")

    print("\nThe price of beans drops to 1500. Nobody tells the BEANS3 branch.")
    cheaper = [OrderLine("mug", 2, 1250), OrderLine("beans", 3, 1500)]
    total = total_cents(cheaper, "BEANS3", "standard")
    print(f"  subtotal={subtotal_cents(cheaper)} BEANS3 total={total}")
    print("  that is 1800 off for a 1500 bag")

    print("\nMarketing: next week, buy two mugs and the cheaper one is half price.")
    print("  That is the fourth edit to total_cents, and every branch gets re-tested again.")


if __name__ == "__main__":
    main()
