# Architecture

This document explains how the system is built, why it is built that way, and the exact rules it applies. For a
screen-by-screen tour, see [WALKTHROUGH.md](WALKTHROUGH.md). For the HTTP interface, see [API.md](API.md).

---

## Contents

1. [Design principles](#1-design-principles)
2. [System overview](#2-system-overview)
3. [Task 1 pipeline: bid evaluation](#3-task-1-pipeline--bid-evaluation)
4. [Task 2 pipeline: invoice 3-way match](#4-task-2-pipeline--invoice-3-way-match)
5. [How Claude is used](#5-how-claude-is-used)
6. [Data model](#6-data-model)
7. [Deterministic rules](#7-deterministic-rules)
8. [Application layer](#8-application-layer)
9. [Persistence and reproducibility](#9-persistence-and-reproducibility)
10. [Verification and testing](#10-verification-and-testing)
11. [Failure handling](#11-failure-handling)
12. [Security and privacy](#12-security-and-privacy)
13. [Cost and performance](#13-cost-and-performance)
14. [Limitations](#14-limitations)
15. [Production roadmap](#15-production-roadmap)

---

## 1. Design principles

1. **Model reads, code counts.** Claude turns unstructured documents into validated structures and makes engineering
   judgements. All arithmetic, normalisation, ranking, savings and payable amounts are plain Python, covered by unit
   tests. Every rupee figure in the product can be traced to a formula.
2. **Copy, don't correct.** Extraction prompts tell Claude to copy quantities, rates, line amounts and totals *exactly
   as printed*. Otherwise the model would quietly fix the vendor's arithmetic and the discrepancy would vanish.
3. **Evidence with every verdict.** Each compliance verdict carries the parameter, the required value, the offered
   value, a severity, and a quote from the offer that supports it.
4. **Narrative only from computed figures.** The award memo, clerk notes and vendor emails are written from the
   computed analysis. Claude is told to use only the figures given.
5. **Silence is a question, not a failure.** When a quotation does not restate a spec parameter, the item stays
   acceptable but becomes a clarification to resolve before the PO. This matches normal procurement practice and
   avoids disqualifying every bid for brevity.
6. **Rules are the business's, not the model's.** GST rate, maximum advance, cost of capital, delivery, warranty and
   matching tolerances are explicit, editable settings, applied by code.

---

## 2. System overview

```
 Browser (static/: HTML + CSS + JS, no build step)
   │  upload / choose samples, poll progress, render results, change rules
   ▼
 FastAPI (server.py)
   │  POST /api/{quotes|invoices}/run  → background job (thread)
   │  GET  /api/jobs/{id}              → live progress
   │  GET  /api/runs/{id}?settings=    → results recomputed for the given rules
   ▼
 core/
   ├── files.py      PDF → Claude document block; XLSX/CSV → text
   ├── llm.py        Claude client: schema-validated calls, fallback, errors, usage
   ├── quotes/       Task 1: schemas, pipeline, analysis engine, Excel/HTML report
   ├── ap/           Task 2: schemas, pipeline (+Excel), 3-way match engine
   └── persist.py    save/load runs (Claude outputs only)
   ▼
 Anthropic API (claude-opus-5-5)
```

---

## 3. Task 1 pipeline: bid evaluation

```
BOQ ──► [Claude] BOQ extraction ─────────────┐
                                             ▼
Spec ─► [Claude] Spec extraction ──────► (parallel)
Quote A ► [Claude] Quote extraction ───┤   mapped to BOQ items
Quote B ► [Claude] Quote extraction ───┤
Quote C ► [Claude] Quote extraction ───┘
                                             ▼
          [Claude] Spec compliance, one call per vendor (parallel)
                                             ▼
          [Python] analyse(): checks → normalisation → eligibility →
                   L1 → split award → negotiation targets
                                             ▼
          [Claude] Recommendation, from the computed analysis only
                                             ▼
          JSON view → dashboard · Excel · HTML · PDF
```

`core/quotes/pipeline.py: run()` orchestrates this. Extraction of the spec and all quotes runs concurrently after the
BOQ is read, because quote lines are mapped to BOQ items. Compliance checks run concurrently, one per vendor.

---

## 4. Task 2 pipeline: invoice 3-way match

```
PO ─────► [Claude] PO extraction ─────┐
GRN ────► [Claude] GRN extraction ────┤ (parallel, lines mapped to PO lines)
Invoices ► [Claude] Invoice extraction┘
                                      ▼
          [Python] match(): duplicates → PO/GSTIN → price → qty vs GRN →
                   qty vs PO → arithmetic → decision + payable amount
                                      ▼
          [Claude] Clerk notes, vendor emails, process insights
```

---

## 5. How Claude is used

| Step | Input | Output schema | Effort |
|---|---|---|---|
| BOQ extraction | XLSX (as CSV text) or PDF | `Boq` | medium |
| Spec extraction | Spec file(s) + BOQ list | `Spec` (one parameter per requirement) | high |
| Quote extraction (one per vendor, parallel) | Quote + BOQ list | `Quote` (lines mapped to BOQ refs, terms) | medium |
| Spec compliance (one per vendor, parallel) | Spec + offer JSON | `VendorCompliance` | high |
| Recommendation | Analysis JSON | `Recommendation` | high |
| PO / GRN / invoice extraction (parallel) | PDF / XLSX | `PurchaseOrder`, `GrnRegister`, `Invoice` | medium |
| AP narrative | Match result JSON | `APNarrative` | high |

**Implementation details** (`core/llm.py`):

- Model `claude-opus-5-5`, overridable with the `CLAUDE_MODEL` environment variable.
- **Structured outputs**: `client.beta.messages.parse(output_format=<Pydantic model>)`. Each response is validated
  against the schema; there is no free-text parsing anywhere.
- **Native PDF input**: PDFs are sent as `document` content blocks, so layout and scanned pages are read directly.
  Spreadsheets are converted to CSV text, one block per sheet.
- **Adaptive reasoning effort**: `medium` for transcription, `high` for judgement and writing.
- **Server-side fallback** (`fallbacks="default"`) is enabled, so a safety-classifier decline is retried on a suitable
  model within the same call.
- **Stop reasons**: `refusal` and `max_tokens` raise a clear `LLMError` that the UI shows. They are never silently
  accepted.
- **Usage accounting**: tokens and an approximate cost are recorded for every call and shown in the UI.

**Prompting choices that matter:**

| Prompt | Key instruction | Why |
|---|---|---|
| Extraction | Copy numbers exactly as printed; Indian digit grouping explained; null if not stated | Errors must survive extraction to be detected |
| Quote extraction | Map each line to a BOQ item; split advance and pre-dispatch payments | Enables quantity checks and the cost of advance |
| Warranty field | Use the from-supply figure when both are stated | Avoids penalising "18 months from supply or 12 from commissioning" |
| Compliance | Lower rating = deviation even if undeclared; off-list make = deviation; mark *unclear* only when a critical parameter is genuinely absent; ignore price, quantity and GST | Engineering judgement without double counting |
| Recommendation / AP notes | Use only the figures provided | Numbers in prose always match the computed ones |

---

## 6. Data model

All shapes are Pydantic models, used as Claude's output schemas and as the application's internal types.

**Task 1** (`core/quotes/schemas.py`):

| Model | Key fields |
|---|---|
| `Boq` / `BoqItem` | `ref`, `description`, `unit`, `qty` |
| `Spec` | `item_requirements[]` (`boq_ref`, `parameter`, `required_value`, `mandatory`), `commercial_requirements[]` (`topic`, `requirement`) |
| `Quote` / `QuoteLine` | `boq_ref`, `make`, `qty`, `unit_rate`, `amount_printed`, `gst_pct`; `stated_subtotal`; `terms` |
| `CommercialTerms` | `freight_included`, `advance_pct`, `pre_dispatch_pct`, `delivery_weeks`, `warranty_months`, `validity_days` (plus the original text of each) |
| `VendorCompliance` | `items[]` (`status`: compliant / deviation / unclear / not_quoted; `deviations[]` with `severity`: critical / major / minor; `note`), `commercial[]` |
| `Recommendation` | `executive_summary`, `recommended_strategy`, `ranking[]`, `negotiation_points[]`, `clarifications[]`, `risks[]` |

**Task 2** (`core/ap/schemas.py`):

| Model | Key fields |
|---|---|
| `PurchaseOrder` / `POLine` | `po_no`, `vendor_gstin`, `gst_pct`; lines with `line`, `item_code`, `qty`, `rate` |
| `GrnRegister` / `GrnLine` | `grn_no`, `invoice_ref`, `po_line`, `qty_received`, `qty_accepted` |
| `Invoice` / `InvoiceLine` | `invoice_no`, `invoice_date`, `vendor_gstin`, `po_ref`; lines with `po_line`, `qty`, `rate`, `taxable_value` |
| `APNarrative` | `summary`, `invoices[]` (`explanation`, `vendor_email_subject`, `vendor_email_body`), `process_insights[]` |

The computed results are plain dataclasses: `Analysis`, `VendorSummary`, `Cell` and `Issue` in
`core/quotes/analysis.py`; `BatchResult`, `InvoiceResult` and `Exception_` in `core/ap/match.py`.

---

## 7. Deterministic rules

### 7.1 Bid evaluation (`core/quotes/analysis.py`)

| Check | Rule | Severity |
|---|---|---|
| Line arithmetic | `qty × rate` vs printed amount; tolerance max(₹1, 0.1%) | high |
| Stated total | Printed subtotal vs the sum of printed lines | high |
| Quantity | Quoted qty vs BOQ qty; shortfall valued at the vendor's rate | high |
| GST | Line GST % vs the applicable rate; impact = tax difference | medium |
| Missing item | BOQ item with no quoted line | high |
| Unmapped line | Quoted line matching no BOQ item, or two lines for one item | low / medium |
| Technical | Each deviation from compliance; critical and major make the item unacceptable | high (critical/major), low (minor) |
| Clarification | Item marked *unclear*: acceptable, but to confirm before the PO | low |
| Advance | Advance above the maximum; impact = cost of advance | medium |
| Freight | Freight not included; impact = freight loading | low |
| Eligibility | Warranty below the minimum or delivery above the required weeks | high |

**Normalised cost** (the comparable number, ex-GST):

```
normalised = Σ (BOQ qty × quoted rate)                    # bids compared at BOQ quantities
           + Σ missing items at the highest rate quoted by any other bidder
           + freight loading  (freight_loading_pct × base, if freight is not included)
           + cost of advance  (base × cost_of_capital × (advance% × delivery_weeks/52
                                                       + pre_dispatch% × 2/52))
```

**Acceptability and eligibility:**

- An item is *acceptable* if it is compliant or unclear, or has only minor deviations.
- A vendor is *eligible* (fully acceptable) if every BOQ item is quoted and acceptable, warranty ≥ minimum, and
  delivery ≤ required.

**Ranking**: eligible vendors first, then by normalised cost.

**Split award**: for each item, the cheapest acceptable offer among commercially eligible vendors. Each vendor's
freight and advance loadings are carried pro rata. Saving = best single eligible vendor − split total.

**Negotiation targets**: for each item where the best single vendor's rate exceeds the lowest *acceptable* rate from
any bidder by more than 0.5%. Target = that rate; saving = difference × BOQ qty. A cheaper non-compliant price is
never used as a benchmark.

### 7.2 Invoice 3-way match (`core/ap/match.py`)

Invoices are processed oldest first. On the same date, an invoice that stores received against is treated as the
original.

| Check | Rule | Outcome |
|---|---|---|
| Duplicate | Same normalised number; or same date + same lines (PO line, qty, rate); or a prefix-matching number with the same value | REJECT, nothing payable |
| PO reference | Invoice quotes a different PO | REJECT |
| GSTIN | Vendor GSTIN differs from the PO's | REJECT |
| Price | Billed rate > PO rate × (1 + tolerance), default 0.5% | HOLD; pay at PO rate |
| Quantity vs GRN | Billed qty > qty accepted against this invoice | HOLD; pay accepted qty |
| No GRN | No receipt recorded against the invoice | HOLD; nothing payable on the line |
| Quantity vs PO | Cumulative billed > PO qty | HOLD; needs PO amendment |
| Arithmetic | Printed line value ≠ qty × rate | HOLD |
| Unmatched line | Invoice line matches no PO line | HOLD |

`payable = Σ payable_qty × min(billed rate, PO rate)`; `blocked = billed − payable`.

Identifiers are normalised (uppercase, non-alphanumerics removed) so `KCL/26-27/1042` and `KCL-26-27-1042` compare equal.

---

## 8. Application layer

**Backend** (`server.py`, FastAPI):

- Each run is a **background job** on a thread. The pipeline's progress callback appends messages to the job, and the
  browser polls `GET /api/jobs/{id}` every 1.2 s. This avoids HTTP timeouts on runs of 1 to 3 minutes and gives live
  feedback.
- Completed runs are kept in memory, keyed by run id. Saved runs from `sample_outputs/` are loaded on request.
- `GET /api/runs/{id}?settings=…` recomputes the analysis with the given rules on every call. This is cheap and
  involves no Claude call.
- An optional `X-Api-Key` header lets a visitor use their own key for their own runs.
- `ALLOW_SAVE=0` disables overwriting the saved sample runs on public deployments.

**Frontend** (`static/`): hand-written HTML, CSS and ES-module JavaScript, with no framework and no build step.

- Hash routing (`#/`, `#/quotes`, `#/invoices`, `#/architecture`). Deep links such as `#/quotes/saved/findings` open a
  saved run on a given tab; these are used for demos and the documentation screenshots.
- Drag-and-drop uploads, a live progress timeline, editable rules with debounced recompute, and filterable findings.
- Design tokens in CSS variables. Inter for UI text, Instrument Serif for headlines and figures, JetBrains Mono for
  labels. A responsive layout down to phone width. Honours `prefers-reduced-motion`.

---

## 9. Persistence and reproducibility

`core/persist.py` stores **only Claude's outputs** for a run: the extracted BOQ, spec, quotes, compliance and
recommendation (Task 1), or the extracted PO, GRN, invoices and narrative (Task 2), plus token usage. Every analysis,
match, view and report is **recomputed** from those on load. As a result:

- The dashboard, Excel, HTML and PDF reports always agree with each other and with the tested engine.
- Changing the rules or fixing a rule bug updates saved runs without new AI calls.
- The API key is never written to disk by the application.

---

## 10. Verification and testing

| Layer | How it is verified |
|---|---|
| Deterministic engines | 18 tests in `tests/` (pytest) against ground-truth fixtures: arithmetic, totals, quantity, GST, missing items, eligibility, split award, negotiation, clarification handling, all three invoice decisions, payable amounts, reports, API |
| Extraction accuracy | `scripts/check_extraction.py` compares a live run with the data the sample documents were generated from: every quantity, rate, printed amount, GST rate and subtotal, the planted deviations, and the invoice decisions |
| End to end | `scripts/run_samples.py` runs both pipelines live and writes `sample_outputs/` |
| Results | `Results_Report.pdf` tabulates all 16 planted problems and whether each was caught (16/16 on the recorded run) |

The sample documents (`scripts/sample_data.py` → `scripts/make_samples.py`) are generated from one source of truth,
so the expected answer for every check is known in advance.

---

## 11. Failure handling

| Failure | Behaviour |
|---|---|
| No API key | Run buttons disabled; the API returns 400 with a clear message; saved runs still work |
| Invalid key / rate limit / API error / network | `LLMError` with a specific message, shown in the progress card |
| Refusal | Server-side fallback first; if the whole chain refuses, a clear error |
| Output truncated (`max_tokens`) | Explicit error rather than partial data |
| Schema-invalid output | Explicit error |
| Unsupported file type | 400 with the accepted types |
| Server restart | In-memory runs are lost; the UI says so and the saved runs remain available |

---

## 12. Security and privacy

- The API key is read from the environment or `.env` (git-ignored), or supplied per request by the visitor. It is
  never logged, stored in run files, or returned by the API.
- Uploaded documents are held in memory for the duration of the run and are not written to disk.
- All sample data is fictitious.
- A public deployment with a server key lets anyone trigger paid runs. Keep `ALLOW_SAVE=0`, and consider removing the
  server key so visitors supply their own, or adding authentication.

---

## 13. Cost and performance

From the recorded run on the sample documents:

| | Claude calls | Tokens in / out | Approx. cost | Time |
|---|---|---|---|---|
| Task 1 (3 quotes) | 9 | 52,812 / 22,624 | $0.66 | ~2 min |
| Task 2 (3 invoices) | 6 | 18,500 / 5,439 | $0.18 | ~1 min |

Cost scales roughly linearly with the number of vendors or invoices: two calls per extra vendor, one per extra invoice.

---

## 14. Limitations

- Task 2 handles one purchase order per batch.
- Approved makes and GST rates come from the specification; in production they should come from an item master.
- Evaluation is against the current bids only, with no historical rate benchmark.
- Runs are held in memory; there is no database, user accounts or audit log yet.
- Very large documents (hundreds of pages) would need chunking.

---

## 15. Production roadmap

1. **ERP integration** (Tally / SAP Business One / Zoho Books): pull POs, GRNs and the vendor master instead of uploading them.
2. **Item master** as the source of truth for approved makes, HSN codes and GST rates.
3. **Historical rate database**: benchmark every quote against past purchase prices.
4. **Workflow**: approvals, an audit trail, and email ingestion for quotes and invoices.
5. **Evaluation set** of past bids and invoices with known outcomes, run on every prompt or model change.
6. **Storage**: a database for runs and documents, with user accounts and roles.
