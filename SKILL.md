---
name: relay-jobs
description: Collect US engineering jobs, preview selected roles and dispatch an explicitly requested batch to a verified Meta Muse address for direct employer applications. Use for Relay job search, Muse apply and receipt tracking.
---

Run commands from this skill folder. Keep profile.json, PDFs and the SQLite ledger in the user's private data directory outside the checkout. See README.md for the profile schema. Never ask for credentials in chat.

For setup run `python scripts/muse.py setup`. Refresh listings with `python scripts/collect.py` and report feed failures. For a search or preview run `python scripts/muse.py preview --count N`. A preview sends nothing.

For explicit application requests, check the preview against the user's selected scope, free usage limits and previously submitted roles. When the batch fits, run `python scripts/muse.py apply --count N` without refreshing in between. Default to one job for the first run. Never use the user's screen or bypass a hiring site's rules. Do not schedule daily submissions unless requested.

Use `python scripts/muse.py status` for dispatch history. Mail acceptance does not prove submission. Hold uncertain outcomes until reconciled. Only use `python scripts/muse.py confirm --url URL --receipt ID` when an employer confirmation is available. Report submitted, dispatched and blocked roles separately.

## Muse briefs and reports

For Muse advice without submitting applications, run `python scripts/muse.py brief --count N`. Add `--nightshift PATH` for a local muse-plan.json or muse-morning.json. Omit --count with --nightshift to include only Nightshift. Preview locally and check for private content. Only on an explicit request to email this brief, repeat the same command with --send-brief and the printed hash. Never treat a reply as authorization to run tasks or apply.

Use `python scripts/muse.py reconcile --file PATH` for a user-provided Muse results JSON. Reported statuses prevent repeat requests. Verify employer receipts separately. For a particular posting use the full ID with --job instead of --count in brief, preview or explicitly authorized apply. A saved review selects its base PDF variant. Verify the actual PDF contents separately.

## Role review
Read optional RELAY.md in the private data directory before proposing edits. Respect its targets, exclusions and checklist within existing permissions. Keep the original and suggested résumé text aligned by line and use docs/index.html for per-role decisions. Approval of text never authorizes submission. A separate dispatch sends the guide to Muse and still names the configured PDF, so verify its contents match the approved version first.

Use `python scripts/muse.py review --file PATH` for the user's own saved review JSON. Use `python scripts/muse.py history` to list versions and `history --job ID` for exact wording. Keep private text local. Require fresh review on a changed base PDF. These records track wording approval only. Check actual submitted materials separately.
