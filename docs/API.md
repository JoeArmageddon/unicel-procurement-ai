# API reference

The FastAPI server (`server.py`) serves the web UI and a small JSON API. Interactive OpenAPI docs are available at
`/docs` on a running server.

**Authentication.** There are no user accounts. Live runs need a Claude API key: either `ANTHROPIC_API_KEY` on the
server, or an `X-Api-Key: sk-ant-...` header sent with the run request. All other endpoints need no key.

---

## `GET /api/config`

Server capabilities and defaults.

```json
{
  "model": "claude-opus-5-5",
  "server_key": true,
  "allow_save": true,
  "saved": { "quotes": true, "invoices": true },
  "samples": { "quotes": { "boq": "...", "spec": ["..."], "quotes": ["..."] }, "invoices": { ... } },
  "defaults": {
    "quotes":   { "expected_gst_pct": 18, "freight_loading_pct": 2.5, "cost_of_capital_pct": 12,
                  "max_advance_pct": 20, "dispatch_to_delivery_weeks": 2,
                  "required_delivery_weeks": 12, "min_warranty_months": 18, "min_validity_days": 30 },
    "invoices": { "price_tolerance_pct": 0.5, "qty_tolerance_pct": 0 }
  }
}
```

---

## `POST /api/quotes/run`

Starts a Task 1 bid evaluation as a background job. The body is `multipart/form-data`.

| Field | Type | Notes |
|---|---|---|
| `use_samples` | bool | `true` uses the built-in sample package; the file fields are then ignored |
| `settings` | JSON string | Optional rule overrides (keys as in `defaults.quotes`) |
| `boq` | file | BOQ (XLSX, PDF, CSV) |
| `spec` | file, repeatable | One or more specification files |
| `quotes` | file, repeatable | At least two quotations, one per vendor (labelled A, B, C… in upload order) |

**Response** `200 {"job_id": "3f9c0a1b2d4e"}`. Returns `400` if there is no API key or the files are missing.

```bash
curl -F use_samples=true http://localhost:8000/api/quotes/run
curl -H "X-Api-Key: $KEY" -F boq=@boq.xlsx -F spec=@spec.pdf \
     -F quotes=@vendor1.pdf -F quotes=@vendor2.pdf http://localhost:8000/api/quotes/run
```

## `POST /api/invoices/run`

Starts a Task 2 invoice match. Fields: `use_samples`, `settings` (keys as in `defaults.invoices`), `po` (file), `grn`
(file), `invoices` (file, repeatable).

---

## `GET /api/jobs/{job_id}`

Job status, with progress steps appended as the pipeline runs.

```json
{
  "id": "3f9c0a1b2d4e", "kind": "quotes", "status": "running",
  "steps": [ { "t": 0.0, "msg": "Reading BOQ" },
             { "t": 9.4, "msg": "BOQ: 10 items. Reading specification and 3 quotes in parallel" } ],
  "error": null, "run_id": null, "elapsed": 41.2
}
```

`status` is `running`, `done` (then `run_id` is set) or `error` (then `error` has a readable message).

---

## `POST /api/saved/{quotes|invoices}`

Loads the recorded run from `sample_outputs/`. Returns `{"run_id": "saved-quotes"}`, or `404` if there is none.

## `GET /api/runs/{run_id}?settings={json}`

The full result view, **recomputed for the given rules** with no AI call.

**Task 1 view:**

| Key | Contents |
|---|---|
| `vendors[]` | `key`, `name`, `quote_no`, `date`, `gstin`, `terms` |
| `boq[]` | BOQ items |
| `summaries[]` | Per vendor, by rank: `stated_subtotal`, `computed_subtotal`, `at_boq_qty`, `missing_item_loading`, `freight_loading`, `advance_finance_cost`, `normalised_total`, `fully_acceptable`, `commercially_eligible`, `rank`, terms |
| `matrix[]` | Per BOQ item: `cells{vendor}` with `quoted`, `make`, `qty`, `rate`, `amount_at_boq_qty`, `status`, `acceptable`, `deviation_text`, `is_l1`, `is_l1_acceptable` |
| `issues[]` | `vendor`, `category`, `severity`, `message`, `boq_ref`, `impact_inr` |
| `best_single`, `best_single_total` | Recommended single vendor and its normalised total |
| `split` | `award[]` (`ref`, `vendor`, `amount`), `total`, `saving` |
| `negotiation` | `targets[]` (`boq_ref`, `current_rate`, `target_rate`, `benchmark_vendor`, `saving`), `potential` |
| `compliance`, `spec`, `recommendation` | Claude's outputs, as stored |
| `settings`, `usage`, `model` | Rules applied, token usage and cost, model id |

**Task 2 view:** `po`, `grn`, `batch` (`invoices[]` with `decision`, `billed_taxable`, `payable_taxable`,
`blocked_taxable`, `lines[]`, `exceptions[]`, `duplicate_of`; `po_line_status[]`; `totals`), `narrative`, `settings`,
`usage`, `model`.

## `GET /api/runs/{run_id}/report.xlsx` · `GET /api/runs/{run_id}/report.html`

Downloads the Excel report (both tasks) or the HTML report (Task 1 only), for the rules given in `?settings=`.

## `POST /api/runs/{run_id}/save`

Writes the run to `sample_outputs/` as the saved sample run. Returns `403` when `ALLOW_SAVE=0`.

---

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | (none) | Server-side Claude key; also read from `.env` |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Model override |
| `ALLOW_SAVE` | `1` | `0` disables `POST /api/runs/{id}/save` |
| `PORT` | `8000` | Port used by the Docker image |
