"""Compare a saved live run against the ground truth the sample documents were generated from.

Run after scripts/run_samples.py:  python scripts/check_extraction.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.persist import load_ap, load_quotes  # noqa: E402
from tests import fixtures as fx  # noqa: E402


def main() -> int:
    errors = []
    r = load_quotes(ROOT / "sample_outputs" / "task1_run.json")
    truth = fx.quotes()
    for k, t in truth.items():
        got = {l.boq_ref: l for l in r.quotes[k].lines}
        for l in t.lines:
            g = got.get(l.boq_ref)
            if g is None:
                errors.append(f"T1 {k} item {l.boq_ref}: line missing")
                continue
            for fld in ("qty", "unit_rate", "amount_printed", "gst_pct"):
                if abs((getattr(g, fld) or 0) - (getattr(l, fld) or 0)) > 0.01:
                    errors.append(f"T1 {k} item {l.boq_ref} {fld}: got {getattr(g, fld)} want {getattr(l, fld)}")
        if abs((r.quotes[k].stated_subtotal or 0) - t.stated_subtotal) > 1:
            errors.append(f"T1 {k} stated_subtotal: got {r.quotes[k].stated_subtotal} want {t.stated_subtotal}")
    want_dev = {("A", "1"), ("B", "2"), ("B", "4"), ("B", "8")}
    got_dev = {(v, it.boq_ref) for v, c in r.compliance.items() for it in c.items if it.status == "deviation"}
    for x in want_dev - got_dev:
        errors.append(f"T1 compliance: planted deviation {x} not flagged")
    for x in got_dev - want_dev:
        print(f"note: extra deviation flagged {x} (review - may be legitimate)")
    a = load_ap(ROOT / "sample_outputs" / "task2_run.json")
    want = {"KCL/26-27/1042": "APPROVE", "KCL/26-27/1107": "HOLD", "KCL-26-27-1042R": "REJECT"}
    got = {i.invoice_no: i.decision for i in a.batch.invoices}
    if got != want:
        errors.append(f"T2 decisions: got {got} want {want}")
    print("\n".join(errors) if errors else "All extracted values and decisions match ground truth.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
