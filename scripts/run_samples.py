"""Run both pipelines on the built-in sample documents and write sample_outputs/.

Needs a Claude credential: ANTHROPIC_API_KEY, or `ant auth login`.
Run:  python scripts/run_samples.py
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.ap import pipeline as ap  # noqa: E402
from core.persist import save_ap, save_quotes  # noqa: E402
from core.quotes import pipeline as qp  # noqa: E402
from core.quotes.report import to_excel, to_html  # noqa: E402

S, OUT = ROOT / "samples", ROOT / "sample_outputs"

# Reuse the key from .env if none is exported in this shell.
_env = ROOT / ".env"
if not os.environ.get("ANTHROPIC_API_KEY") and _env.exists():
    for _line in _env.read_text().splitlines():
        if _line.startswith("ANTHROPIC_API_KEY="):
            os.environ["ANTHROPIC_API_KEY"] = _line.split("=", 1)[1].strip().strip('"').strip("'")


def f(p: str) -> tuple[bytes, str]:
    return (S / p).read_bytes(), Path(p).name


def main() -> None:
    OUT.mkdir(exist_ok=True)
    t = time.time()
    r = qp.run(qp.Docs(boq=f("task1_quotes/BOQ_Plant2_Electrical.xlsx"),
                       spec=[f("task1_quotes/Technical_Specification.pdf")],
                       quotes={"A": f("task1_quotes/Quote_A_Voltaris.pdf"), "B": f("task1_quotes/Quote_B_Shreeji.pdf"),
                               "C": f("task1_quotes/Quote_C_Northgrid.pdf")}), progress=print)
    save_quotes(r, OUT / "task1_run.json")
    (OUT / "task1_bid_evaluation.xlsx").write_bytes(to_excel(r))
    (OUT / "task1_bid_evaluation.html").write_text(to_html(r))
    print(f"Task 1 done in {time.time() - t:.0f}s, {r.usage.calls} calls, ~${r.usage.cost_usd:.2f}")

    t = time.time()
    a = ap.run(f("task2_invoices/PO_UG-PO-2026-0912.pdf"), f("task2_invoices/GRN_Register_Plant2.xlsx"),
               [f("task2_invoices/Invoice_KCL_1042.pdf"), f("task2_invoices/Invoice_KCL_1107.pdf"),
                f("task2_invoices/Invoice_KCL_1042-R.pdf")], progress=print)
    save_ap(a, OUT / "task2_run.json")
    (OUT / "task2_invoice_match.xlsx").write_bytes(ap.to_excel(a))
    print(f"Task 2 done in {time.time() - t:.0f}s, {a.usage.calls} calls, ~${a.usage.cost_usd:.2f}")


if __name__ == "__main__":
    main()
