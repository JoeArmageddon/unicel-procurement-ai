# Procurement Intelligence

**AI for a manufacturer's money flows: vendor bid evaluation and invoice 3-way matching.**

Submitted for the **AI Officer (Founder's Office)** assignment at **Unicel Greens Pvt. Ltd.** by **Kshitij Takiar**.

![Bid evaluation result](docs/screenshots/03_bid_result.png)

| | |
|---|---|
| **Results report (PDF)** | [`Results_Report.pdf`](Results_Report.pdf): the outcome of both tasks, verified against planted problems |
| **Walkthrough** | [`docs/WALKTHROUGH.md`](docs/WALKTHROUGH.md): a screen-by-screen tour, with a 5-minute demo script |
| **Architecture** | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): design, exact rules, data model, testing |
| **API** | [`docs/API.md`](docs/API.md) · **Sample data**: [`docs/SAMPLE_DATA.md`](docs/SAMPLE_DATA.md) |
| **Plain-text documentation** | [`DOCUMENTATION.txt`](DOCUMENTATION.txt): everything above in one text file |
| **Live app** | **https://unicel-procurement-ai.onrender.com** (free tier: the first visit may take ~1 minute to wake) |
| **Demo video** | [`demo/Demo_Walkthrough.mp4`](demo/Demo_Walkthrough.mp4): a 3-minute narrated walkthrough · script in [`demo/narration.txt`](demo/narration.txt) |

---

## Contents

1. [The assignment and what was built](#1-the-assignment-and-what-was-built)
2. [Results at a glance](#2-results-at-a-glance)
3. [Quick start](#3-quick-start)
4. [Task 1: Bid evaluation](#4-task-1--bid-evaluation)
5. [Task 2: Invoice 3-way match](#5-task-2--invoice-3-way-match)
6. [How it works](#6-how-it-works)
7. [Why the results can be trusted](#7-why-the-results-can-be-trusted)
8. [Project structure](#8-project-structure)
9. [Configuration](#9-configuration)
10. [Deployment](#10-deployment)
11. [Development and testing](#11-development-and-testing)
12. [Cost and performance](#12-cost-and-performance)
13. [Limitations and roadmap](#13-limitations-and-roadmap)

---

## 1. The assignment and what was built

| Assignment brief | Delivered |
|---|---|
| **Task 1:** an AI-powered manufacturing project intelligence platform that processes vendor quotations, technical specifications, BOQs and related project documents, supports techno-commercial evaluation, identifies discrepancies, compares specifications, highlights cost-optimisation opportunities and generates structured reports | **Bid evaluation.** Reads a BOQ, specification and any number of quotations (PDF/Excel, any layout). Checks every offer item by item against the spec, catches arithmetic, total, quantity, GST and missing-item errors, normalises bids to a like-for-like cost, finds split-award and negotiation savings, and writes an award recommendation. Exports Excel, HTML and PDF reports. |
| **Task 2:** identify a business problem in another function and build a working AI solution that shows its value | **Invoice 3-way match (Finance / Accounts payable).** Reads the purchase order, goods-receipt register and vendor invoices. Matches them line by line, catches over-billed rates, billing past the accepted quantity, over-PO billing and renumbered duplicates, decides approve / hold / reject with the exact payable amount, and drafts the vendor email for every exception. |
| Working application or prototype | One web application (FastAPI with a hand-built frontend) running both tasks, with live progress, editable rules and saved runs |
| Source code and technical architecture | This repository · [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| Deployment instructions and sample outputs | [Deployment](#10-deployment) · `sample_outputs/` · [`Results_Report.pdf`](Results_Report.pdf) |

The two tasks share one document-reading engine and one design: **Claude reads and judges; code counts.** That shows
the approach carries from projects to finance with little extra work.

---

## 2. Results at a glance

From the recorded live run on the representative sample documents (`sample_outputs/`):

**Task 1: 11 kV / LT electrical package, 10 BOQ items, 3 bids**

| | |
|---|---|
| Recommendation | **Award to Northgrid Switchgear & Cables LLP** at ₹50,93,286 normalised (ex-GST), the only bid that meets the specification, warranty and delivery terms |
| Lowest-looking bid | Shreeji at ₹47.2 L normalised is **not eligible**: a 20 kA switchgear panel against a 25 kA spec, an undersized capacitor bank, a thinner cable tray, a missing item, and failing terms |
| Negotiation potential | **₹3,61,800**, by bringing the winner down to the lowest *compliant* competitor rates, line by line |
| Split award | Saves ₹77,296 on paper; the recommendation explains why it isn't worth the interface risk |
| Errors caught | Vendor arithmetic error (₹18,000), a stated total overstated by ₹60,000, a short-quoted quantity, wrong GST, undeclared deviations |

**Task 2: one PO, two deliveries, three invoices**

| | |
|---|---|
| Decisions | 1 approve · 1 hold · 1 reject |
| Stopped before payment | **₹21.03 L including GST**: a renumbered duplicate invoice (₹17.43 L ex-GST) plus over-billing (₹38,900 ex-GST) |
| Outputs | A note for the AP clerk per invoice, ready-to-send vendor emails, and upstream process fixes |

**Accuracy:** all **16 of 16** planted problems were caught, and every extracted quantity, rate, amount, GST rate and
subtotal matches the source documents exactly (see [section 7](#7-why-the-results-can-be-trusted)).

---

## 3. Quick start

**Requirements:** Python 3.12, and an Anthropic API key for live runs. Saved runs work without one.

```bash
git clone https://github.com/JoeArmageddon/unicel-procurement-ai.git && cd unicel-procurement-ai
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # paste your key: ANTHROPIC_API_KEY=sk-ant-...
uvicorn server:app --reload   # → http://localhost:8000
```

In the app:

1. Open **Bid evaluation** and click **Open saved sample run**. The recorded result loads instantly, with no API call.
2. Or click **Run evaluation** for a live run on the sample package (~2 minutes).
3. Repeat on **Invoice 3-way match**.
4. Switch to **Upload your own** to try your own documents.

With Docker:

```bash
docker build -t procurement-ai .
docker run -p 8000:8000 -e ANTHROPIC_API_KEY=sk-ant-... procurement-ai
```

---

## 4. Task 1: Bid evaluation

**Input:** a BOQ (XLSX / PDF / CSV), one or more specification files, and two or more vendor quotations in any layout.

**What it does:**

1. **Extracts** every BOQ item, every spec requirement (one parameter per entry, including approved makes) and every
   quoted line, mapped to the BOQ, along with commercial terms (freight, advance, pre-dispatch payment, delivery,
   warranty, validity). Numbers are copied **as printed**.
2. **Checks compliance** item by item against the spec. Each item is compliant, deviation, unclear or not quoted. Each
   deviation has a severity (critical / major / minor) and the supporting quote from the offer.
3. **Finds discrepancies** in code: line arithmetic, stated totals, quantities against the BOQ, GST rates, missing
   items, advances, freight.
4. **Normalises** bids to a like-for-like cost: priced at BOQ quantities, missing items loaded at the highest rate
   quoted by others, unpriced freight loaded, and the cost of money paid before delivery included.
5. **Optimises**: eligibility, the lowest compliant rate (L1) per item, the split-award saving, and negotiation targets
   benchmarked only against compliant offers.
6. **Recommends**: Claude writes the award memo (ranking, strategy, negotiation points, clarifications, risks) using
   only the computed figures.

**Outputs:** the dashboard (verdict, vendor cards, comparison matrix, findings, savings, recommendation, compliance,
extracted data), an Excel workbook (six sheets), an HTML report and the results PDF.

| | |
|---|---|
| ![Findings](docs/screenshots/04_bid_findings.png) | ![Savings](docs/screenshots/05_bid_savings.png) |

---

## 5. Task 2: Invoice 3-way match

**Problem.** In a project-heavy manufacturer, part deliveries, rejected material, rate changes and re-sent invoices
pile up around sites. Checking each invoice against the PO and what stores actually accepted is slow, so invoices
often get paid on the vendor's figures. As an illustration: if 0.2% of spend leaks through over-billing or duplicates,
that is ₹10 lakh a year on ₹50 crore of purchases, before counting the clerk hours.

**What it does:**

1. **Extracts** the PO, the GRN register (accepted versus received quantities) and each invoice, with lines mapped to PO lines.
2. **Matches** in code:
   - duplicates, including renumbered ones
   - PO reference and GSTIN
   - rate against the PO, within a tolerance
   - billed against accepted quantity
   - cumulative billing against the PO quantity
   - arithmetic
3. **Decides** APPROVE / HOLD / REJECT and computes the exact payable and blocked amounts.
4. **Explains**: Claude writes a note for the AP clerk, a ready-to-send vendor email for every exception, and process
   insights for Purchase and Stores.

![Invoice match](docs/screenshots/08_invoice_result.png)

---

## 6. How it works

```
documents ─► Claude: extraction (schema-validated, numbers as printed)
          ─► Claude: spec compliance (verdict + severity + evidence)
          ─► Python: checks · normalisation · eligibility · L1 · split · negotiation   (Task 1)
             Python: duplicates · PO/GSTIN · price · qty vs GRN · qty vs PO          (Task 2)
          ─► Claude: recommendation / clerk notes / vendor emails (from computed figures only)
          ─► dashboard · Excel · HTML · PDF
```

| Concern | Handled by | Why |
|---|---|---|
| Reading varied PDF / Excel layouts | Claude (native PDF input) | No per-vendor templates; scanned pages work |
| Structure | Structured outputs (Pydantic schemas) | Validated data, never free text |
| Every number (totals, savings, payables) | Python | Auditable, repeatable, unit-tested |
| Engineering judgement (is 20 kA OK for a 25 kA spec?) | Claude, high effort | Needs domain reading; evidence is quoted |
| Award memo, vendor emails | Claude | Uses only the figures it is given |

**Stack:** Python 3.12 · FastAPI · Anthropic Python SDK (`claude-opus-5-5`, structured outputs, adaptive effort,
server-side fallback) · Pydantic · openpyxl · pytest. The frontend is hand-written HTML, CSS and JavaScript with no
build step. Runs execute as background jobs with live progress polling.

Full details: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## 7. Why the results can be trusted

1. **Ground truth.** The sample documents are generated from known data (`scripts/sample_data.py`) with 16 problems
   planted deliberately, so every expected answer is known in advance.
2. **Extraction check.** `scripts/check_extraction.py` compares a live run with that data: every quantity, rate,
   printed amount, GST rate and subtotal, the planted technical deviations, and the three invoice decisions. Result on
   the recorded run: *all match*.
3. **Unit tests.** 18 tests cover the deterministic engines, the reports and the API.
4. **Copy, don't correct.** Claude transcribes the vendor's numbers as printed, so vendor errors surface instead of
   being silently fixed.
5. **No generated numbers.** Every figure in the dashboard, reports and Claude's own prose comes from the computed analysis.

**What the live run caught, beyond the planted problems:** Claude flagged that Voltaris's quote does not confirm the
copper-bonded earthing electrode, or CEIG (electrical inspector) approval liaison within installation. Both are real
gaps, raised as clarifications to resolve before the PO.

---

## 8. Project structure

```
.
├── server.py                 FastAPI: background jobs, progress, JSON views, reports, static UI
├── static/                   Frontend: index.html · app.css · app.js (no build step)
├── core/
│   ├── llm.py                Claude client: structured outputs, fallback, errors, usage/cost
│   ├── files.py              PDF → document block; XLSX/CSV → text
│   ├── persist.py            Save/load runs (Claude outputs only; analysis recomputed)
│   ├── quotes/               Task 1
│   │   ├── schemas.py        Boq, Spec, Quote, VendorCompliance, Recommendation
│   │   ├── pipeline.py       Prompts and orchestration (parallel extraction and compliance)
│   │   ├── analysis.py       Deterministic engine: checks, normalisation, eligibility, savings
│   │   └── report.py         Excel workbook and HTML report
│   └── ap/                   Task 2
│       ├── schemas.py        PurchaseOrder, GrnRegister, Invoice, APNarrative
│       ├── pipeline.py       Prompts, orchestration, Excel report
│       └── match.py          Deterministic 3-way match and duplicate detection
├── samples/                  Representative documents (fictitious): task1_quotes/, task2_invoices/
├── sample_outputs/           Recorded live run: JSON, Excel, HTML
├── scripts/
│   ├── sample_data.py        Ground truth for the samples, with planted problems
│   ├── make_samples.py       Generates the sample PDFs and spreadsheets
│   ├── run_samples.py        Runs both pipelines live and writes sample_outputs/
│   ├── check_extraction.py   Verifies a live run against ground truth
│   ├── make_results_pdf.py   Builds Results_Report.pdf from the recorded run
│   ├── screenshots.py        Captures documentation screenshots
│   └── make_demo_video.py    Builds the narrated demo video from the screenshots
├── tests/                    pytest: engines, reports, API (ground-truth fixtures)
├── docs/                     WALKTHROUGH · ARCHITECTURE · API · SAMPLE_DATA · screenshots
├── demo/                     Demo_Walkthrough.mp4 · narration.txt
├── Results_Report.pdf        Results of both tasks
├── DOCUMENTATION.txt         Complete plain-text documentation
├── Dockerfile · render.yaml  Deployment
└── requirements*.txt · .env.example
```

---

## 9. Configuration

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | (none) | Claude API key, from the environment or `.env` (git-ignored). Visitors can also supply their own in the UI. |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Model override |
| `ALLOW_SAVE` | `1` | Set to `0` on public deployments to stop visitors overwriting the saved sample runs |
| `PORT` | `8000` | Port used by the Docker image |

**Evaluation rules** are set per run in the UI (or through the `settings` parameter of the API):

| Task | Rule | Default |
|---|---|---|
| 1 | Applicable GST | 18% |
| 1 | Freight loading when freight is extra | 2.5% |
| 1 | Cost of capital for advances | 12% p.a. |
| 1 | Maximum advance | 20% |
| 1 | Required delivery | 12 weeks |
| 1 | Minimum warranty | 18 months |
| 2 | Price tolerance | 0.5% |
| 2 | Quantity tolerance | 0% |

---

## 10. Deployment

**Render (recommended, free tier):**

1. Push this repository to GitHub.
2. In Render, choose **New → Blueprint** and select the repository. `render.yaml` builds the Docker image, sets
   `ALLOW_SAVE=0`, and asks for `ANTHROPIC_API_KEY`.
3. Open the URL Render gives you. Free instances sleep when idle; the first request takes about a minute to wake.

**Any Docker host** (Railway, Fly.io, a VM):

```bash
docker build -t procurement-ai .
docker run -d -p 8000:8000 -e ANTHROPIC_API_KEY=sk-ant-... -e ALLOW_SAVE=0 procurement-ai
```

Runs execute as background jobs, so platforms with short HTTP timeouts are fine. Serverless function hosts with
10–26 second limits are not suitable for the AI calls themselves.

> A deployment with a server-side key lets anyone with the link trigger paid runs (about $0.85 for both tasks).
> Remove the server key so visitors bring their own, or add authentication, if the link will be shared widely.

---

## 11. Development and testing

```bash
pip install -r requirements-dev.txt
pytest -q                              # 18 tests, no API calls

python scripts/make_samples.py         # regenerate sample documents
python scripts/run_samples.py          # live run of both tasks → sample_outputs/   (~$0.85)
python scripts/check_extraction.py     # verify that run against ground truth
python scripts/make_results_pdf.py     # rebuild Results_Report.pdf (needs Google Chrome)
python scripts/screenshots.py          # recapture docs/screenshots (server on :8601, Chrome, Pillow)
```

Continuous integration (`.github/workflows/tests.yml`) runs the test suite on every push.

---

## 12. Cost and performance

| | Claude calls | Tokens in / out | Approx. cost | Time |
|---|---|---|---|---|
| Task 1 (3 quotations) | 9 | 52,812 / 22,624 | $0.66 | ~2 min |
| Task 2 (3 invoices) | 6 | 18,500 / 5,439 | $0.18 | ~1 min |

Each extra vendor adds two calls (extraction and compliance); each extra invoice adds one. Changing evaluation rules
costs nothing, because results are recomputed from stored extractions.

---

## 13. Limitations and roadmap

**Current limitations:**

- One PO per Task 2 batch.
- Approved makes and GST rates come from the specification rather than an item master.
- No historical price benchmark.
- Runs are kept in memory, with no database, accounts or audit log.

**Next for production:**

1. ERP integration (Tally / SAP Business One / Zoho Books) to pull POs, GRNs and vendor masters.
2. Item master as the source of truth for makes, HSN codes and GST rates.
3. A historical rate database for benchmarking.
4. An approval workflow with an audit trail, and email ingestion of quotes and invoices.
5. An evaluation set of past bids and invoices with known outcomes, run on every prompt or model change.

---

*All sample vendors, makes, GSTINs and prices are fictitious and were created for this assignment.*
