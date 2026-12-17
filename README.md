# fundamentals

[![ci](https://github.com/NorthwoodsCode/fundamentals/actions/workflows/ci.yml/badge.svg)](https://github.com/NorthwoodsCode/fundamentals/actions/workflows/ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

By [Brandon S. Clark](https://northwoodscode.github.io/resume/), Senior Software Engineer (AWS backend / cloud platform).

**Runnable, tested examples of the programming principles, paradigms, patterns and architecture styles that keep coming up.**

Every concept is one folder with the same shape: a README that explains the problem, a `before.py` that shows the naive version, an `after.py` that applies the idea, and tests that prove both. All examples use the same small domain, an online shop, so you can see how the ideas compose instead of meeting a new zoo of animals in every folder.

Nothing to install to run or test it: Python 3.12 and `make`. Only `make lint` needs ruff, and the Swagger page at `/docs` loads from a CDN.

## Start here: the 4-agent AI coding workflow

Four narrow roles work one change. A read-only **Code Scout** investigates the repository and reports relevant files, dependencies and risks. A **Builder** implements the agreed change from that report. An independent **QA agent** runs the acceptance criteria and probes edge cases. A **Reviewer** inspects the diff for bugs, security problems, maintainability and missed requirements. Findings go back to the Builder until both gates pass. A human writes the requirements and acceptance criteria up front and approves the merge at the end.

The worked example, with a runnable simulation and tests, is in [workflows/four_agent_coding/](workflows/four_agent_coding/). It is the most important concept in this repo, because it is how the rest of them should be built. The same four roles run live, as Claude Code sessions with the gates kept in code, in [quadflow](https://github.com/NorthwoodsCode/quadflow).

## Learning How to Learn

[Learning How to Learn](learning/learning_how_to_learn/) applies Barbara Oakley's books and video lessons to the examples here: predict, study, recall, check and return later. Start with a short event-driven study session, then use the adjustable review schedule, recall page and exercises for each finished concept. The guide links books, YouTube talks and the full course, distinguishes research from repo-specific practice suggestions, and explains how to use an AI assistant for hints and feedback.

`learning/` holds prose guides and exercises outside the generated runnable-concept catalog.

## Catalog

<!-- catalog:start -->
| Category | Concept | What it buys you | Status |
|---|---|---|---|
| workflows | [4-agent AI coding workflow](workflows/four_agent_coding/) | Four narrow roles, explicit handoffs, and a human who approves against evidence instead of a verdict. | done |
| apis | [Contract-first APIs with OpenAPI](apis/contract_first_openapi/) | Write the OpenAPI document first and make it the only source of truth: the server routes, validates, documents and mocks itself from it, consumers build against its examples, and CI holds both sides to it. | done |
| principles | [SOLID](principles/solid/) | Five questions about where to draw a class boundary, asked of one order service that breaks all of them and answered by the split that fixes them. Each one comes down to: what forces this class to change? | done |
| paradigms | [Object-oriented programming](paradigms/oop/) | Put the rules about an order next to the data they protect, so nobody can make an order invalid, and hand the work that needs other parts of the shop to named collaborators. | done |
| patterns | [Strategy](patterns/strategy/) | Put each pricing rule behind the same one-method interface and hand the pricer whichever one applies. Adding a rule is a new class, not another branch in a function everyone depends on. | done |
| architecture | [Event-driven architecture](architecture/event_driven/) | Components publish facts about what happened; whoever cares subscribes. The code that did the work never has to know who is listening. | done |
| concurrency | [Race conditions and locks](concurrency/race_conditions/) | Two threads that both check the stock and then both take it will sell the last mug twice. A lock makes the check and the change one step, at the price of every thread waiting its turn for it. | done |
<!-- catalog:end -->

## Run it

```bash
make test                                                  # every concept's tests
python3 -m workflows.four_agent_coding.python.after        # the 4-agent workflow demo
python3 -m architecture.event_driven.python.after          # another concept's demo
python3 -m apis.contract_first_openapi.python.serve 8000   # a live API; Swagger UI at /docs needs internet
make help                                                  # everything else
```

## How a concept is laid out

```
patterns/strategy/
  README.md            the problem, before, after, when to use it, when not to, tradeoffs
  python/
    before.py          the naive version, runnable
    after.py           the version that applies the idea, runnable
    test_strategy.py   tests for both; the "before" tests show where it hurts
```

A concept may add sibling modules beside `after.py`, or an artifact at its root when the artifact is the lesson, as `apis/contract_first_openapi/` does with `openapi.json`, `app.py`, `schema.py`, `serve.py` and `docs.py`. `before.py` always stands alone, and the concept README names every extra file.

Concept and code directory names are `snake_case` because those directories are Python packages. That is what lets `make test` discover their tests from the root and lets you run any example with `python3 -m`. The prose guides under `learning/` have no `__init__.py` files.

Other languages go beside `python/` (`typescript/`, `csharp/`) only where the language difference is the lesson. Python comes first everywhere.

## The shared domain

A small online shop. Customers place **Orders** made of **OrderLines** (a SKU, a quantity, a unit price). **Inventory** reserves stock, **Payments** charge the customer, **Notifications** send email, the **Warehouse** picks and ships, **Analytics** counts revenue. A **Customer** is identified by email. An **Order** has a server-assigned id and a status: pending, paid, shipped or cancelled. **Loyalty** awards points and an **Audit log** records every event. **Pricing rules** take money off an order's subtotal before payment: a percentage off, a bulk deal on one SKU, a loyalty tier; a **promo code** selects one. Money is integer cents everywhere.

Each concept re-declares only the slice it needs, so every folder stands on its own and nothing imports across concepts.

## Adding a concept

```bash
make new NAME=patterns/strategy   # copies _template/ and wires up the packages
# fill in README.md, python/before.py, python/after.py, python/test_strategy.py
make test
make catalog                      # regenerates the table above
make check                        # test, catalog-check and lint: what CI runs (lint needs ruff)
```

A concept is done when its README has real content under every heading, both versions run, the tests pass, the status comment at the top of its README says `done`, and `make check` passes. CLAUDE.md holds the full contract.

## Scope

In: the 4-agent AI coding workflow and other engineering workflows, API design with contract-first OpenAPI as its centerpiece, principles (SOLID and friends), paradigms (OOP, functional, procedural), design patterns, architecture styles (event-driven, layered, hexagonal, CQRS), and concurrency basics. Plus one prose area, `learning/`, on how to study all of it.

Out, for now: data structure and algorithm drills. There are better places for those, and they would drown everything else.

## Roadmap

Every category has its first concept. Next up: Observer and Pipeline under `patterns/`, pub/sub and CQRS under `architecture/`, and Single responsibility and Dependency inversion as their own write-ups under `principles/`. One folder at a time.

The `apis/` section continues from the contract-first centerpiece with error handling and problem details, versioning and compatible evolution, pagination and filtering, idempotency keys and retries, consumer-driven contract tests, and authentication basics.

## See also

- [quadflow](https://github.com/NorthwoodsCode/quadflow): the four-agent workflow run live as Claude Code sessions, with the gates kept in code.
- [dealer-quote-to-order](https://github.com/NorthwoodsCode/dealer-quote-to-order): a spec-first .NET 10 and React proof of concept on synthetic data.
- [ai-cyber-defense-accelerator](https://github.com/NorthwoodsCode/ai-cyber-defense-accelerator): a fictional-data demo of AI-assisted security findings becoming owned, approved and verified remediation work ([live site](https://northwoodscode.github.io/ai-cyber-defense-accelerator/)).
- [Resume site](https://northwoodscode.github.io/resume/)

## License

[MIT](LICENSE)
