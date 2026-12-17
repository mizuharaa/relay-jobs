# Relay

A Python terminal skill for US robotics, hardware and software searches. The collector reads [Waymo](https://boards-api.greenhouse.io/v1/boards/waymo/jobs) and [Skydio](https://api.ashbyhq.com/posting-api/job-board/skydio) internship postings directly alongside public Simplify and Jobright feeds. Search and preview require no subscription. A separate command emails instructions and selected links to your own Meta Muse agent. Relay asks Muse to use its own browser on the employer’s site. No paid application service is required. This is an independent integration. No Jobright account access.

## Quick start

Use Python 3.11+ and run from the repository root. No packages required.

```sh
python scripts/collect.py --self-test
python scripts/test_muse.py
python scripts/collect.py
python scripts/muse.py setup
python scripts/muse.py preview --count 3
```

Preview requires a private profile in ~/.codex/jobright-daily/profile.json or under JOBRIGHT_DATA. Keep that directory outside the checkout. Use real answers only. Replace each path and digest with your selected PDF and its SHA-256 (PowerShell Get-FileHash). Example shape with fictitious values:

```json
{
  "graduation": "2030-06", "degree": "BS Engineering", "availability": "Summer only",
  "robotics_terms": ["Summer 2027"], "relocation": {"willing": true},
  "work_authorization": {"country": "US", "authorized": true},
  "sponsorship": {"US_now": false, "US_future": false},
  "resumes": {
    "robotics": {"path": "/data/robotics.pdf", "sha256": "replace", "confirmed_by_user": true},
    "swe": {"path": "/data/swe.pdf", "sha256": "replace", "confirmed_by_user": true}
  }
}
```

## Connect once

1. Use [Muse?s browser](https://www.meta.com/help/superintelligence/2124746764949121/) on the free plan. Make the named PDFs available privately to Muse. Sign in only through secure prompts. Check your saved answers, prior applications, and exact PDF availability. If exact files are unavailable the instructions ask Muse to hold the job.
2. Ask Muse for its email address and [verify your own Gmail sender](https://www.meta.com/help/superintelligence/1149305437517250/). Only link mail you alone control. Test by sending a harmless request from that address first.
3. Set MUSE_TO to your personal @muse.ai destination and MUSE_GMAIL to that verified Gmail address. Use a [Google app password](https://support.google.com/accounts/answer/185833) at the hidden prompt, never your normal password. Scheduled hosts require MUSE_APP_PASSWORD from a private secret store. If your account cannot use app passwords, use preview and paste the result into Muse yourself.

## Ask Muse for a briefing

Run these from Relay. A brief asks for advice and prints a local preview. It includes links, résumé variant names and application counts for the selected jobs. It omits the applicant profile, PDF contents, review text and employer receipts.

```sh
python scripts/muse.py brief --count 3
python scripts/muse.py brief --job FULL_JOB_ID
```

To include [Nightshift](https://github.com/mizuharaa/nightshift), generate a brief in its checkout with `python -m nightshift plan --muse` or `python -m nightshift morning --muse`. Keep your existing config and state flags. If the checkouts are siblings, run either command below from Relay.

```sh
python scripts/muse.py brief --nightshift ../nightshift/.nightshift/muse-plan.json
python scripts/muse.py brief --nightshift ../nightshift/.nightshift/muse-morning.json --count 3
```

The first includes only Nightshift. The second combines both. Inspect project names, goals and outcomes before sharing. Paste the preview into Muse or, to email it, repeat the same command with `--send-brief HASH` using the printed hash. Changes require another preview. Sending a briefing leaves the application queue untouched. Gmail acceptance tells you only that Gmail took the email.

## Import Muse activity

Ask Muse for a JSON file of jobs it handled, including work outside Relay. Use the employer posting URL, one of `submitted`, `blocked` or `needs_review`, and a short single-line note. Leave private answers out.

```json
{"results":[{"url":"https://job-boards.greenhouse.io/example/jobs/123","status":"blocked","note":"Employer sign-in required"}]}
```

Run `python scripts/muse.py reconcile --file results.json`, then `python scripts/muse.py status`. Only supported employer links are accepted. A malformed or duplicate entry rejects the whole import. Imported URLs stay out of automatic batches, including blocked and uncertain cases. Check reported submissions against the employer and use confirm separately. Re-importing a report cannot undo a submission or confirmation.

## Send and reconcile

```sh
python scripts/muse.py apply --count 1
python scripts/muse.py status
python scripts/muse.py confirm --url "exact URL from status" --receipt "employer confirmation ID"
```

For a specific job, replace `--count 1` with `--job FULL_JOB_ID` in both preview and apply. Relay uses the latest saved review for that job to select and check its base PDF. A changed PDF requires a fresh review. Check that the final file in Muse contains the intended wording.

The apply command selects again from current data. Avoid refreshing feeds between preview and apply. It sends links, filenames, PDF fingerprints and the profile facts shown in preview, without attachments or demographic data. A request can lead to real submissions without another prompt. Start with one. Check site rules and [Muse free usage limits](https://www.meta.com/help/subscriptions/1021145227643680/). Some browser actions may require approval. Direct form submission is unverified. Counts are roles requested, not guaranteed submissions. There is no live quota API here.

Only selected US Greenhouse, Ashby, Lever and Workday paths are forwarded. Others stay in jobs.csv. Employers and eligibility still need verification in Muse. The ledger prevents local repeats for the same normalized link. It cannot see applications made elsewhere. Check Sent mail, Muse and employer history for uncertain outcomes. Record confirmed outcomes manually. Never delete the ledger to retry.

## Private host

Use one persistent volume. Do not expose the data folder via a web server. Give UID 10001 read access to profile and PDFs and write access to the data directory. Use container paths in the private profile. Run collection once before preview or mount existing recent data.

```sh
docker build -t relay .
docker run --rm -v /private/relay:/data --entrypoint python relay collect.py
docker run --rm -v /private/relay:/data relay preview
docker run --rm -v /private/relay:/data --env-file /private/relay.env relay daily --count 1
```

Schedule the last command only after testing a single live dispatch. Keep the env file outside the repository and readable only by the operator. The daily command refreshes feeds and requests real applications. Stop its scheduler to stop new requests. Cancel pending work inside Muse separately. The site starts with sample data.

## Review per role

Open docs/index.html offline or use the [review demo](https://mizuharaa.github.io/relay-jobs/). Import the collector's private jobs.json, choose the base variant, choose the matching base PDF, then paste the original and proposed text via Edit text. Review up to 1,000 lines at once. Unchanged lines anchor the comparison. Accept or reject each differing line and download the approved plain text. Review decisions live in the tab until reload. Samples are fictitious. This editor does not generate a PDF, replace your selected files or send applications.

Use Agent instructions to draft RELAY.md and place it beside profile.json. This optional UTF-8 file (4,000 characters maximum) is included in the Muse preview and in any dispatched message. Keep secrets out. It guides the agent on targets, exclusions and checklists. It does not enable submission or change the collector's filters. Inspect the exact preview and selected PDF before dispatch.


### Keep a private version history

Choose **Save review** after approving a local role. Keep the JSON private. It contains the approved text, full job ID, variant, approval time and a SHA-256 fingerprint of the base PDF. Run these from the Relay directory, substituting your downloaded file and job ID.

```sh
python scripts/muse.py review --file review.json
python scripts/muse.py history
python scripts/muse.py history --job JOB_ID
```

Relay checks the record against jobs.json and the user-confirmed PDF in profile.json. Import while the job is still listed. Each distinct review goes into the local muse.sqlite database once. History shows when a PDF has changed and retains earlier wording. Use the job filter to see the full approved text.

The checksum detects accidental edits. Anyone with the file can recalculate it, so import only your own exports. The browser hashes the file you select and cannot monitor it afterward. The text you paste is separate from the PDF. A review neither updates that PDF nor establishes what Muse submitted. Check the final document separately before any application.
