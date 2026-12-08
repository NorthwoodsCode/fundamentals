"""Tests for both versions.

ChainTests has to know which branches of total_cents short-circuit which others before it can
test any one rule. RuleTests tests each rule alone, with no knowledge of the rest.
"""

import contextlib
import io
import unittest

from . import after, before

CART = [before.OrderLine("mug", 2, 1250), before.OrderLine("beans", 3, 1800)]  # subtotal 7900


class ChainTests(unittest.TestCase):
    """Every test of one rule is also a test of every rule that comes before it in the chain."""

    def test_the_welcome_code_takes_ten_percent(self) -> None:
        self.assertEqual(before.total_cents(CART, "WELCOME10", "standard"), 7110)

    def test_but_a_gold_customer_with_the_welcome_code_loses_their_five_percent(self) -> None:
        self.assertEqual(before.total_cents(CART, "WELCOME10", "gold"), 7110, "early return")

    def test_and_the_beans_rule_has_the_price_baked_in(self) -> None:
        cheaper = [before.OrderLine("beans", 3, 1500)]
        self.assertEqual(before.total_cents(cheaper, "BEANS3", "standard"), 2700, "1800 off")

    def test_to_test_loyalty_alone_you_must_know_which_codes_bypass_it(self) -> None:
        self.assertEqual(before.total_cents(CART, None, "gold"), 7505)
        self.assertEqual(before.total_cents(CART, "MUGS2", "gold"), 7267, "MUGS2 then gold")
        self.assertEqual(before.total_cents(CART, "BEANS3", "gold"), 6100, "BEANS3 skips gold")


LINES = (after.OrderLine("mug", 2, 1250), after.OrderLine("beans", 3, 1800))  # subtotal 7900


class RuleTests(unittest.TestCase):
    """One rule, one test, no knowledge of any other rule."""

    def test_no_discount(self) -> None:
        self.assertEqual(after.NoDiscount().discount_cents(LINES), 0)

    def test_percent_off_the_whole_cart(self) -> None:
        self.assertEqual(after.PercentOff(10).discount_cents(LINES), 790)

    def test_bulk_on_one_sku_uses_the_price_on_the_line(self) -> None:
        rule = after.BulkOnSku("beans", 3, 1)
        self.assertEqual(rule.discount_cents(LINES), 1800)
        self.assertEqual(rule.discount_cents((after.OrderLine("beans", 3, 1500),)), 1500)
        self.assertEqual(rule.discount_cents((after.OrderLine("beans", 2, 1800),)), 0)

    def test_percent_off_one_sku(self) -> None:
        self.assertEqual(after.PercentOffSku("mug", 2, 10).discount_cents(LINES), 250)
        self.assertEqual(after.PercentOffSku("mug", 3, 10).discount_cents(LINES), 0)

    def test_stacked_adds_and_best_picks(self) -> None:
        rules = (after.PercentOff(10), after.BulkOnSku("beans", 3, 1))
        self.assertEqual(after.Stacked(rules).discount_cents(LINES), 2590)
        self.assertEqual(after.Best(rules).discount_cents(LINES), 1800)
        self.assertEqual(after.Best(()).discount_cents(LINES), 0)


class PricerTests(unittest.TestCase):
    """The pricer is mostly tested with rules written for the test, not the shop's real ones."""

    def test_the_pricer_asks_its_rule_and_subtracts(self) -> None:
        class FlatOff:
            def discount_cents(self, lines: tuple[after.OrderLine, ...]) -> int:
                return 100

        self.assertEqual(after.Pricer(FlatOff()).total_cents(LINES), 7800)

    def test_a_discount_never_takes_the_total_below_zero(self) -> None:
        self.assertEqual(after.Pricer(after.PercentOff(250)).total_cents(LINES), 0)

    def test_a_rule_that_answers_a_negative_number_cannot_raise_the_price(self) -> None:
        class Broken:
            def discount_cents(self, lines: tuple[after.OrderLine, ...]) -> int:
                return -500

        self.assertEqual(after.Pricer(Broken()).total_cents(LINES), 7900)

    def test_the_rule_can_change_at_runtime(self) -> None:
        pricer = after.Pricer()
        self.assertEqual(pricer.total_cents(LINES), 7900)
        pricer.rule = after.PercentOff(50)
        self.assertEqual(pricer.total_cents(LINES), 3950)

    def test_a_new_rule_needs_no_change_to_the_pricer(self) -> None:
        class SecondCheapestLineFree:
            def discount_cents(self, lines: tuple[after.OrderLine, ...]) -> int:
                prices = sorted(line.unit_price_cents for line in lines)
                return prices[1] if len(prices) > 1 else 0

        self.assertEqual(after.Pricer(SecondCheapestLineFree()).total_cents(LINES), 6100)


class SelectionTests(unittest.TestCase):
    """The policy question lives in rule_for, so it is one test, not one per branch."""

    def test_promo_and_loyalty_stack(self) -> None:
        total = after.Pricer(after.rule_for("WELCOME10", "gold")).total_cents(LINES)
        self.assertEqual(total, 7900 - 790 - 395)

    def test_unknown_code_and_tier_mean_no_discount(self) -> None:
        self.assertEqual(after.Pricer(after.rule_for("NOPE", "bronze")).total_cents(LINES), 7900)
        self.assertEqual(after.Pricer(after.rule_for(None, "standard")).total_cents(LINES), 7900)


class SmokeTests(unittest.TestCase):
    """Both demos run end to end."""

    def test_before_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            before.main()

    def test_after_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            after.main()
