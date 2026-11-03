"""Tests for both versions. The "before" tests should make the pain visible."""

import contextlib
import io
import unittest

from . import after, before


class BeforeTests(unittest.TestCase):
    def test_shows_where_it_hurts(self) -> None:
        self.skipTest("TODO: test before.py; if the setup is painful, that is the point")


class AfterTests(unittest.TestCase):
    def test_shows_the_payoff(self) -> None:
        self.skipTest("TODO: test after.py")


class SmokeTests(unittest.TestCase):
    """Both demos run end to end. Keep these."""

    def test_before_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            before.main()

    def test_after_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            after.main()
