# Walkthrough

This is a guided tour of the application, screen by screen. It shows what an evaluator sees, what each element
means, and how to run each task on the sample documents or on your own files.

- **Ten-minute tour, no API key needed:** sections 1 to 4 use the recorded live run.
- **Live run:** section 5.
- **Your own documents:** section 6.

All screenshots below come from the recorded live run in `sample_outputs/`, captured with `scripts/screenshots.py`.

---

## Contents

1. [Overview page](#1-overview-page)
2. [Task 1: Bid evaluation](#2-task-1--bid-evaluation)
3. [Task 2: Invoice 3-way match](#3-task-2--invoice-3-way-match)
4. [Architecture page](#4-architecture-page)
5. [Running a live evaluation](#5-running-a-live-evaluation)
6. [Using your own documents](#6-using-your-own-documents)
7. [Changing the evaluation rules](#7-changing-the-evaluation-rules)
8. [Reports and exports](#8-reports-and-exports)
9. [A suggested 5-minute demo script](#9-a-suggested-5-minute-demo-script)

---

## 1. Overview page

![Overview](screenshots/01_overview.png)

The landing page explains the two tools and the design principle behind them:

- **01 Bid evaluation:** the manufacturing project intelligence platform asked for in Task 1.
- **02 Invoice 3-way match:** the cross-functional solution for Task 2 (Finance / Accounts payable).
- **"Claude does / Code does":** Claude reads the documents and makes the judgement calls. Every rupee figure is computed
  by plain, unit-tested Python, so the model never makes up a total.

The sidebar has the two tasks, the Architecture page, and the **Claude API** status button at the bottom left:

- A green dot means the server has a key configured.
- An amber dot means no key: saved runs still work, and you can paste your own key there.

---

## 2. Task 1: Bid evaluation

### 2.1 Inputs

![Bid evaluation inputs](screenshots/02_bid_inputs.png)

- **Documents**: switch between the **Sample package** and **Upload your own**. The sample package is an 11 kV / LT
  electrical package for a new production line: a BOQ (Excel), a technical specification (PDF) and three vendor
  quotations (PDF). Every file name is a link, so you can open the source document and compare it with the output.
- **Evaluation rules**: the six commercial rules the evaluation applies (see [section 7](#7-changing-the-evaluation-rules)).
- **Run evaluation** starts a live run with Claude. **Open saved sample run** loads the recorded live run instantly,
  with no API call.

### 2.2 The result

![Bid evaluation result](screenshots/03_bid_result.png)

Reading the page from the top:

1. **Recommended single award.** The vendor to award, with its *normalised* cost. The paragraph below is Claude's executive
   summary, written only from the computed figures.
2. **Four headline numbers:**
   - **Split-award saving:** how much cheaper it would be to buy each item from the cheapest compliant, eligible vendor
     instead of giving everything to one vendor.
   - **Negotiation potential:** how much the recommended vendor's price would drop if every line came down to the lowest
     *compliant* rate quoted by anyone.
   - **High-severity findings:** problems that change the decision (spec failures, missing items, arithmetic and total errors).
   - **Bids eligible for award:** bids where every item meets the spec *and* warranty and delivery meet the minimums.
3. **Award strategy.** Claude's reasoning on single versus split award. On the sample it recommends a single award: the
   split saving (₹77k) is small next to the interface risk, and negotiation is worth about 4.7 times more.
4. **Bids, normalised.** One card per vendor, ranked:
   - **Eligible / Not eligible as offered**, and how many items comply.
   - **Normalised cost**: what the bid really costs, ex-GST, once it is priced at BOQ quantities, missing items are added
     at the highest rate quoted by others, unpriced freight is loaded, and the cost of paying money in advance is included.
     The line underneath shows the quoted figure and the net adjustment.
   - **The coloured bar** splits that cost into price, missing-item loading (red), freight (amber) and cost of advance (blue).
   - **Delivery / Advance / Warranty**, in red when they break the rules.
   - **Counts** of high / medium / low findings, and whether freight is included.
5. **Item comparison** (default tab). Every BOQ line against every vendor:
   - **Green with "L1"**: the lowest rate that meets the specification.
   - **Red**: the offer deviates from the specification; the deviation is printed in the cell.
   - **Hatched grey**: not quoted.
   - **"qty 400"** in red: the vendor quoted a different quantity from the BOQ.

### 2.3 Findings

![Findings](screenshots/04_bid_findings.png)

Every problem found, sorted by severity, and filterable by severity and vendor. Each finding has a type and, where
relevant, a rupee impact:

| Type | What it means |
|---|---|
| technical | The offer does not meet a specification parameter (Claude's judgement, with evidence) |
| arithmetic | A line's printed amount ≠ quantity × rate |
| total | The stated subtotal ≠ the sum of the printed lines |
| quantity | The quoted quantity ≠ the BOQ quantity |
| gst | The GST rate differs from the applicable rate |
| missing item | A BOQ item was not quoted |
| commercial | Payment, freight, warranty, delivery, validity or eligibility issues |
| clarification | The offer is silent on a specified parameter; confirm before issuing the PO |

### 2.4 Savings

![Savings](screenshots/05_bid_savings.png)

- **Single award vs split award**: the best single vendor compared with buying each item from the cheapest compliant,
  commercially eligible vendor. The chips show which vendor each item would go to.
- **Negotiation targets**: for each line where the recommended vendor is above the lowest compliant rate, the target
  rate, the vendor whose compliant offer sets that benchmark, and the saving. Non-compliant prices are never used as
  benchmarks.

### 2.5 Recommendation

![Recommendation](screenshots/06_bid_recommendation.png)

Claude's award memo in four parts: vendor **ranking with rationale**, **negotiation points** with concrete targets,
**clarifications to seek before the PO**, and **risks**.

### 2.6 Spec compliance

![Spec compliance](screenshots/07_bid_spec_compliance.png)

The item-by-item technical verdict for each vendor: status (compliant / deviation / unclear / not quoted), each
deviation with required vs offered and severity (critical / major / minor), and the **evidence** quoted from the offer.
Commercial checks (warranty, delivery, validity, and so on) follow the items.

The **Extracted data** tab (not pictured) shows each vendor's commercial terms as Claude read them, and every
specification requirement it extracted. Use it to audit the extraction against the source PDFs.

---

## 3. Task 2: Invoice 3-way match

![Invoice match](screenshots/08_invoice_result.png)

**The problem it solves.** Around project sites, part deliveries, rejected material, rate changes and re-sent invoices
pile up. Checking each invoice against the purchase order and the goods receipt is slow, so invoices often get paid on
the vendor's figures. The three cards at the top of the page state the problem, the cost and the fix.

**The sample batch** is one cable purchase order, a goods-receipt (GRN) register with two receipts (one with 20 m
rejected), and three invoices.

**The result:**

1. **Headline.** The amount stopped before payment (including GST), and the count of approve / hold / reject decisions.
   Then Claude's summary for the finance head, and four figures: invoices checked, billed, payable now, blocked.
2. **One card per invoice**, worst first:
   - The **decision** badge, the invoice number and date, and *billed / payable / blocked* amounts.
   - A note for the accounts-payable clerk: what is wrong and what to do.
   - **Exceptions**, each tagged by kind: `duplicate`, `price`, `qty vs grn`, `qty vs po`, `no grn`, `arithmetic`,
     `po ref`, `gstin`, `unmatched line`.
   - A **line table**: billed quantity and rate against what stores accepted and the PO rate, and the payable value.
     Mismatches are shown in red.
   - A **drafted vendor email** with a **Copy email** button, for every held or rejected invoice.
3. **Process insights**: patterns worth fixing upstream (for example, stores accepting quantities beyond the PO).
4. **PO line status**: PO quantity, accepted, billed and open quantity per line.

**On the sample:**

| Invoice | Decision | Why |
|---|---|---|
| KCL/26-27/1042 | APPROVE | Matches the PO and the GRN on every line |
| KCL/26-27/1107 | HOLD | Rate ₹1,195 vs PO ₹1,150; 400 m billed vs 380 m accepted; quantities beyond the PO |
| KCL-26-27-1042R | REJECT | A renumbered duplicate of 1042: same date, lines and value |

---

## 4. Architecture page

![Architecture](screenshots/09_architecture.png)

- **The pipeline**: inputs → Claude extraction and spec compliance → deterministic checks and optimisation → recommendation and outputs.
- **Who does what**: which concerns Claude handles, which Python handles, and why.
- **Controls built in.**
- **Stack**, the **job model**, and **next steps for production**.

Full details: [ARCHITECTURE.md](ARCHITECTURE.md).

---

## 5. Running a live evaluation

1. Make sure a Claude API key is available. Either the server has one (sidebar dot is green), or click the sidebar
   button and paste your own key. It is stored only in your browser.
2. Open **Bid evaluation** with **Sample package** selected, and click **Run evaluation**.
3. A progress card lists each step as it happens:
   - Reading BOQ
   - Reading the specification and quotes in parallel
   - Checking each bid against the specification
   - Computing comparison, discrepancies and savings
   - Writing the recommendation
4. After about **2 minutes** (about $0.66 in API usage), the result appears below, labelled **live run**.
5. Do the same on **Invoice 3-way match** with **Run match**: about **1 minute** (about $0.18).

Running the same documents again can change the wording of Claude's text slightly. The numbers will not change,
because they are computed, not generated.

---

## 6. Using your own documents

**Bid evaluation**: choose **Upload your own** and drop in:

| Slot | Accepted | Notes |
|---|---|---|
| Bill of quantities | XLSX, PDF, CSV | One item per row with number, description, unit and quantity |
| Technical specification | PDF, XLSX, TXT (one or more) | Item-wise requirements and commercial conditions |
| Vendor quotations | PDF, XLSX (at least two) | One file per vendor, in any layout |

**Invoice 3-way match**: a purchase order (PDF/XLSX), a goods-receipt register or GRN documents (XLSX/PDF/CSV), and one
or more invoices (PDF/XLSX). The current version handles one PO per batch.

Scanned PDFs work through Claude's native PDF reading. Documents up to about 100 pages each are comfortable.

---

## 7. Changing the evaluation rules

Open **Evaluation rules** on either page. A change recomputes the whole result **instantly and without new AI calls**,
because only Claude's reading of the documents is stored and every number is recomputed from it.

**Bid evaluation:**

| Rule | Default | Effect |
|---|---|---|
| Applicable GST % | 18 | Lines charged at a different rate are flagged |
| Freight loading if extra (%) | 2.5 | Added to bids that exclude freight, for comparison |
| Cost of capital (% p.a.) | 12 | Prices money paid before delivery |
| Max advance allowed (%) | 20 | Advances above this are flagged |
| Required delivery (weeks) | 12 | Longer delivery makes a bid ineligible |
| Minimum warranty (months) | 18 | Shorter warranty makes a bid ineligible |

**Invoice match:** price tolerance (default 0.5%) and quantity tolerance (default 0%).

Try this: set *Required delivery* to 16 weeks and *Minimum warranty* to 12 months. Shreeji's commercial terms then
pass, but it stays ineligible because of its technical deviations. That shows the two gates work independently.

---

## 8. Reports and exports

| Export | Where | Contents |
|---|---|---|
| **Excel report** (Task 1) | Result header | Recommendation, Summary, Comparison (colour-coded), Discrepancies, Spec compliance, Savings sheets |
| **HTML report** (Task 1) | Result header | A printable single-page report |
| **Excel report** (Task 2) | Result header | Decisions, Vendor emails, PO line status sheets |
| **Results PDF** | `Results_Report.pdf` in the repository root | The full results of both tasks, with verification against planted problems |

Reports always reflect the rules currently set on the page.

---

## 9. A suggested 5-minute demo script

| Time | Screen | What to say |
|---|---|---|
| 0:00 | Overview | Two tools for a manufacturer's money flows. Claude reads and judges; code does every number. |
| 0:30 | Bid evaluation → inputs | A real-shaped package: BOQ, spec and three quotes. Open one quote PDF to show it is a normal document. |
| 1:00 | Click **Run evaluation** | Show live progress, then switch to the saved run to save time. |
| 1:30 | Result header | The cheapest-looking bid is not the right one. Northgrid is the only eligible bid. |
| 2:00 | Vendor cards | Normalisation: short quantities, missing items, freight and advances are priced in. |
| 2:30 | Item comparison | Red cells are spec failures, for example 20 kA offered against 25 kA required. |
| 3:00 | Savings | Split award ₹77k vs negotiation ₹3.6 L. The recommendation explains why it doesn't split. |
| 3:30 | Rules | Change a rule and the page recomputes instantly, with no AI cost. |
| 4:00 | Invoice match | ₹21 L stopped: a renumbered duplicate and over-billing. Show the drafted email. |
| 4:40 | Architecture | Why it can be trusted: schemas, as-printed extraction, tests, ground-truth check. |
