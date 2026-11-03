"""Tests for both versions.

The solo agent's tests have to redo the verification it claimed to have done. The
workflow's tests can check each role on its own, because each role has a contract.
"""

import contextlib
import io
import unittest
from types import ModuleType

from . import after, before


def task_for(mod: ModuleType) -> object:
    return mod.Task(
        requirement="Orders of $100 or more get 10% off.",
        acceptance=(
            mod.Criterion("under the threshold pays full price", [(1, 5000)], 5000),
            mod.Criterion("exactly $100 gets 10% off", [(2, 5000)], 9000),
            mod.Criterion("well over the threshold gets 10% off", [(3, 5000)], 13500),
        ),
    )


TASK = task_for(after)
SCOUT_REPORT = after.GrepScout().investigate(after.SHOP, TASK)


class SoloAgentTests(unittest.TestCase):
    """Nothing in the agent's output tells you whether to trust it. You have to redo its work."""

    def test_it_reports_success(self) -> None:
        _, report = before.SoloAgent().do(before.SHOP, task_for(before))
        self.assertIn("Ready to merge", report)

    def test_but_the_boundary_case_is_wrong_and_only_a_rerun_shows_it(self) -> None:
        merged, _ = before.SoloAgent().do(before.SHOP, task_for(before))
        total = before.load_total_cents(merged["pricing.py"])
        self.assertEqual(total([(2, 5000)]), 10000, "exactly $100 paid full price")


class RoleTests(unittest.TestCase):
    """Each role can be checked alone. That is what the contracts buy you."""

    def test_scout_finds_the_callers_and_changes_nothing(self) -> None:
        repo = dict(after.SHOP)
        report = after.GrepScout().investigate(repo, TASK)
        self.assertEqual(report.relevant_files, ("pricing.py",))
        self.assertEqual(report.callers, ("checkout.py",))
        self.assertEqual(repo, after.SHOP)

    def test_qa_catches_the_boundary_the_builder_tested_around(self) -> None:
        change = after.Change("pricing.py", after.ScriptedBuilder.FIRST, "first try")
        result = after.AcceptanceQA().verify(after.SHOP, change, TASK)
        self.assertFalse(result.passed)
        self.assertEqual(len(result.failures), 1)
        self.assertIn("exactly $100", result.failures[0])

    def test_qa_probes_edge_cases_the_criteria_forgot(self) -> None:
        brittle = after.ScriptedBuilder.FIXED.replace(
            "    subtotal =", "    assert lines, 'no lines'\n    subtotal ="
        )
        change = after.Change("pricing.py", brittle, "")
        result = after.AcceptanceQA().verify(after.SHOP, change, TASK)
        self.assertEqual(len(result.failures), 1)
        self.assertIn("QA probe", result.failures[0])

    def test_reviewer_flags_the_magic_number_even_when_qa_would_pass(self) -> None:
        passes_qa = after.ScriptedBuilder.FIRST.replace("> 10000", ">= 10000")
        change = after.Change("pricing.py", passes_qa, "")
        self.assertTrue(after.AcceptanceQA().verify(after.SHOP, change, TASK).passed)
        review = after.StaticReviewer().review(change, SCOUT_REPORT)
        self.assertFalse(review.approved)
        self.assertIn("magic number", review.findings[0])

    def test_reviewer_holds_the_builder_to_the_scouts_risks(self) -> None:
        renamed = after.ScriptedBuilder.FIXED.replace(
            "def total_cents(lines)", "def total_cents(lines, discount)"
        )
        change = after.Change("pricing.py", renamed, "")
        review = after.StaticReviewer().review(change, SCOUT_REPORT)
        self.assertIn("signature", review.findings[0])


class WorkflowTests(unittest.TestCase):
    def workflow(self, builder: after.Builder | None = None, max_rounds: int = 3) -> after.Workflow:
        return after.Workflow(
            after.GrepScout(),
            builder or after.ScriptedBuilder(),
            after.AcceptanceQA(),
            after.StaticReviewer(),
            max_rounds=max_rounds,
        )

    def test_findings_go_back_to_the_builder_and_round_two_passes(self) -> None:
        outcome = self.workflow().run(after.SHOP, TASK)
        self.assertEqual(outcome.status, "ready for human approval")
        self.assertEqual(outcome.rounds, 2)
        self.assertTrue(any("exactly $100" in line for line in outcome.log))
        self.assertTrue(any("magic number" in line for line in outcome.log))

    def test_it_stops_instead_of_looping_forever(self) -> None:
        class StubbornBuilder:
            def implement(
                self,
                repo: after.Repo,
                task: after.Task,
                report: after.ScoutReport,
                feedback: tuple[str, ...],
            ) -> after.Change:
                return after.Change("pricing.py", after.ScriptedBuilder.FIRST, "same again")

        outcome = self.workflow(StubbornBuilder(), max_rounds=2).run(after.SHOP, TASK)
        self.assertEqual(outcome.status, "stopped: out of rounds")
        self.assertIsNone(outcome.change)
        self.assertEqual(outcome.rounds, 2)

    def test_the_human_owns_the_merge(self) -> None:
        repo = dict(after.SHOP)
        outcome = self.workflow().run(repo, TASK)
        self.assertIsNotNone(outcome.change)
        self.assertEqual(repo, after.SHOP, "the workflow proposes; it never merges")

    def test_any_role_can_be_swapped_behind_its_contract(self) -> None:
        class OneShotBuilder:
            def implement(
                self,
                repo: after.Repo,
                task: after.Task,
                report: after.ScoutReport,
                feedback: tuple[str, ...],
            ) -> after.Change:
                return after.Change("pricing.py", after.ScriptedBuilder.FIXED, "first time")

        outcome = self.workflow(OneShotBuilder()).run(after.SHOP, TASK)
        self.assertEqual(outcome.status, "ready for human approval")
        self.assertEqual(outcome.rounds, 1)


class SmokeTests(unittest.TestCase):
    """Both demos run end to end."""

    def test_before_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            before.main()

    def test_after_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            after.main()
