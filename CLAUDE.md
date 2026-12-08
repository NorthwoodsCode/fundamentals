# Working in this repo

`fundamentals` is a public, portfolio-quality teaching reference: runnable, tested examples of programming principles, paradigms, design patterns and architecture styles. Everything must run and pass with nothing installed beyond Python 3.12 and `make`.

## Layout

- Categories are top-level packages: `workflows/`, `apis/`, `principles/`, `paradigms/`, `patterns/`, `architecture/`, `concurrency/`. Adding a category means a new directory with an `__init__.py`; `tools/catalog.py` discovers it.
- One concept per directory: `<category>/<concept>/README.md` plus `<category>/<concept>/python/`.
- Every category, concept and `python/` directory has an `__init__.py`. Names are `snake_case` and valid Python identifiers, never kebab-case, so that `python3 -m unittest discover` works from the root and `python3 -m <category>.<concept>.python.after` runs any example.
- Other languages sit beside `python/` (`typescript/`, `csharp/`) and only where the language difference is the lesson. Python first, always.
- `_template/` is the blank concept. `tools/new_concept.py` copies it. It has no `__init__.py` of its own, so test discovery skips it.
- `learning/` holds prose guides, one per directory (`learning/<topic>/README.md`), not concepts. Never add an `__init__.py` to it or its subdirectories: without one the catalog and test discovery skip it; with one `tools/catalog.py` would list the guides as a category. The concept contract, its mandatory sections and the status comment do not apply there. What does apply: be specific, use shop-domain examples, link only concepts that exist and mark planned ones in plain text, paraphrase sources and name them, and never paste copyrighted text.

## The concept contract

Scaffold with `make new NAME=<category>/<concept>`. A concept is done when all of this is true:

- `README.md` starts with `<!-- status: done -->` (`draft` while in progress) and has these headings in this order: title, one-line blockquote summary, The problem, Before, After, When to use it, When not to use it, Tradeoffs, Run it, Related.
- `python/before.py`: the naive or coupled version. Runnable, with a `main()` that shows the problem.
- `python/after.py`: the version that applies the concept. Runnable, with a `main()` that shows the payoff.
- `python/test_<concept>.py`: `unittest`, importing with `from . import after, before`. Tests both versions plus a smoke test that runs each `main()`. The "before" tests should make the pain visible (lots of setup, awkward assertions), not merely pass.
- `make test`, `make lint` and `make catalog-check` all pass. Run `make catalog` after adding or renaming a concept.
- A concept may add sibling modules beside `before.py` and `after.py` (for example `schema.py`, `serve.py`) when the after version needs infrastructure that would bury the lesson, and a non-code artifact at the concept root (for example `openapi.json`) when the artifact is the lesson. `before.py` stays standalone. Name every extra file in the README's After section.

## Code rules

- Standard library only, in examples and in tests. No third-party packages.
- Type hints on every signature. Dataclasses for data, frozen for events and values. Python 3.12 syntax is fine (`type X = ...`, `def f[T](...)`).
- `before.py` and `after.py` are each self-contained. Duplicating a few domain lines between them is intended; a reader should be able to open either file alone.
- Use the shared shop domain from the README: Orders, OrderLines, Inventory, Payments, Notifications, Warehouse, Analytics. Money is integer cents. Extend the glossary in the README before inventing a new entity.
- Realistic names from that domain. No Foo/Bar, no Animal/Dog/Cat, no Shape/Circle.
- Never import from another concept's package.
- Aim for under 200 lines per file. Move transport and utilities into sibling modules before going over. If the idea itself needs more, it is two concepts.
- Demos never block and never need the network. `main()` runs a scripted walkthrough in-process; a real server goes in a separate module, binds to 127.0.0.1, and is exercised by one test on port 0.
- Show tradeoffs in code where possible: a test that is painful to write proves coupling better than a paragraph does.
- `main()` output should read as a short narrative a person can follow without the source open. Print to stdout; do not configure global logging in a demo.
- ruff: line length 100, target py312, rules E F W I UP B. Config lives in `pyproject.toml`.

## README rules

- "When not to use it" and "Tradeoffs" are mandatory and must be specific to the concept. If they could be pasted into another concept's README unchanged, rewrite them.
- Name things in the shop domain, not in the abstract.
- Link related concepts that exist. Name a planned concept in plain text with a `(planned, path/)` marker, and turn it into a link when it lands. Nothing in the repo links to a path that is not there.
- Prefer a short ASCII flow in a code block over UML. Add a diagram only if the code does not already show the shape.

## The 4-agent workflow, applied to this repo

The most important concept in this repo (`workflows/four_agent_coding/`) is also how non-trivial additions should be made. For a new concept, run four roles instead of one long pass:

1. **Code Scout, read-only.** Read this file, the README's domain glossary, `_template/` and one finished concept. Report what the new concept should reuse, which existing concepts it should link, and anything that might conflict. Use a read-only agent for this.
2. **Builder.** Scaffold with `make new`, then write the README, both versions and the tests to the contract above, using the Scout's report.
3. **QA.** Run `make test`, both demos and `make catalog-check`. Probe what the Builder did not: the README's "Run it" commands, line lengths, the demo from a different working directory, an empty or odd input to the example.
4. **Reviewer.** Review the diff with fresh context, in a separate agent or a review pass, for correctness, stdlib-only, the shop-domain rule, and whether "When not to use it" and "Tradeoffs" are specific to the concept.

Findings go back to the Builder. The owner approves and commits.

## Workflow

- Do not commit or push unless asked.
- Do not add dependencies, build steps or packaging. The point is that it runs with nothing installed.
- Do not turn this into an algorithms repo. Data structure and algorithm drills are out of scope until the owner says otherwise.
