# Submission — Future AGI Hacks

## Track

Track 01 — Real business problems

## Project name

EvidenceFirst

## Problem description

Business reports and spreadsheets often contain wrong numbers caused by duplicate orders, mixed amount units, join duplication, and inconsistent metric definitions. Business owners cannot tell whether the numbers they rely on are trustworthy.

EvidenceFirst is for business owners, operators, and analysts. It uses three AI agents: a Planner that confirms the metric rules, an Analyst that detects data-quality issues and computes metrics with evidence, and a Reviewer that independently re-checks the result and rejects errors. The final output is a business decision report with evidence IDs, hashes, recalculation records, and a review verdict.

## Integrity note

The demo uses a pre-announced fault injection (`--naive-demo`) to show the Reviewer rejecting a "no deduplication" mistake. The default run performs the correct calculation. Reviewer rejection is separately validated by a 40-case eval manifest.

## Repository

https://github.com/<your-account>/evidencefirst

## Demo video

Up to 3 minutes. Script: `DEMO_SCRIPT.md`.

## Checklist

- [ ] Track selected: Track 01
- [ ] Project name: EvidenceFirst
- [ ] Public GitHub repository with README and setup steps
- [ ] Demo video (up to 3 minutes)
- [ ] Demo clearly labels the fault-injection mode as a controlled demonstration
- [ ] HTTP endpoint (`app.py`) + `Dockerfile` ready for Future AGI Code connect
- [ ] Future AGI tracing turned on
- [ ] Small eval set (reviewer_case_manifest.json)
- [ ] Submit from Spaces dashboard before 7 January 2027, 23:59 IST
