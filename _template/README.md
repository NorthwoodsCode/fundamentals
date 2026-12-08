<!-- status: draft -->
# {{TITLE}}

> One sentence: what this is and what it buys you.

## The problem

What goes wrong without it. Use the shop domain and be concrete: which class grows, which test gets painful, which change breaks what.

## Before

What `python/before.py` does and exactly where it hurts. Point at the test that shows the pain.

## After

What `python/after.py` changes, and just as important, what did not have to change.

## When to use it

- Specific situations, in the shop domain.

## When not to use it

- Specific situations where this makes things worse. This section is mandatory and must not be boilerplate.

## Tradeoffs

- **What you give up.** And what to do about it.

## Run it

```bash
python3 -m {{MODULE}}.before
python3 -m {{MODULE}}.after
python3 -m unittest {{MODULE}}.test_{{CONCEPT}} -v
```

## Related

- `[A finished concept](../../category/concept/)` and how it relates. A planned concept is plain text, never a link: Observer (planned, `patterns/observer/`).
