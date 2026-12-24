import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crm_pipeline import approve_draft, process, simulated_send

SAMPLE = json.loads((Path(__file__).resolve().parents[1] / "sample-crm.json").read_text())
TODAY = "2026-12-24"


class CrmPipelineTests(unittest.TestCase):
    def setUp(self):
        self.result = process(json.loads(json.dumps(SAMPLE)), TODAY)

    def test_proposal_two_day_rule_creates_task_and_draft(self):
        tasks = [t for t in self.result["new_tasks"] if t["deal_id"] == "deal-001"]
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0]["owner"], "Afuh")
        self.assertEqual(tasks[0]["due_date"], TODAY)
        self.assertEqual(tasks[0]["days_since_proposal"], 2)
        drafts = [d for d in self.result["drafts"] if d["deal_id"] == "deal-001"]
        self.assertEqual(len(drafts), 1)
        self.assertEqual(drafts[0]["status"], "pending_approval")

    def test_proposal_not_due_yet_creates_nothing(self):
        self.assertFalse([t for t in self.result["new_tasks"] if t["deal_id"] == "deal-002"])
        self.assertFalse([d for d in self.result["drafts"] if d["deal_id"] == "deal-002"])

    def test_reply_after_proposal_blocks_followup(self):
        data = json.loads(json.dumps(SAMPLE))
        data["deals"][0]["last_reply_date"] = "2026-12-23"
        result = process(data, TODAY)
        self.assertFalse([t for t in result["new_tasks"] if t["deal_id"] == "deal-001"])

    def test_existing_open_followup_prevents_duplicate_task(self):
        data = json.loads(json.dumps(SAMPLE))
        data["tasks"].append({"id": "task-x", "deal_id": "deal-001", "type": "follow_up",
                              "title": "Already following up", "owner": "Afuh",
                              "due_date": "2026-12-24", "status": "open"})
        result = process(data, TODAY)
        self.assertFalse([t for t in result["new_tasks"] if t["deal_id"] == "deal-001"])

    def test_overdue_tasks_only_open_and_past_due(self):
        overdue = self.result["overdue_tasks"]
        self.assertEqual([t["id"] for t in overdue], ["task-001"])
        self.assertEqual(overdue[0]["days_overdue"], 3)

    def test_duplicates_skipped(self):
        kinds = {(d["kind"], d["id"]) for d in self.result["duplicates"]}
        self.assertIn(("contact", "contact-004"), kinds)
        self.assertIn(("company", "company-005"), kinds)
        self.assertIn(("deal", "deal-005"), kinds)
        self.assertEqual(len(self.result["contacts"]), 4)
        self.assertEqual(len(self.result["companies"]), 4)
        self.assertEqual(len(self.result["deals"]), 5)

    def test_closed_deal_no_action_and_pipeline_counts(self):
        self.assertFalse([d for d in self.result["drafts"] if d["deal_id"] == "deal-006"])
        self.assertEqual(self.result["pipeline_counts"]["proposal_sent"], 2)
        self.assertEqual(self.result["pipeline_counts"]["won"], 1)
        self.assertEqual(self.result["pipeline_value"]["proposal_sent"], 1300)

    def test_human_approval_required_before_send(self):
        draft = self.result["drafts"][0]
        with self.assertRaises(PermissionError):
            simulated_send(draft)
        approved = approve_draft(draft, "Afuh")
        sent = simulated_send(approved)
        self.assertEqual(sent["event"], "draft_sent_simulated")
        self.assertEqual(sent["approved_by"], "Afuh")

    def test_validation_rejects_unknown_stage(self):
        data = json.loads(json.dumps(SAMPLE))
        data["deals"][0]["stage"] = "mystery"
        with self.assertRaises(ValueError):
            process(data, TODAY)

    def test_logs_record_key_events(self):
        events = {entry["event"] for entry in self.result["logs"]}
        self.assertIn("proposal_followup_task_created", events)
        self.assertIn("task_overdue", events)
        self.assertIn("duplicate_skipped", events)
        self.assertIn("draft_created_pending_approval", events)


if __name__ == "__main__":
    unittest.main()
