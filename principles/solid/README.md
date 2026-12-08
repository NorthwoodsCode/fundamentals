<!-- status: done -->
# SOLID

> Five questions about where to draw a class boundary, asked of one order service that breaks all of them and answered by the split that fixes them. Each one comes down to: what forces this class to change?

## The problem

`OrderService.place` prices the order, reserves stock, charges the card, sends the confirmation and writes the audit line. It is forty lines and every team in the shop has a reason to edit it:

- Marketing's next promo code is another branch in `total_cents`. Every promo so far has been one, and each edit re-tests the others.
- The service builds its own `CardProvider` with a live key. There is no way to place an order in a test without going through it.
- `Notifier` has `send_email` and `send_sms`. `SmsNotifier` has no mail server, so it inherits the `NotImplementedError`, and a texting customer gets charged and then the confirmation crashes.
- `DropShipInventory` is an `Inventory` whose `release` raises, because the supplier ships direct and "release" seemed not to apply. When a drop-ship customer's card declines, the service's own cleanup throws, and the error that reaches the top is about stock, not the card.
- Finance wants the audit in a file and support wants refunds. Both are edits to the same class, and each one risks the other's work.

## Before

[python/before.py](python/before.py): `OrderService` owns pricing, stock, payment, notification, audit and the email wording. The demo places one order, then shows a texting customer being charged before the crash, a declined card reported as a stock error, and the payment client nobody chose.

`GodServiceTests` shows the cost. `test_an_sms_customer_is_charged_and_then_the_confirmation_crashes` has to assert that the money was taken, and `test_a_declined_card_on_drop_ship_stock_reports_the_wrong_error` matches on the wrong exception because that is the one you get.

## After

[python/after.py](python/after.py) draws one boundary per letter:

- **S, single responsibility.** `OrderPlacer` runs the steps of placing an order and owns none of them. `Pricing` changes when pricing changes, `AuditLog` when the audit format changes, `Mailbox` when email does. One reason to change each.
- **O, open/closed.** `Pricing` holds a table of `DiscountRule` objects. Marketing's next promo is a new class and a new table entry; `Pricing.total_cents` and `OrderPlacer` are not edited. The demo adds `MUGS2` inside `main()`.
- **L, Liskov substitution.** `Inventory` states its contract in its docstring: reserve raises if it cannot, release after a reserve always succeeds. `DropShipInventory` keeps it by making both no-ops. `LiskovTests.check_contract` runs the same assertions against both, and the declined card on drop-ship stock now reports "card declined".
- **I, interface segregation.** `EmailSender` and `SmsSender` are separate one-method protocols. `Mailbox` implements the first, `Phone` the second, and `OrderPlacer` asks only for an `EmailSender`. A type checker refuses a `Phone` there. Python at runtime does not, and `InterfaceSegregationTests` shows the crash that follows.
- **D, dependency inversion.** `OrderPlacer` takes a `PaymentGateway` protocol, not a `CardProvider`. The real client is built once in `main()`, the composition root, with the key from config. Tests hand in a three-line class.

```
before                                      after
------                                      -----
OrderService                                OrderPlacer(pricing, inventory, payments, mail, audit)
  total_cents: if/elif per promo       O      Pricing{code -> DiscountRule}
  self.payments = CardProvider(key)    D      payments: PaymentGateway, handed in
  notifier.send_email (any Notifier)   I      mail: EmailSender, one method
  inventory.release -> raises          L      Inventory contract kept by every subtype
  pricing+stock+pay+mail+audit         S      one class per reason to change
```

## When to use it

- A class that several teams edit for unrelated reasons. Count the reasons; each one is a candidate boundary.
- A branch that grows every month. Promo codes, shipping methods, tax regimes. Open/closed turns the next edit into the next entry.
- A subclass that overrides a method to raise or to do nothing surprising. That is the Liskov alarm, and it means the base class promised too much or the subtype is not one.
- An interface with methods some implementers cannot honour. Split it along what callers actually need.
- A class that constructs its own collaborators. If a test cannot replace it, neither can the next environment.

## When not to use it

- A script or a one-off tool. Five abstractions around sixty lines is a worse program than the sixty lines.
- A protocol with one implementation that will stay that way. `PaymentGateway` earns its place because tests need a fake. An `AuditLogProtocol` with one `AuditLog` behind it is ceremony.
- Single responsibility pushed to one method per class. `OrderPlacer` still does five things in sequence, and that is its one job: the sequence. Splitting the steps into five classes with one method each moves the problem into a sixth class that calls them.
- Inheritance for substitution when composition is simpler. `DropShipInventory` keeps the contract because the contract is small. If "no-op inventory" needed its own rules, a `StockPolicy` collaborator would beat a subclass.
- Dependency inversion without a composition root. If nobody owns the place where the real objects are built, every constructor grows arguments and nothing got simpler.

## Tradeoffs

- **Five small classes for one big one.** `before.py` is one screen. `after.py` is twice as long, and reading `place` means following four names to four classes. Keep the collaborators next to the thing that uses them.
- **The composition root is a real file.** `main()` builds eight objects and wires them. In a real shop that is a module someone has to own, and it is where the live key, the real provider and the real mail server live.
- **A contract in a docstring is a contract in a docstring.** Python will not stop `DropShipInventory.release` from raising. `LiskovTests.check_contract` does. Substitutability is a promise you have to test. The same goes for the one-method protocols: nothing at runtime stops a `Phone` being handed in as `mail`, and the call fails after the charge. A type checker catches it, and so does a test.
- **The principles are heuristics, not laws.** The test of a boundary is a reason to change you have actually seen. A boundary drawn for a reason that never arrives is indirection with no payoff.
- **Abstractions have a cost at every call site.** A protocol means a reader cannot jump to the implementation. Name protocols by the capability and keep them to one or two methods, so the cost is small.

## Run it

```bash
python3 -m principles.solid.python.before
python3 -m principles.solid.python.after
python3 -m unittest principles.solid.python.test_solid -v
```

## Related

- [Learning How to Learn: SOLID exercise](../../learning/learning_how_to_learn/README.md#solid) adds SMS confirmations and a refund path and asks which letter tells you where each one goes.
- [Object-oriented programming](../../paradigms/oop/) draws the first boundary: what belongs to the order and what needs a collaborator. SOLID is what to do when the collaborators multiply.
- [Strategy](../../patterns/strategy/) is open/closed with a name: `DiscountRule` here is `PricingRule` there.
- [Event-driven architecture](../../architecture/event_driven/) is dependency inversion at system scale: `OrderService` depends on a bus, not on the reactions.
- [4-agent AI coding workflow](../../workflows/four_agent_coding/) is single responsibility applied to people and agents: each role has one job, and the solo agent has four.
