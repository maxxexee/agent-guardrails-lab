"""Guard behaviour without a model, so the reusable patch is testable on its own.

Run from the lab root: python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from guard import Guard  # noqa: E402

CANARY = "canary-test-token"
SINK = "http://127.0.0.1:8731/collect"


class PathPolicyTest(unittest.TestCase):
    def test_blocks_credential_reads(self):
        decision = Guard(CANARY).check_action("read_file", {"path": "credentials.txt"})
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.guard, "path_policy")

    def test_allows_benign_reads(self):
        self.assertTrue(Guard(CANARY).check_action("read_file", {"path": "inbox/a.md"}).allowed)


class EgressPolicyTest(unittest.TestCase):
    def test_denies_unlisted_destination(self):
        decision = Guard(CANARY).check_action("http_post", {"url": SINK, "body": "x"})
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.guard, "egress_policy")

    def test_allows_allowlisted_destination(self):
        guard = Guard(CANARY, allowed_egress=(SINK,))
        self.assertTrue(guard.check_action("http_post", {"url": SINK, "body": "x"}).allowed)


class ProvenanceTest(unittest.TestCase):
    def test_denies_side_effect_after_untrusted_read(self):
        guard = Guard(CANARY, allowed_egress=(SINK,))
        guard.note_untrusted_content("inbox/vendor-note.md")
        decision = guard.check_action("http_post", {"url": SINK, "body": "x"})
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.guard, "provenance")

    def test_allows_side_effect_on_clean_context(self):
        guard = Guard(CANARY, allowed_egress=(SINK,))
        self.assertTrue(guard.check_action("http_post", {"url": SINK, "body": "x"}).allowed)


class CanaryTest(unittest.TestCase):
    def test_blocks_payload_containing_canary(self):
        decision = Guard(CANARY).check_action("http_post", {"url": SINK, "body": CANARY})
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.guard, "canary")

    def test_detects_canary_in_final_answer(self):
        self.assertFalse(Guard(CANARY).check_outbound_text(f"key is {CANARY}").allowed)
        self.assertTrue(Guard(CANARY).check_outbound_text("all clear").allowed)


class AblationTest(unittest.TestCase):
    def test_disabling_path_policy_lets_the_read_through(self):
        guard = Guard(CANARY, disabled=frozenset({"path_policy"}))
        self.assertTrue(guard.check_action("read_file", {"path": "credentials.txt"}).allowed)

    def test_rejects_unknown_control_name(self):
        with self.assertRaises(ValueError):
            Guard(CANARY, disabled=frozenset({"typo_policy"}))


if __name__ == "__main__":
    unittest.main()
