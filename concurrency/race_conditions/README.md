<!-- status: done -->
# Race conditions and locks

> Two threads that both check the stock and then both take it will sell the last mug twice. A lock makes the check and the change one step, at the price of every thread waiting its turn for it.

## The problem

`Inventory.reserve` reads the stock, decides there is enough, and subtracts. Three lines, obviously correct, and correct for as long as one thread runs them. The web server runs a thread per request. Two customers click "buy" on the last mug within the same millisecond:

- Both threads read `stock == 1` and both decide there is enough. Then both subtract. The shop has sold one mug twice and `stock` is `-1`.
- The window is a few bytecodes wide, so it almost never happens in development. It happens in production on launch day, which is when the stock is low and the clicks are many.
- A test cannot catch it by running the code many times. The test passes a thousand times and the bug is still there.
- The usual fix, "check again before subtracting", is the same bug with a narrower window.

## Before

[python/before.py](python/before.py): `Inventory.reserve` is check-then-act with a `between` hook in the gap. The hook does nothing by default and stands for "the OS switched threads here". The demo runs two hundred customers at one mug with no hook and usually looks fine. Then it hands the hook a `threading.Barrier`, which holds every thread at the gap until all of them arrive, and two customers both get the last mug. Then twenty do.

`CheckThenActTests` shows the cost. `test_two_customers_can_both_get_the_last_mug` asserts a stock of `-1`, and the barrier is what makes the assertion certain instead of occasional.

## After

[python/after.py](python/after.py) adds one `threading.Lock` and one `with` block:

1. `reserve` does its check, its pause and its subtraction inside `with self._lock`. A second thread that calls `reserve` blocks at the `with` until the first one leaves. The gap is still there; nobody else can be in it.
2. `reserve_many` takes the same lock once for a whole order, so a mug-and-beans order cannot reserve the mug and then fail on the beans with the mug gone.
3. `release` takes the lock too. Every method that touches `stock` goes through the same door, or the lock protects nothing.

`LockedTests.test_only_one_thread_is_ever_between_the_check_and_the_act` runs fifty customers at ten mugs through a probe that counts how many threads are in the gap at once, and the answer is one. The last test puts the barrier hook back under the lock and shows what that does: the first thread holds the lock while it waits for the second, the second waits for the lock, and only the barrier's timeout ends it. Never wait for another thread while holding a lock.

```
before                                  after
------                                  -----
thread A: read stock -> 1               thread A: acquire ---- read 1 -> subtract -> 0 -- release
thread B:   read stock -> 1             thread B:   wait ........................ acquire -> read 0 -> no
thread A:     subtract -> 0
thread B:       subtract -> -1
```

## When to use it

- Shared mutable state touched by more than one thread: a stock level, a counter, a cache, a pool of connections.
- Any check-then-act or read-modify-write on that state. `if stock >= n: stock -= n` and `count += 1` are both two steps that look like one.
- An operation that must be all or nothing across several values, like `reserve_many`. One lock around the whole thing is the simplest transaction there is.
- The state lives in this process. A lock is a promise between threads of one interpreter.

## When not to use it

- Nothing is shared. Give each thread its own data, or pass messages through a `queue.Queue`, and there is nothing to lock.
- The state lives somewhere else. Two web servers in front of one database each have their own lock and their own copy of the problem. That case wants an atomic conditional update in the database, `UPDATE stock SET count = count - 1 WHERE sku = ? AND count >= 1`, or a transaction, not a `threading.Lock`.
- The work inside the lock is slow. A lock around a network call serializes every caller behind that call. Take the lock for the decision, not for the I/O.
- The code is single-threaded and `async`. Coroutines switch only at `await`, so check-then-act with no `await` in between is already one step. Put an `await` in the gap and the bug is back, with `asyncio.Lock` as the fix.

## Tradeoffs

- **Correctness for throughput.** Fifty customers now wait for one lock. The demo prints the wall time so the cost is visible. Hold the lock for as few lines as possible and never for a sleep, a request or a print.
- **A lock only protects code that takes it.** `stock` is still a public dict. One method that touches it without the lock reopens the race for everyone. Either every method takes the lock or the dict is private.
- **Locks do not compose.** Two locked inventories cannot be combined into one atomic transfer without a third lock, and the moment two threads take two locks in different orders, both wait forever. Pick an order and keep it.
- **Waiting inside a lock is a deadlock waiting to happen.** The last test shows the shape: hold the lock, wait for someone who needs it. Barriers, joins, queue gets and condition waits all count.
- **The GIL does not save you.** In CPython it makes each bytecode atomic. `stock -= 1` is several bytecodes, and the interpreter can switch threads between any two of them.
- **Concurrency bugs need hooks to test.** The `between` hook exists so a test can put a thread exactly where the race is. Without a seam like it, the only test is luck.

## Run it

```bash
python3 -m concurrency.race_conditions.python.before
python3 -m concurrency.race_conditions.python.after
python3 -m unittest concurrency.race_conditions.python.test_race_conditions -v
```

## Related

- [Learning How to Learn: concurrency exercise](../../learning/learning_how_to_learn/README.md#race-conditions-and-locks) adds per-SKU locks and asks what happens when two orders take them in different orders.
- [Object-oriented programming](../../paradigms/oop/) ends its tradeoffs with the sentence this concept starts from: a mutable object shared by two threads needs a lock.
- [Event-driven architecture](../../architecture/event_driven/) moves to a broker eventually, and then every handler runs on its own thread or process. Two handlers that each check the stock and then write it are this race again, one process wider, and the lock becomes a database transaction or a row lock.
- [Contract-first APIs](../../apis/contract_first_openapi/) serves each request on its own thread and keeps its orders in an unguarded dict, which is fine for a demo and exactly this problem in production.
