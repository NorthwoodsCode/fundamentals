"""After: four narrow roles, explicit handoffs, and a loop that sends findings back to the Builder.

Run it:  python3 -m workflows.four_agent_coding.python.after
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol, cast

# --- the repository the agents work on: a slice of the shop, kept as source text ---------

Repo = dict[str, str]  # path -> source
Lines = list[tuple[int, int]]  # (quantity, unit price in cents)

SHOP: Repo = {
    "pricing.py": (
        "def total_cents(lines):\n"
        "    return sum(qty * unit_price_cents for qty, unit_price_cents in lines)\n"
    ),
    "checkout.py": (
        "from pricing import total_cents\n"
        "\n"
        "\n"
        "def charge(card, lines):\n"
        "    return card.charge(total_cents(lines))\n"
    ),
}


def load_total_cents(source: str) -> Callable[[Lines], int]:
    """Run candidate pricing code the way CI would. Demo only: never exec untrusted input."""
    namespace: dict[str, object] = {}
    exec(source, namespace)
    return cast(Callable[[Lines], int], namespace["total_cents"])


# --- the handoff artifacts. Each role produces one; the next role consumes it ------------


@dataclass(frozen=True)
class Criterion:
    name: str
    lines: Lines
    expected_cents: int


@dataclass(frozen=True)
class Task:
    """Written by the human orchestrator. The acceptance criteria are the contract."""

    requirement: str
    acceptance: tuple[Criterion, ...]


@dataclass(frozen=True)
class ScoutReport:
    relevant_files: tuple[str, ...]
    callers: tuple[str, ...]
    risks: tuple[str, ...]


@dataclass(frozen=True)
class Change:
    path: str
    new_source: str
    rationale: str


@dataclass(frozen=True)
class QAReport:
    passed: bool
    failures: tuple[str, ...]


@dataclass(frozen=True)
class Review:
    approved: bool
    findings: tuple[str, ...]


# --- the four roles as contracts. Any of them could be a model behind an API -------------


class Scout(Protocol):
    def investigate(self, repo: Repo, task: Task) -> ScoutReport: ...


class Builder(Protocol):
    def implement(
        self, repo: Repo, task: Task, report: ScoutReport, feedback: tuple[str, ...]
    ) -> Change: ...


class QA(Protocol):
    def verify(self, repo: Repo, change: Change, task: Task) -> QAReport: ...


class Reviewer(Protocol):
    def review(self, change: Change, report: ScoutReport) -> Review: ...


# --- scripted stand-ins, so the workflow runs and is tested with nothing installed --------


class GrepScout:
    """Read-only. It searches; it never edits."""

    def investigate(self, repo: Repo, task: Task) -> ScoutReport:
        relevant = tuple(path for path, src in repo.items() if "def total_cents" in src)
        callers = tuple(p for p, src in repo.items() if p not in relevant and "total_cents(" in src)
        risks = (f"total_cents is called from {', '.join(callers)}: keep its signature",)
        return ScoutReport(relevant, callers, risks if callers else ())


class ScriptedBuilder:
    """Stands in for a model. Its first attempt reads "$100 or more" as "over $100"."""

    FIRST = (
        "def total_cents(lines):\n"
        "    subtotal = sum(qty * unit_price_cents for qty, unit_price_cents in lines)\n"
        "    if subtotal > 10000:\n"
        "        return subtotal * 90 // 100\n"
        "    return subtotal\n"
    )
    FIXED = (
        "DISCOUNT_FROM_CENTS = 10_000  # $100 or more\n"
        "\n"
        "\n"
        "def total_cents(lines):\n"
        "    subtotal = sum(qty * unit_price_cents for qty, unit_price_cents in lines)\n"
        "    if subtotal >= DISCOUNT_FROM_CENTS:\n"
        "        return subtotal * 90 // 100\n"
        "    return subtotal\n"
    )

    def implement(
        self, repo: Repo, task: Task, report: ScoutReport, feedback: tuple[str, ...]
    ) -> Change:
        source = self.FIXED if feedback else self.FIRST
        why = "revised after findings" if feedback else "10% off above the threshold"
        return Change(report.relevant_files[0], source, why)


class AcceptanceQA:
    """Independent: it checks the human's acceptance criteria, not the Builder's claims."""

    def verify(self, repo: Repo, change: Change, task: Task) -> QAReport:
        candidate = {**repo, change.path: change.new_source}
        try:
            total = load_total_cents(candidate["pricing.py"])
        except Exception as exc:
            return QAReport(False, (f"{change.path} does not load: {exc!r}",))
        probes = (*task.acceptance, Criterion("QA probe: an empty order totals zero", [], 0))
        failures = []
        for criterion in probes:
            try:
                got: object = total(criterion.lines)
            except Exception as exc:
                got = type(exc).__name__
            if got != criterion.expected_cents:
                failures.append(f"{criterion.name}: expected {criterion.expected_cents}, got {got}")
        return QAReport(not failures, tuple(failures))


class StaticReviewer:
    """Independent of QA: it reads the diff for things tests do not catch."""

    def review(self, change: Change, report: ScoutReport) -> Review:
        src, findings = change.new_source, []
        if "def total_cents(lines)" not in src:
            findings.append("signature of total_cents changed; see the Scout's risks")
        if re.search(r"(?<!/)/(?!/)|\b0\.9\b|float\(", src):
            findings.append("money math must stay in integer cents")
        if re.search(r"^\s*if .*\b\d{4,}\b", src, re.MULTILINE):
            findings.append("magic number in a condition: name the threshold")
        return Review(not findings, tuple(findings))


# --- the orchestration: run the roles, loop on findings, stop at the human ---------------


@dataclass
class Outcome:
    status: str
    rounds: int
    change: Change | None
    log: list[str] = field(default_factory=list)


class Workflow:
    """Scout once, then Builder -> QA + Reviewer until both pass or the budget runs out."""

    def __init__(
        self,
        scout: Scout,
        builder: Builder,
        qa: QA,
        reviewer: Reviewer,
        max_rounds: int = 3,
    ) -> None:
        self.scout, self.builder, self.qa, self.reviewer = scout, builder, qa, reviewer
        self.max_rounds = max_rounds

    def run(self, repo: Repo, task: Task) -> Outcome:
        report = self.scout.investigate(repo, task)
        log = [f"scout: files={list(report.relevant_files)} callers={list(report.callers)}"]
        feedback: tuple[str, ...] = ()
        for round_no in range(1, self.max_rounds + 1):
            change = self.builder.implement(repo, task, report, feedback)
            qa = self.qa.verify(repo, change, task)
            review = self.reviewer.review(change, report)  # always runs, even when QA failed
            log.append(
                f"round {round_no}: qa={'pass' if qa.passed else 'FAIL'} "
                f"review={'approved' if review.approved else 'changes requested'}"
            )
            if qa.passed and review.approved:
                return Outcome("ready for human approval", round_no, change, log)
            feedback = qa.failures + review.findings
            log.extend(f"  finding: {item}" for item in feedback)
        return Outcome("stopped: out of rounds", self.max_rounds, None, log)


def main() -> None:
    task = Task(
        requirement="Orders of $100 or more get 10% off.",
        acceptance=(
            Criterion("under the threshold pays full price", [(1, 5000)], 5000),
            Criterion("exactly $100 gets 10% off", [(2, 5000)], 9000),
            Criterion("well over the threshold gets 10% off", [(3, 5000)], 13500),
        ),
    )
    print(f"human: {task.requirement} ({len(task.acceptance)} acceptance criteria)\n")
    workflow = Workflow(GrepScout(), ScriptedBuilder(), AcceptanceQA(), StaticReviewer())
    outcome = workflow.run(SHOP, task)
    print("\n".join(outcome.log))
    print(f"\n{outcome.status} after {outcome.rounds} round(s)")
    if outcome.change is not None:
        print("human: approved against the scout report, the diff, the QA result and the review.")
        merged = {**SHOP, outcome.change.path: outcome.change.new_source}
        print(f"merged {outcome.change.path}:\n")
        print(merged[outcome.change.path])


if __name__ == "__main__":
    main()
