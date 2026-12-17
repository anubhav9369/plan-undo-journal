import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from plan_undo_journal import audit, load_journal, load_plan, main

PLAN = {
    "plan_id": "p1",
    "steps": [
        {"id": "s1", "title": "snapshot", "irreversible": False},
        {"id": "s2", "title": "send email", "irreversible": True},
        {"id": "s3", "title": "archive", "irreversible": False},
    ],
}


def entry(sid, kind="auto", verified=True, **undo_extra):
    undo = {"kind": kind}
    if kind == "auto":
        undo.setdefault("command", f"undo {sid}")
    if kind == "manual":
        undo.setdefault("note", f"manually undo {sid}")
    undo.update(undo_extra)
    return {"step_id": sid, "undo": undo, "verified": verified}


class AuditTests(unittest.TestCase):
    def test_all_verified_undo_is_recoverable(self):
        verdict, findings, seq, _ = audit(PLAN, [entry("s1"), entry("s2", "manual")])
        self.assertEqual(verdict, "RECOVERABLE")
        self.assertEqual(findings, [])

    def test_irreversible_with_no_undo_is_stuck(self):
        verdict, findings, _, _ = audit(PLAN, [entry("s2", "none")])
        self.assertEqual(verdict, "STUCK")
        self.assertEqual(findings[0]["level"], "blocker")

    def test_irreversible_missing_undo_record_is_stuck(self):
        verdict, _, _, _ = audit(PLAN, [{"step_id": "s2", "verified": False}])
        self.assertEqual(verdict, "STUCK")

    def test_reversible_no_undo_is_partial(self):
        verdict, findings, _, _ = audit(PLAN, [entry("s1", "none")])
        self.assertEqual(verdict, "PARTIAL")
        self.assertEqual(findings[0]["level"], "warning")

    def test_unverified_undo_warns(self):
        verdict, findings, _, _ = audit(PLAN, [entry("s1", verified=False)])
        self.assertEqual(verdict, "PARTIAL")
        self.assertIn("never verified", findings[0]["message"])

    def test_auto_without_command_warns(self):
        e = {"step_id": "s1", "undo": {"kind": "auto"}, "verified": True}
        _, findings, _, _ = audit(PLAN, [e])
        self.assertIn("no command", findings[0]["message"])

    def test_manual_without_note_warns(self):
        e = {"step_id": "s2", "undo": {"kind": "manual"}, "verified": True}
        _, findings, _, _ = audit(PLAN, [e])
        self.assertIn("no note", findings[0]["message"])

    def test_undo_sequence_is_reverse_execution_order(self):
        _, _, seq, _ = audit(PLAN, [entry("s1"), entry("s2", "manual"), entry("s3")])
        self.assertEqual(seq, ["s3", "s2", "s1"])

    def test_not_executed_steps_listed(self):
        _, _, _, not_executed = audit(PLAN, [entry("s1")])
        self.assertEqual(not_executed, ["s2", "s3"])

    def test_duplicate_entries_latest_wins_and_warns(self):
        verdict, findings, _, _ = audit(PLAN, [entry("s2", "none"), entry("s2", "manual")])
        self.assertEqual(verdict, "PARTIAL")  # duplicate warning only
        self.assertIn("duplicate", findings[0]["message"])

    def test_unknown_step_warns(self):
        _, findings, _, _ = audit(PLAN, [entry("nope")])
        self.assertIn("not in the plan", findings[0]["message"])

    def test_main_exit_codes_and_json(self):
        with tempfile.TemporaryDirectory() as d:
            plan_path = os.path.join(d, "plan.json")
            journal_path = os.path.join(d, "journal.jsonl")
            with open(plan_path, "w") as f:
                json.dump(PLAN, f)
            with open(journal_path, "w") as f:
                f.write(json.dumps(entry("s1")) + "\n")
                f.write(json.dumps(entry("s2", "manual")) + "\n")
            self.assertEqual(main([plan_path, journal_path]), 0)
            with open(journal_path, "a") as f:
                f.write(json.dumps(entry("s2", "none")) + "\n")
            self.assertEqual(main([plan_path, journal_path, "--json"]), 2)
            self.assertEqual(main([plan_path, os.path.join(d, "missing.jsonl")]), 3)


if __name__ == "__main__":
    unittest.main()
