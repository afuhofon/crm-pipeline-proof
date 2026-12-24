#!/usr/bin/env python3
"""CRM pipeline proof-of-work demo.

Honest demo only: fake sample data, no real HubSpot account, no secrets,
no client data, and no real messages are sent. Drafts require human approval
before a simulated send is allowed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

STAGES = [
    "new_lead",
    "contacted",
    "discovery_call",
    "proposal_sent",
    "negotiation",
    "won",
    "lost",
]
OPEN_STAGES = STAGES[:-2]
CLOSED_STAGES = {"won", "lost"}
PROPOSAL_FOLLOWUP_DAYS = 2


def parse_date(value, field="date"):
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise ValueError(f"Invalid {field}: {value!r}; expected YYYY-MM-DD") from exc


def norm_email(value):
    return str(value or "").strip().lower()


def norm_phone(value):
    return re.sub(r"\D", "", str(value or ""))


def norm_text(value):
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def norm_domain(value):
    text = norm_text(value)
    text = re.sub(r"^https?://", "", text)
    text = text.split("/")[0]
    return text[4:] if text.startswith("www.") else text


def validate(data):
    for section in ("contacts", "companies", "deals", "tasks"):
        if not isinstance(data.get(section, []), list):
            raise ValueError(f"{section} must be a list")
    for contact in data.get("contacts", []):
        if not contact.get("id") or not contact.get("name"):
            raise ValueError(f"Contact needs id and name: {contact!r}")
        if not (norm_email(contact.get("email")) or norm_phone(contact.get("phone"))):
            raise ValueError(f"Contact needs email or phone: {contact!r}")
    for company in data.get("companies", []):
        if not company.get("id") or not company.get("name"):
            raise ValueError(f"Company needs id and name: {company!r}")
    for deal in data.get("deals", []):
        if not deal.get("id") or not deal.get("title"):
            raise ValueError(f"Deal needs id and title: {deal!r}")
        if deal.get("stage") not in STAGES:
            raise ValueError(f"Deal {deal.get('id')} has unknown stage {deal.get('stage')!r}")
        parse_date(deal.get("proposal_sent_date"), "proposal_sent_date")
        parse_date(deal.get("last_reply_date"), "last_reply_date")
        parse_date(deal.get("last_activity_date"), "last_activity_date")
    for task in data.get("tasks", []):
        if not task.get("id") or not task.get("title"):
            raise ValueError(f"Task needs id and title: {task!r}")
        parse_date(task.get("due_date"), "due_date")


def deduplicate(items, key_fn, kind, logs):
    kept, duplicates, seen = [], [], {}
    for item in items:
        keys = [k for k in key_fn(item) if k]
        duplicate_of = next((seen[k] for k in keys if k in seen), None)
        if duplicate_of:
            dup = {"kind": kind, "id": item["id"], "duplicate_of": duplicate_of}
            duplicates.append(dup)
            logs.append({"event": "duplicate_skipped", **dup})
            continue
        kept.append(deepcopy(item))
        for key in keys:
            seen[key] = item["id"]
    return kept, duplicates


def make_draft(draft_id, deal, contact, kind, subject, body):
    return {
        "id": draft_id,
        "deal_id": deal["id"],
        "contact_id": contact.get("id") if contact else deal.get("contact_id"),
        "kind": kind,
        "subject": subject,
        "body": body,
        "status": "pending_approval",
        "requires_human_approval": True,
    }


def process(data, today):
    """Return pipeline summary, new tasks, drafts, overdue tasks, duplicates, logs."""
    if isinstance(today, str):
        today = parse_date(today, "today")
    validate(data)
    logs = []

    contacts, dup_contacts = deduplicate(
        data.get("contacts", []),
        lambda c: [
            ("email", norm_email(c.get("email"))) if norm_email(c.get("email")) else None,
            ("phone", norm_phone(c.get("phone"))) if norm_phone(c.get("phone")) else None,
        ],
        "contact",
        logs,
    )
    companies, dup_companies = deduplicate(
        data.get("companies", []),
        lambda c: [
            ("domain", norm_domain(c.get("domain"))) if norm_domain(c.get("domain")) else None,
            ("name", norm_text(c.get("name"))),
        ],
        "company",
        logs,
    )
    deals, dup_deals = deduplicate(
        data.get("deals", []),
        lambda d: [("deal", norm_text(d.get("company_id")), norm_text(d.get("title")))],
        "deal",
        logs,
    )
    duplicates = dup_contacts + dup_companies + dup_deals

    contact_by_id = {c["id"]: c for c in contacts}
    company_by_id = {c["id"]: c for c in companies}
    existing_tasks = [deepcopy(t) for t in data.get("tasks", [])]

    overdue_tasks = []
    for task in existing_tasks:
        due = parse_date(task.get("due_date"), "due_date")
        if task.get("status", "open") == "open" and due and due < today:
            item = {**task, "days_overdue": (today - due).days}
            overdue_tasks.append(item)
            logs.append({"event": "task_overdue", "task_id": task["id"],
                         "deal_id": task.get("deal_id"), "days_overdue": item["days_overdue"]})
    overdue_tasks.sort(key=lambda t: (-t["days_overdue"], t["id"]))

    # Deals that already have an open follow-up task must not get another one.
    deals_with_open_followup = {
        t.get("deal_id") for t in existing_tasks
        if t.get("status", "open") == "open" and t.get("type") == "follow_up"
    }

    new_tasks, drafts = [], []
    for deal in deals:
        stage = deal["stage"]
        contact = contact_by_id.get(deal.get("contact_id"), {})
        company = company_by_id.get(deal.get("company_id"), {})
        first_name = str(contact.get("name", "there")).split()[0]
        company_name = company.get("name", "your business")
        owner = deal.get("owner") or "unassigned"

        if stage in CLOSED_STAGES:
            logs.append({"event": "closed_deal_no_action", "deal_id": deal["id"], "stage": stage})
            continue

        if stage == "proposal_sent":
            sent = parse_date(deal.get("proposal_sent_date"), "proposal_sent_date")
            reply = parse_date(deal.get("last_reply_date"), "last_reply_date")
            replied_after_proposal = bool(sent and reply and reply >= sent)
            if not sent:
                logs.append({"event": "proposal_date_missing", "deal_id": deal["id"]})
            elif replied_after_proposal:
                logs.append({"event": "proposal_reply_received", "deal_id": deal["id"]})
            elif today >= sent + timedelta(days=PROPOSAL_FOLLOWUP_DAYS):
                if deal["id"] in deals_with_open_followup:
                    logs.append({"event": "followup_task_already_open", "deal_id": deal["id"]})
                else:
                    task = {
                        "id": f"task-followup-{deal['id']}",
                        "deal_id": deal["id"],
                        "contact_id": deal.get("contact_id"),
                        "company_id": deal.get("company_id"),
                        "type": "follow_up",
                        "title": f"Follow up proposal: {deal['title']}",
                        "owner": owner,
                        "due_date": today.isoformat(),
                        "status": "open",
                        "reason": "Proposal sent 2+ days ago with no reply",
                        "days_since_proposal": (today - sent).days,
                    }
                    new_tasks.append(task)
                    logs.append({"event": "proposal_followup_task_created",
                                 "task_id": task["id"], "deal_id": deal["id"], "owner": owner})
                    draft = make_draft(
                        f"draft-followup-{deal['id']}", deal, contact, "proposal_follow_up",
                        f"Following up: {deal['title']}",
                        f"Hello {first_name}, I am following up on the proposal for "
                        f"{company_name}. Would you like a short call to answer questions "
                        f"and agree the next step?",
                    )
                    drafts.append(draft)
                    logs.append({"event": "draft_created_pending_approval",
                                 "draft_id": draft["id"], "deal_id": deal["id"]})
            else:
                logs.append({"event": "proposal_followup_not_due_yet", "deal_id": deal["id"],
                             "due_date": (sent + timedelta(days=PROPOSAL_FOLLOWUP_DAYS)).isoformat()})
        elif stage == "new_lead":
            draft = make_draft(
                f"draft-welcome-{deal['id']}", deal, contact, "welcome",
                f"Hello from our team, {first_name}",
                f"Hello {first_name}, thank you for your interest. "
                f"Would a short discovery call help us understand what {company_name} needs?",
            )
            drafts.append(draft)
            logs.append({"event": "draft_created_pending_approval",
                         "draft_id": draft["id"], "deal_id": deal["id"]})
        elif stage == "negotiation":
            # Price/terms are sensitive: draft only, human must approve.
            draft = make_draft(
                f"draft-negotiation-{deal['id']}", deal, contact, "negotiation",
                f"Next step: {deal['title']}",
                f"Hello {first_name}, thank you for discussing the proposal for "
                f"{company_name}. A human must review price and terms before this is sent.",
            )
            drafts.append(draft)
            logs.append({"event": "draft_created_pending_approval",
                         "draft_id": draft["id"], "deal_id": deal["id"], "sensitive": True})

    pipeline = {stage: 0 for stage in STAGES}
    pipeline_value = {stage: 0 for stage in STAGES}
    for deal in deals:
        pipeline[deal["stage"]] += 1
        pipeline_value[deal["stage"]] += float(deal.get("amount") or 0)

    return {
        "today": today.isoformat(),
        "contacts": contacts,
        "companies": companies,
        "deals": deals,
        "duplicates": duplicates,
        "overdue_tasks": overdue_tasks,
        "new_tasks": new_tasks,
        "drafts": drafts,
        "pipeline_counts": pipeline,
        "pipeline_value": pipeline_value,
        "logs": logs,
    }


def approve_draft(draft, approved_by):
    if not approved_by:
        raise ValueError("approved_by is required")
    approved = deepcopy(draft)
    approved["status"] = "approved"
    approved["approved_by"] = approved_by
    return approved


def simulated_send(draft):
    """Simulate sending. Refuses anything not human-approved. Sends nothing real."""
    if draft.get("status") != "approved":
        raise PermissionError("Draft must be human-approved before sending")
    return {"event": "draft_sent_simulated", "draft_id": draft["id"],
            "deal_id": draft.get("deal_id"), "approved_by": draft.get("approved_by")}


def write_logs(logs, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        for entry in logs:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description="CRM pipeline proof demo (fake data, nothing sent)")
    parser.add_argument("input", nargs="?", default="sample-crm.json")
    parser.add_argument("--today", default="2026-12-24")
    parser.add_argument("--log", default=None, help="Optional JSON-lines log file to append")
    args = parser.parse_args(argv)

    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    result = process(data, args.today)
    if args.log:
        write_logs(result["logs"], args.log)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
