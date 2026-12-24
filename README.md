# CRM Pipeline Proof

**Honest demo label:** This is a proof-of-work demo built with fake sample data (`example.com`).
It is not client work, it does not use a real HubSpot account, and it contains no secrets or client data.
No real messages are sent. Every draft starts as `pending_approval` and a simulated send refuses unapproved drafts.

## What it proves

- Contacts, companies, deals, pipeline stages, and tasks in one clear model.
- Pipeline stages: `new_lead → contacted → discovery_call → proposal_sent → negotiation → won / lost`.
- Proposal rule: if a proposal was sent **2 or more days ago** and there is no reply, create a follow-up task for the deal owner, due today, plus a human-approval draft.
- No duplicate follow-up task when an open follow-up task already exists for the deal.
- Overdue task detection: open tasks past their due date, with days overdue.
- Duplicate checks: contacts by email/phone, companies by domain/name, deals by company + title.
- Closed deals (`won` / `lost`) create no tasks or drafts.
- Pipeline counts and value by stage.
- JSON-lines event logs for decisions, duplicates, overdue tasks, and drafts.
- Human approval: price and terms in negotiation drafts must be reviewed by a person.

## HubSpot mapping

| This demo | HubSpot equivalent | Notes |
|---|---|---|
| `contacts` | Contacts | People, matched by email/phone |
| `companies` | Companies | Businesses, matched by domain |
| `deals` + `stage` | Deals + deal pipeline stages | Amount, owner, close stage |
| `tasks` | Tasks / engagements | Owner, due date, status, associated deal |
| Proposal 2-day rule | Workflow: delay 2 days after proposal, check reply, create task | In HubSpot this is a deal workflow with a task action |
| `drafts` pending approval | Email templates / sequences with manual review | Human approves sensitive messages, prices, final decisions |
| `overdue_tasks` | Task queue / views filtered by due date | Daily owner review |
| `logs` | Activity timeline / workflow history | Audit trail of what automation did and why |
| Duplicate check | Duplicate management / dedupe by email and domain | First record kept, later duplicates flagged |

Production replacement points: real HubSpot (or another CRM) owned by the client, API/webhook sync with
client-owned credentials stored in a secret manager (never in code or GitHub), consent and opt-out handling,
real email/WhatsApp sender, retries and rate limits, privacy review, and staff training.

## Architecture

```text
sample-crm.json (fake contacts / companies / deals / tasks)
        |
        v
validate -> deduplicate -> overdue task scan
        |
        v
stage rules (proposal 2-day follow-up, welcome, negotiation draft)
        |
        +--> new tasks (owner + due date)
        +--> drafts (pending human approval)
        +--> pipeline counts / value by stage
        +--> JSON-lines event logs
```

## Run it

```bash
cd ~/workspace/crm-pipeline-proof
python3 crm_pipeline.py sample-crm.json --today 2026-12-24 --log logs/events.log
```

Expected with the sample data on 2026-12-24:

- `deal-001` proposal sent 2026-12-22, no reply: follow-up task + draft created.
- `deal-002` proposal sent 2026-12-23: not due yet, nothing created.
- `task-001` due 2026-12-21: overdue by 3 days.
- Duplicate contact, company, and deal are skipped and logged.

## Test it

```bash
python3 -m unittest discover -s tests -v
```

## Limitations

Demo only: no persistence/database, no authentication, no real HubSpot sync, no real sending,
no payment processing. Amounts are sample numbers, not prices or results.
Production needs client-owned accounts, consent, privacy review, and human approval kept
for sensitive messages.

## Related proof

- Clinic API proof: https://github.com/afuhofon/clinic-api-proof
- n8n clinic proof: https://github.com/afuhofon/clinic-n8n-proof
- Lead follow-up proof: https://github.com/afuhofon/lead-followup-proof
- Live business demo: https://gentlemans-global.pages.dev/demo
