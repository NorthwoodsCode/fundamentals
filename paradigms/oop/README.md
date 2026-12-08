<!-- status: done -->
# Object-oriented programming

> Put the rules about an order next to the data they protect, so nobody can make an order invalid, and hand the work that needs other parts of the shop to named collaborators.

## The problem

An order has rules. You cannot ship one that has not been paid for, you cannot add a line to one that has, and you cannot cancel one that left the warehouse this morning. Its total is the sum of quantity times unit price. With a dict and some functions, those rules live wherever someone last needed them:

- `pay` checks that the order is pending. `ship`, written a month later by the warehouse team, does not know that "paid" exists.
- Any code can write any key. A support script sets `order["status"]` directly and no function was even called.
- The total is computed in two places, and the receipt printer forgot the quantity. Both are right by their own definition.
- A test can check that one function follows the convention. It cannot check that the convention holds, because nothing holds it.

## Before

[python/before.py](python/before.py): `new_order` returns a dict, and `add_line`, `total_cents`, `pay`, `ship`, `receipt_text` and `cancel` are free functions written by four different people. The demo ships an unpaid order, adds a line to it after that, cancels it after it shipped, and prints two different totals for it.

`DictOrderTests` shows the cost. Each test records something that happens to work: `test_but_ship_does_not_know_about_paid` asserts that an unpaid order shipped, and `test_anyone_can_write_any_key` breaks the order without calling a single function.

## After

[python/after.py](python/after.py) draws one line: what belongs to the order, and what needs the rest of the shop.

1. `Order` keeps its lines and status private. Every way to change it is a method, and every method checks the rule first: `add_line` needs pending, `mark_paid` needs pending and at least one line, `mark_shipped` needs paid, and `cancel` refuses once shipped. `ensure_payable` is the `mark_paid` check on its own, so a caller can ask before anything moves. There is no setter for `status`, `lines` returns a copy, and `total_cents` has one definition. `OrderLine` is a frozen dataclass that rejects a zero quantity in `__post_init__`, so a bad line never exists.
2. `Checkout` holds the collaborators the order's rules do not need: an `Inventory` to reserve stock and a `Payments` protocol to charge the card. It asks `ensure_payable` first, so an order that cannot be paid is never charged, then reserves, charges, undoes the reservation if the charge fails, and tells the order what happened through `mark_paid`. The order never sees a card or a warehouse.

The split is the lesson. A rule that needs only the order's own data is a method on the order. Work that needs another part of the shop goes to a collaborator that is passed in, so it can be swapped: `CheckoutTests.test_any_payments_collaborator_will_do` pays with a three-line class.

[infographic-prompt.txt](infographic-prompt.txt) is a prompt for an image model that draws this split as a poster, in the same shop domain, so the picture and the code agree.

```
before                                     after
------                                     -----
dict <- pay          checks "pending"      Order.add_line      needs pending
     <- ship         checks nothing        Order.mark_paid     needs pending and a line
     <- add_line     checks nothing        Order.mark_shipped  needs paid
     <- cancel       checks nothing        Order.cancel        refuses shipped
     <- anyone       writes any key        Order.total_cents   one definition
                                           Checkout.pay        ensure_payable, Inventory, Payments, mark_paid
```

## When to use it

- Data with invariants: an order's status, a stock level that cannot go negative, a line whose quantity is at least one. If a wrong value is a bug, make it impossible to build.
- A state machine. Pending, paid, shipped and cancelled, with rules about which moves are allowed, is the textbook case for methods that check before they change.
- Several callers that must all follow the same rules. The warehouse, support and finance all touch orders, and one class means one set of rules.
- Behaviour that needs swapping. A `Payments` collaborator behind a protocol is a card provider in production and a stub in a test.

## When not to use it

- Plain data with no rules. An analytics row of `{"sku": "mug", "sold": 12}` gains nothing from a class. A frozen dataclass or a dict is right.
- A function that turns input into output. `dollars(cents)` does not want to be an object.
- Rules that span many objects. Whether the shop can accept an order depends on stock, the customer's card and the day's capacity. That is a service with collaborators, not a method on `Order`, which is why `Checkout` exists.
- Modelling the real world. `Order` has `mark_shipped` because the status rule needs enforcing, not because orders ship. Model the rules, not the nouns.

## Tradeoffs

- **Invariants for indirection.** In `before.py` you read one dict literal and know its shape. In `after.py` you read the methods to learn the same thing, and `order["status"] = "paid"` becomes `order.mark_paid(receipt)`. The methods are the point, and they are also more to read.
- **Encapsulation is a convention in Python.** `_lines` is private by agreement. Anyone can write `order._lines.append(...)`, and the leading underscore only tells them they should not. The property that returns a tuple closes the door for the honest.
- **The order cannot sequence its collaborators.** `Checkout.pay` reserves, charges, and undoes the reservation when the card declines. That orchestration and its failure handling live outside the object, and they are the hardest part to get right. One part is order: `pay` asks `ensure_payable` before the card, because the order's own guard in `mark_paid` would fire only after the money moved.
- **State machines grow.** Four statuses and five rules fit in one class. Twelve statuses with refunds, partial shipments and holds do not, and the next step is a table of allowed transitions.
- **Objects that mutate are harder to share.** A frozen `OrderLine` can be handed to anyone. A mutable `Order` handed to two threads needs a lock, which is its own concept.

## Run it

```bash
python3 -m paradigms.oop.python.before
python3 -m paradigms.oop.python.after
python3 -m unittest paradigms.oop.python.test_oop -v
```

## Related

- [Learning How to Learn: OOP exercise](../../learning/learning_how_to_learn/README.md#object-oriented-programming) asks which rules belong with the data and which need a collaborator.
- [Event-driven architecture](../../architecture/event_driven/) is what `Checkout` grows into once the things that happen after payment stop being its business.
- [Contract-first APIs](../../apis/contract_first_openapi/) is the same idea at the network edge: the schema makes an invalid order impossible to send, the class makes it impossible to build.
- SOLID (planned, `principles/solid/`) takes a `Checkout` that grew too many jobs apart along the same seam: one reason to change per class, collaborators behind abstractions.
- Strategy (planned, `patterns/strategy/`) is a collaborator for one decision, the pricing rule, chosen at runtime.
