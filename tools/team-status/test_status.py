"""Unit tests for the pure parts of status.py."""

# pylint: disable=missing-function-docstring

import unittest
from datetime import datetime, timezone

import status


def pr(**kw):
    """A pull request dict with sensible defaults."""
    base = {
        "number": 1,
        "title": "t",
        "state": "OPEN",
        "draft": False,
        "branch": "b",
        "author": "me",
        "updated": "2026-12-10T00:00:00Z",
        "url": "u",
        "merged_at": None,
        "decision": "",
        "requested": [],
        "reviewers": [],
        "ci": "none",
        "missing": [],
    }
    base.update(kw)
    return base


def tree(**kw):
    """A worktree dict with sensible defaults."""
    base = {
        "name": "w",
        "path": "/w",
        "branch": "claude/w",
        "is_main": False,
        "subject": "s",
        "dirty": 0,
        "unpushed": 0,
        "has_upstream": True,
        "minutes_ago": None,
        "user_name": "me",
        "hooks_path": ".githooks",
    }
    base.update(kw)
    return base


ME = {"git_name": "me", "login": "me", "gh_ok": True}


class HelperTests(unittest.TestCase):
    """Small helpers."""

    def test_sections_missing(self):
        body = "## Goal\nx\n## Agents used\n## Transcripts\n"
        self.assertEqual(
            status.pr_sections_missing(body),
            ["Supervision", "Human verification", "Problems found"],
        )

    def test_ci_state(self):
        self.assertEqual(status.ci_state([]), "none")
        self.assertEqual(status.ci_state([{"conclusion": "SUCCESS"}]), "passing")
        self.assertEqual(
            status.ci_state([{"conclusion": "SUCCESS"}, {"conclusion": "FAILURE"}]),
            "failing",
        )
        self.assertEqual(status.ci_state([{"state": "PENDING"}]), "running")

    def test_minutes_since(self):
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(status.minutes_since("2026-12-10T11:30:00Z", now), 30.0)
        self.assertIsNone(status.minutes_since(None, now))
        self.assertIsNone(status.minutes_since("nonsense", now))


class TabTests(unittest.TestCase):
    """Sorting data into tabs."""

    def tabs(self, trees=(), transcripts=(), prs=(), checks=()):
        """Build tabs from the given lists."""
        return status.build_tabs(
            ME, list(trees), list(transcripts), list(prs), list(checks)
        )

    def test_live_worktree_is_working(self):
        tabs = self.tabs(trees=[tree(minutes_ago=3), tree(name="old", minutes_ago=90)])
        self.assertEqual([r["title"] for r in tabs["working"]["active"]], ["w"])
        self.assertEqual([r["title"] for r in tabs["working"]["finished"]], ["old"])

    def test_teammate_pr_needs_review(self):
        tabs = self.tabs(prs=[pr(author="leo", number=4)])
        self.assertTrue(tabs["waiting"]["active"][0]["title"].startswith("Review #4"))

    def test_already_reviewed_or_draft_pr_not_waiting(self):
        tabs = self.tabs(
            prs=[pr(author="leo", reviewers=["me"]), pr(author="leo", draft=True)]
        )
        self.assertEqual(tabs["waiting"]["active"], [])

    def test_my_pr_missing_human_sections(self):
        tabs = self.tabs(prs=[pr(missing=["Supervision", "Problems found"])])
        self.assertIn(
            "Supervision, Problems found", tabs["waiting"]["active"][0]["title"]
        )

    def test_idle_leftover_work_waits(self):
        tabs = self.tabs(
            trees=[
                tree(dirty=2, minutes_ago=200),
                tree(name="busy", dirty=2, minutes_ago=1),
            ]
        )
        titles = [r["title"] for r in tabs["waiting"]["active"]]
        self.assertEqual(titles, ["Left-over work in w"])

    def test_checks_split_by_colour(self):
        checks = [{"status": "red"}, {"status": "amber"}, {"status": "ok"}]
        tabs = self.tabs(checks=checks)
        self.assertEqual(len(tabs["red"]["active"]), 1)
        self.assertEqual(len(tabs["amber"]["active"]), 1)
        self.assertEqual(len(tabs["red"]["finished"]), 1)

    def test_transcripts_split_by_github(self):
        tabs = self.tabs(transcripts=[{"on_github": True}, {"on_github": False}])
        self.assertEqual(len(tabs["transcripts"]["active"]), 1)
        self.assertEqual(len(tabs["transcripts"]["finished"]), 1)

    def test_open_prs_mine_first(self):
        tabs = self.tabs(
            prs=[pr(author="leo", number=2), pr(number=3), pr(number=5, state="MERGED")]
        )
        self.assertEqual([p["number"] for p in tabs["prs"]["active"]], [3, 2])
        self.assertEqual([p["number"] for p in tabs["prs"]["finished"]], [5])


class CheckTests(unittest.TestCase):
    """The check() helper."""

    def test_ok_hides_items(self):
        self.assertEqual(status.check("x", True, "red", "", "", ["a"])["items"], [])
        failed = status.check("x", False, "amber", "", "", ["a"])
        self.assertEqual((failed["status"], failed["items"]), ("amber", ["a"]))


if __name__ == "__main__":
    unittest.main()
