# Sample documents

Unicel Greens shared no documents for the assignment, and agreed by email that representative sample documents could
be prepared instead. **Every vendor, make, GSTIN, address and price is fictitious.** Each document carries a
"SAMPLE DOCUMENT - fictitious" footer.

The documents are generated from a single source of truth, `scripts/sample_data.py`, by `scripts/make_samples.py`.
The problems are planted deliberately, so the correct answer to every check is known in advance and the tool's output
can be verified (`scripts/check_extraction.py`).

---

## Task 1: 11 kV / LT electrical package for a new production line

`samples/task1_quotes/`

| File | What it is |
|---|---|
| `BOQ_Plant2_Electrical.xlsx` | 10-item bill of quantities, RFQ UG/P2/ELEC/RFQ-014 |
| `Technical_Specification.pdf` | Item-wise technical requirements (ratings, materials, approved makes, IS standards) and commercial conditions |
| `Quote_A_Voltaris.pdf` | Voltaris Power Systems Pvt. Ltd. |
| `Quote_B_Shreeji.pdf` | Shreeji Electro Controls |
| `Quote_C_Northgrid.pdf` | Northgrid Switchgear & Cables LLP |

**BOQ**

| # | Item | Qty |
|---|---|---|
| 1 | 1000 kVA, 11/0.433 kV oil-filled distribution transformer, ONAN, Dyn11 | 1 No |
| 2 | 11 kV indoor VCB panel, 630 A, 25 kA for 3 s, numerical relay | 1 No |
| 3 | LT main PCC panel, 1600 A, 4-pole ACB incomer, 50 kA, form 3b | 1 No |
| 4 | APFC panel, 400 kVAr, detuned 7% | 1 No |
| 5 | LT power cable, 3.5C × 300 sq mm, Al, XLPE, armoured | 450 m |
| 6 | HT power cable, 3C × 240 sq mm, Al, XLPE, armoured, 11 kV (E) | 120 m |
| 7 | LT control/power cable, 4C × 16 sq mm, Cu, XLPE, armoured | 600 m |
| 8 | Perforated GI cable tray, 300 mm, 2 mm thick | 250 m |
| 9 | Maintenance-free chemical earthing electrode, 3 m | 12 No |
| 10 | Installation, testing and commissioning | 1 Lot |

**Key commercial conditions in the spec:** GST at 18%; warranty at least 18 months from supply (or 12 from
commissioning); delivery within 12 weeks; validity at least 30 days; advance at most 20%; freight quoted separately.

**Planted problems**

| Vendor | Problem | Expected detection |
|---|---|---|
| A Voltaris | Line 5 printed ₹5,13,000; 450 × ₹1,180 = ₹5,31,000 | arithmetic, ₹18,000 |
| A Voltaris | Aluminium-wound transformer (spec: copper) | technical deviation, major |
| A Voltaris | Freight extra at actuals | freight loading |
| A Voltaris | 30% advance + 70% before dispatch | advance above 20% |
| B Shreeji | VCB 20 kA for 3 s (spec: 25 kA) | technical deviation, critical |
| B Shreeji | APFC 350 kVAr (spec: 400) | technical deviation, major |
| B Shreeji | LT cable quoted for 400 m (BOQ: 450) | quantity, ₹54,750 understated |
| B Shreeji | GST 12% on three cable items | GST mismatch |
| B Shreeji | Cable tray 1.6 mm (spec: 2 mm) | technical deviation, major |
| B Shreeji | Earthing (item 9) not quoted | missing item, loaded |
| B Shreeji | 12-month warranty, 14-week delivery, 15-day validity, 50% advance | not eligible; commercial deviations |
| C Northgrid | Stated subtotal ₹51,43,900 vs lines summing to ₹50,83,900 | total error, ₹60,000 overstated |

**Intended outcome.** The cheapest-looking bid (B) is non-compliant and incomplete. A is nearly as cheap as C, but
its transformer is aluminium-wound and its payment terms are poor. C is the only eligible bid. The right answer is to
award C at its *corrected* total and negotiate using compliant rates from A and B.

---

## Task 2: cable purchase order with two deliveries and three invoices

`samples/task2_invoices/`

| File | What it is |
|---|---|
| `PO_UG-PO-2026-0912.pdf` | PO to Kaveri Cables Ltd.: line 10 (1,000 m @ ₹1,150), line 20 (800 m @ ₹595), line 30 (1,500 m @ ₹78), GST 18% |
| `GRN_Register_Plant2.xlsx` | GRN-P2-1187 (full receipt against invoice 1042) and GRN-P2-1265 (600 m of line 10, 400 m of line 20 with 20 m rejected, against invoice 1107) |
| `Invoice_KCL_1042.pdf` | Matches the PO and the GRN |
| `Invoice_KCL_1107.pdf` | Line 10 at ₹1,195 (PO ₹1,150); line 20 billed 400 m (380 m accepted); quantities beyond the PO |
| `Invoice_KCL_1042-R.pdf` | The same invoice as 1042, renumbered `KCL-26-27-1042R` |

**Expected outcome**

| Invoice | Decision | Payable (ex-GST) | Blocked (ex-GST) |
|---|---|---|---|
| KCL/26-27/1042 | APPROVE | ₹17,43,000 | – |
| KCL/26-27/1107 | HOLD | ₹9,16,100 (at PO rate, accepted qty; pending PO amendment) | ₹38,900 |
| KCL-26-27-1042R | REJECT | ₹0 | ₹17,43,000 |

**Batch:** ₹44.41 L billed, ₹17.82 L blocked ex-GST (₹21.03 L including GST).

---

## Regenerating

```bash
python scripts/make_samples.py
```

Edit `scripts/sample_data.py` to change values or plant different problems. The unit-test fixtures
(`tests/fixtures.py`) read the same data, so the tests follow automatically.
