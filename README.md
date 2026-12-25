# EvidenceFirst

Evidence-first data analysis and independent quality review system.

Turn unreliable business data into trustworthy decisions: every number comes with a defined metric, a data-quality record, a reproducible calculation, an independent review, and evidence.

## The problem

Business spreadsheets and reports often contain wrong numbers caused by duplicate orders, mixed amount units, join duplication, and inconsistent metric definitions. Business owners cannot tell whether the numbers they rely on are trustworthy.

## How it works

Three AI agents collaborate:

- **Planner** — decides how the metric should be calculated (scope, deduplication, time window, unit rules, acceptance criteria).
- **Analyst** — reads the data, detects quality issues, applies the confirmed rules, computes metrics, and produces evidence (hashes, logs, previews, recalculation).
- **Reviewer** — independently re-checks source, rules, calculations, evidence, and conclusions. It rejects wrong results and only passes when evidence is sufficient.

```text
User question
   -> Planner: TASK.json (metric rules + acceptance criteria)
   -> Analyst: ANALYSIS.json + EVIDENCE (quality + calculation + evidence)
   -> Reviewer: REVIEW.json (PASS / REJECT / BLOCKED / FAIL)
   -> Business Decision Report
```

## Demo business case

Question: *"What was the net sales for November 2026, how much did it grow vs October, and which data-quality issues could affect the conclusion?"*

The demo dataset (`samples/business_case/`) contains four related tables with planted issues:

- duplicate orders
- missing payment time
- mixed amount units (yuan / fen)
- multiple refunds for one order
- missing and duplicate product references

The default run performs the correct calculation (with deduplication) and reports net sales **2550** and growth **70.0%**.

To demonstrate the Reviewer's rejection and rework loop, an explicit fault-injection mode injects a "no deduplication" mistake:

```powershell
python run_business_case.py --naive-demo
```

In that mode, the first analysis (without deduplication) wrongly reports net sales **3350** and growth **123.3%**. The Reviewer detects the duplicate order and rejects it. After the Analyst fixes the deduplication, the Reviewer passes with net sales **2550** and growth **70.0%**.

The standard answer is stored in `samples/business_case/ground_truth.json`.

## Large-scale stress case

For stress and eval there is a second, much larger dirty dataset:

```powershell
python run_business_case.py --case large
python tests/large_case_consistency.py
```

It contains about 10k orders, 25k line items and 1.5k refunds with nine planted issue types:
duplicate orders (including conflicting amounts), missing payment time, fen/yuan mixing, missing and
duplicate product references, orphan items and refunds, multiple refunds per order, and cancelled orders.

The data is generated deterministically and writes its own `ground_truth.json`:

```powershell
cd samples/large_case
python generate_data.py
```

On this larger case the Reviewer deliberately blocks: it refuses to sign off until the analysis ships
fully reproducible inputs and resolves the sensitivity of the "keep first row" deduplication rule when
duplicate amounts conflict. The numbers themselves are independently validated offline by
`tests/large_case_consistency.py` against `ground_truth.json`.

## Integrity note

The wrong number in `--naive-demo` is a controlled, pre-announced fault injection used only to demonstrate the Reviewer's independent rejection and the rework loop. The system does not claim that the model naturally made the mistake and then self-corrected. Reviewer rejection is independently covered by `tests/reviewer_case_manifest.json` (40 cases).

## Quick start

Requirements: Python 3.10+, `curl`, a DeepSeek API key.

```powershell
cd future-agi-agent
python -m pip install -r requirements.txt
$env:DEEPSEEK_API_KEY = "sk-..."
python run_business_case.py
```

Output:

- terminal log: Planner → Analyst (with error) → Reviewer REJECT → Analyst rework → Reviewer PASS
- `workspace/runs/decision_report_*.md`: the business decision report
- `workspace/runs/business_case_*.json`: full run and review records
- `workspace/runs/business_case_*.trace.jsonl`: trace of every step

## HTTP agent endpoint (Future AGI)

The three-agent workflow is also exposed as an OpenAI-compatible chat endpoint so Future AGI can connect it:

```powershell
uvicorn app:app --host 0.0.0.0 --port 8000
```

- `POST /v1/chat/completions` (alias `POST /chat`)
- `GET /health`

Messages that look like the business-case question run the business-case path; other messages run the generic three-agent orchestration. See `docs/FUTURE_AGI_INTEGRATION.md`.

## Web console (React)

The conversation-first web console lives in `frontend/` (React + TypeScript + Vite + Ant Design + ECharts).
Start the API and the frontend together:

```powershell
$env:DEEPSEEK_API_KEY = "sk-..."
python -m uvicorn console:app --host 0.0.0.0 --port 8001
cd frontend
npm install
npm run dev
```

Then open `http://localhost:5173`. The default page is a chat where you can describe the data, ask
questions, and run the Planner → Analyst → Reviewer pipeline with the conclusion report rendered in a
side panel. Other pages cover profiling, datasets, traces, evidence, and evaluation.

To serve the built frontend directly from the backend on port 8001:

```powershell
cd frontend
npm run build
cd ..
python -m uvicorn console:app --host 0.0.0.0 --port 8001
```

Then open `http://localhost:8001`.

## Tests

No API key needed (run from the project root):

```powershell
python tests/business_case_consistency.py
python tests/workflow_tests.py
python tests/large_case_consistency.py
python shared/schemas/schema_selftest.py
python tests/planner_selftest.py
python tests/analyst_selftest.py
python tests/reviewer_selftest.py
python tests/orchestrator_selftest.py
python tests/llm_selftest.py
python agents/analyst/tests/test_core.py
```

## Repository structure

```text
agents/
  planner/   # Planner 2.0 prompts, rules, planner.py
  analyst/   # Data Analyst 2.0 engine, skills, analyst.py
  reviewer/  # Reviewer 3.0 prompts, schemas, reviewer.py
shared/
  schemas/   # unified JSON schemas + validator
  GLOSSARY.md
samples/business_case/  # dirty data, business rules, ground truth
samples/large_case/     # generated large dirty data + generator + ground truth
llm.py                  # DeepSeek LLM layer (curl, JSON mode, retry)
orchestrator.py         # three-agent orchestration + rework
business_analyst.py     # business-case analysis engine
run_business_case.py    # live demo entry
app.py                  # OpenAI-compatible HTTP entrypoint for Future AGI
console.py              # FastAPI backend for the web console
generic_analyst.py      # generic CSV schema inference + profiling
generic_agent.py        # generic question-driven analysis pipeline
frontend/               # React web console
requirements.txt        # HTTP service dependencies
Dockerfile              # container definition for Future AGI Code connect
tests/                  # offline self-tests
```

## Future AGI integration

Every Future AGI Hacks project must use Future AGI. This project uses it to:

- **evaluate**: run the Reviewer case manifest (`tests/reviewer_case_manifest.json`, 40 cases) as a small eval set.
- **observe**: replay `trace.jsonl` to show Planner → Analyst → Reviewer steps.
- **connect**: `app.py` + `Dockerfile` expose an OpenAI-compatible HTTP agent for Future AGI Code connect.

See `docs/FUTURE_AGI_INTEGRATION.md`.
