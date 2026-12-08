<!-- status: done -->
# Strategy

> Put each pricing rule behind the same one-method interface and hand the pricer whichever one applies. Adding a rule is a new class, not another branch in a function everyone depends on.

## The problem

The shop has promo codes and loyalty tiers, and marketing invents a new rule every month. The obvious home for them is one `total_cents` function with an `if` per rule. It works for the first two. By the fourth:

- Every new rule is an edit to the function every order goes through, and every edit re-tests every branch.
- The branches interact by accident. `WELCOME10` returns early, so a gold customer who uses it silently loses their 5%. `MUGS2` falls through to the loyalty check and `BEANS3` does not, and nobody decided that.
- Numbers get baked in. The beans rule subtracts 1800 because that was the price the day it was written. When beans drop to 1500 the shop gives 1800 off.
- To test the loyalty rule you have to know which codes bypass it. There is no way to test one rule alone.

## Before

[python/before.py](python/before.py): `total_cents(lines, promo_code, loyalty_tier)` is an `if`/`elif` chain over three promo codes and one loyalty tier. The demo asks the two questions marketing always asks, "can these stack?" and "what happens when the price changes?", and the chain gets both wrong.

`ChainTests` shows the cost. `test_but_a_gold_customer_with_the_welcome_code_loses_their_five_percent` asserts the surprise, and `test_to_test_loyalty_alone_you_must_know_which_codes_bypass_it` has three assertions because loyalty behaves differently behind each code.

## After

[python/after.py](python/after.py) makes the rule a thing you can hold:

1. `PricingRule` is a protocol with one method, `discount_cents(lines)`. Each rule answers it alone: `PercentOff`, `BulkOnSku` (which reads the price from the line, so a price change cannot break it), `PercentOffSku`, and `NoDiscount`. All are frozen dataclasses with no state beyond their parameters.
2. `Pricer` holds one rule and asks it. It subtracts the answer from the subtotal, clamped so the total stays between zero and the subtotal whatever the rule answers. It does not know which rule it has, so `PricerTests` can test it with rules written for the test.
3. Composites are rules too. `Stacked` adds its rules up, `Best` picks the largest. That makes the policy question, "do promo codes and loyalty stack?", a single line in `rule_for`, instead of a property of which branch happens to return first.

The demo ends with marketing's next request implemented as a new class inside `main()`, handed to a `Pricer` that did not change, first alone and then inside `Best` next to the 10% rule.

```
before                                      after
------                                      -----
total_cents(lines, code, tier)              Pricer(rule).total_cents(lines)
  if code == "WELCOME10": ...                 rule = rule_for(code, tier)
  elif code == "BEANS3": ...                        = Stacked((PROMO_CODES[code], LOYALTY[tier]))
  elif code == "MUGS2": ...                   PROMO_CODES = {"WELCOME10": PercentOff(10),
  if tier == "gold": ...                                     "BEANS3": BulkOnSku("beans", 3, 1), ...}
                                              new rule = new class, no edit to Pricer
```

## When to use it

- One decision with several interchangeable answers that vary independently of the caller: pricing rules, shipping cost calculators, tax regimes, retry policies.
- The set grows. If marketing will add a rule next month, the chain will be edited next month.
- The choice is made at runtime from data: a promo code, a customer tier, a config flag.
- You need to test each answer alone, or to test the caller with an answer that does not exist in production.

## When not to use it

- Two rules that will never change. `if tier == "gold": subtotal -= subtotal // 20` is one line everyone can read. Three classes and a protocol are not an improvement on it.
- The variation is a number, not a behaviour. If every tier is "some percent off", `LOYALTY = {"gold": 5, "silver": 2}` and one `PercentOff` is the whole design.
- The rules need more than the caller can give them. A rule that needs the customer's history, the date and the warehouse's stock has outgrown `discount_cents(lines)`, and widening the signature for one rule widens it for all of them.
- The behaviour is a pipeline, not a choice. Rules that all run, in order, each transforming the result, want Pipeline (planned, `patterns/pipeline/`), not Strategy.

## Tradeoffs

- **One function becomes six classes.** In `before.py` everything is on one screen. In `after.py` you follow `rule_for` to `PROMO_CODES` to `BulkOnSku` to see what `BEANS3` does. Keep the selection table next to the rules so the trip is short.
- **The selection policy does not disappear.** Somebody still maps codes to rules and decides whether they stack. `rule_for` is that somebody. The pattern moves the decision to one named place; it does not remove it.
- **Composites need their own semantics.** `Stacked` can exceed the subtotal, so `Pricer` clamps. `Best` of nothing is zero. Each composite is a small design in itself.
- **The interface is a contract you now have to keep.** Every rule gets exactly `lines`. The first rule that needs the customer forces a signature change on all of them, or a second protocol.
- **Stateless rules are the easy case.** A frozen dataclass per rule is simple because none of them remembers anything. A rule that counts uses per customer is a different object with a different lifetime.

## Run it

```bash
python3 -m patterns.strategy.python.before
python3 -m patterns.strategy.python.after
python3 -m unittest patterns.strategy.python.test_strategy -v
```

## Related

- [Learning How to Learn: Strategy exercise](../../learning/learning_how_to_learn/README.md#strategy) adds a free-shipping rule and a weekend-only rule, and asks when a plain `if` would have done.
- [Object-oriented programming](../../paradigms/oop/) is where holding a collaborator comes from. Its `Checkout` holds an inventory and a payments provider and pays the order; `Pricer` here holds one rule and only prices the lines. A strategy is a collaborator for exactly one decision.
- [Event-driven architecture](../../architecture/event_driven/) is the other way to stop a class from knowing who it calls: there, many reactions to one fact; here, one answer from a chosen rule.
- SOLID (planned, `principles/solid/`) names what this buys: `Pricer` is open to new rules and closed to edits, and it depends on the `PricingRule` abstraction rather than on any rule.
- Pipeline (planned, `patterns/pipeline/`) is the shape to reach for when every rule runs and the order matters.
