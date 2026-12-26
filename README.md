# CRM Pipeline Proof

**Honest demo label:** The code demo is a proof-of-work demo built with fake sample data (`example.com`) and sends no real messages. Separately, a real free HubSpot CRM account was configured for practice/proof with clearly fake sample records (see "Live HubSpot free practice setup" below). It is not client work, and it contains no secrets, client data, or client results. Every draft in the code demo starts as `pending_approval` and a simulated send refuses unapproved drafts.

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

Production replacement points: real HubSpot (or another CRM) owned by the client, API/webhook sync with client-owned credentials stored in a secret manager (never in code or GitHub), consent and opt-out handling, a real email/WhatsApp sender, retries and rate limits, privacy review, and staff training.

## Live HubSpot free practice setup

On 26 December 2026, a real free HubSpot CRM account for Gentleman's Global was configured for practice and proof of work.

- Client Acquisition pipeline: New Lead, Contacted, Discovery, Proposal Sent, Negotiation, Closed Won, Closed Lost.
- Clearly fake SAMPLE clinic and hotel companies, contacts and deals were created with example.com emails.
- The sample clinic deal sits in Proposal Sent with a two-day follow-up task and a human-approval note. The sample hotel deal sits in Discovery.
- Free-plan finding: custom Workflows are locked and require Professional, so no HubSpot workflow automation was created or activated and nothing was sent.
- This is practice proof of CRM setup, pipeline design, sample record structure and follow-up discipline. It is not client work and does not claim client results.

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
python crm_pipeline.py --input sample-crm.json --today 2026-12-23 --output-dir out
python -m unittest discover -s tests -v
```

Outputs are written to `out/` as JSON/JSONL files. The committed sample input uses only fake `example.com` data, and no real messages are sent.

## Limitations

- The code demo has no HubSpot API sync and no real sending; it is a local, offline model of the pipeline logic. The live free HubSpot practice account is separate from the code demo and contains clearly fake sample records only.
- Drafts are template text, not AI-generated copy.
- No user interface; outputs are files for review.
- Sample data is illustrative, not a real pipeline.

## Related proof

- [Lead Follow-Up Proof](https://github.com/afuhofon/lead-followup-proof)
- [Clinic API Proof](https://github.com/afuhofon/clinic-api-proof)
- [Clinic n8n Proof](https://github.com/afuhofon/clinic-n8n-proof)
- [Guarded Agent Proof](https://github.com/afuhofon/guarded-agent-proof)
- [Clinic MCP Proof](https://github.com/afuhofon/clinic-mcp-proof)
- [Data Extraction Proof](https://github.com/afuhofon/data-extraction-proof)
