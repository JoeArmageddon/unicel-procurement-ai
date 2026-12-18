"""Deterministic 3-way match: PO x GRN x invoice, with duplicate detection."""
from __future__ import annotations

import re
from collections import defaultdict

from ..quotes.analysis import _n
from dataclasses import asdict, dataclass, field
from typing import Optional

from .schemas import GrnRegister, Invoice, PurchaseOrder


@dataclass
class MatchSettings:
    price_tolerance_pct: float = 0.5
    qty_tolerance_pct: float = 0.0


@dataclass
class Exception_:
    kind: str         # duplicate | price | qty_vs_grn | qty_vs_po | no_grn | po_ref | gstin | arithmetic | unmatched_line
    severity: str     # high | medium | low
    message: str
    po_line: Optional[str] = None
    amount: float = 0.0   # INR ex-GST at risk


@dataclass
class LineResult:
    po_line: Optional[str]
    description: str
    qty_billed: float
    rate_billed: float
    po_rate: Optional[float]
    qty_accepted: Optional[float]
    payable_qty: float
    payable_value: float


@dataclass
class InvoiceResult:
    invoice_no: str
    invoice_date: Optional[str]
    decision: str
    billed_taxable: float
    payable_taxable: float
    blocked_taxable: float
    lines: list[LineResult]
    exceptions: list[Exception_]
    duplicate_of: Optional[str] = None


@dataclass
class BatchResult:
    po_no: str
    vendor: str
    invoices: list[InvoiceResult]
    po_line_status: list[dict] = field(default_factory=list)
    gst_pct: float = 18.0

    @property
    def totals(self) -> dict:
        billed = sum(i.billed_taxable for i in self.invoices)
        payable = sum(i.payable_taxable for i in self.invoices)
        return {"invoices": len(self.invoices), "billed": billed, "payable": payable, "blocked": billed - payable,
                "blocked_incl_gst": (billed - payable) * (1 + self.gst_pct / 100),
                "approve": sum(i.decision == "APPROVE" for i in self.invoices),
                "hold": sum(i.decision == "HOLD" for i in self.invoices),
                "reject": sum(i.decision == "REJECT" for i in self.invoices)}

    def to_dict(self) -> dict:
        d = asdict(self)
        d["totals"] = self.totals
        return d


def norm(s: Optional[str]) -> str:
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


def _signature(inv: Invoice) -> tuple:
    return tuple(sorted((l.po_line or "", round(l.qty, 3), round(l.rate, 2)) for l in inv.lines))


def match(po: PurchaseOrder, grn: GrnRegister, invoices: list[Invoice], s: MatchSettings | None = None) -> BatchResult:
    s = s or MatchSettings()
    po_lines = {l.line: l for l in po.lines}
    # accepted quantity per (invoice ref, po line), plus an unreferenced pool per po line
    accepted_by_inv: dict[tuple[str, str], float] = defaultdict(float)
    for g in grn.lines:
        if g.po_no and norm(g.po_no) != norm(po.po_no):
            continue
        accepted_by_inv[(norm(g.invoice_ref), g.po_line)] += g.qty_accepted
    grn_refs = {k[0] for k in accepted_by_inv}
    total_accepted = defaultdict(float)
    for (_ref, ln), q in accepted_by_inv.items():
        total_accepted[ln] += q
    billed_cum: dict[str, float] = defaultdict(float)

    results: list[InvoiceResult] = []
    seen: list[Invoice] = []
    # oldest first; on the same date, an invoice that stores received against is treated as the original
    order = sorted(invoices, key=lambda i: (i.invoice_date or "", norm(i.invoice_no) not in grn_refs, norm(i.invoice_no)))
    for inv in order:
        exc: list[Exception_] = []
        billed = sum(l.qty * l.rate for l in inv.lines)
        # ---- duplicates: same number after normalisation, or same date + same lines + same value
        dup = None
        for prev in seen:
            same_no = norm(prev.invoice_no) == norm(inv.invoice_no)
            near_no = norm(inv.invoice_no).startswith(norm(prev.invoice_no)) or norm(prev.invoice_no).startswith(norm(inv.invoice_no))
            same_body = prev.invoice_date == inv.invoice_date and _signature(prev) == _signature(inv)
            if same_no or same_body or (near_no and abs(sum(l.qty * l.rate for l in prev.lines) - billed) < 1):
                dup = prev.invoice_no
                break
        seen.append(inv)
        if dup:
            exc.append(Exception_("duplicate", "high",
                                  f"Duplicate of invoice {dup}: same date, PO lines, quantities and value "
                                  f"(re-numbered as {inv.invoice_no}). Do not pay.", None, billed))
            results.append(InvoiceResult(inv.invoice_no, inv.invoice_date, "REJECT", billed, 0.0,
                                         billed, [], exc, duplicate_of=dup))
            continue

        if inv.po_ref and norm(inv.po_ref) != norm(po.po_no):
            exc.append(Exception_("po_ref", "high", f"Invoice quotes PO {inv.po_ref}, not {po.po_no}"))
        if inv.vendor_gstin and po.vendor_gstin and norm(inv.vendor_gstin) != norm(po.vendor_gstin):
            exc.append(Exception_("gstin", "high", f"Vendor GSTIN {inv.vendor_gstin} differs from PO vendor {po.vendor_gstin}"))
        has_grn = norm(inv.invoice_no) in grn_refs

        lines: list[LineResult] = []
        for l in inv.lines:
            if abs(l.qty * l.rate - l.taxable_value) > max(1, 0.001 * l.taxable_value):
                exc.append(Exception_("arithmetic", "medium",
                                      f"Line value {_n(l.taxable_value, 2)} != {l.qty:g} x {_n(l.rate, 2)}", l.po_line,
                                      max(0.0, l.taxable_value - l.qty * l.rate)))
            pl = po_lines.get(l.po_line or "")
            if pl is None:
                exc.append(Exception_("unmatched_line", "high", f"'{l.description}' matches no PO line", l.po_line, l.qty * l.rate))
                lines.append(LineResult(l.po_line, l.description, l.qty, l.rate, None, None, 0.0, 0.0))
                continue
            payable_rate = l.rate
            if l.rate > pl.rate * (1 + s.price_tolerance_pct / 100):
                payable_rate = pl.rate
                exc.append(Exception_("price", "high",
                                      f"Line {pl.line}: billed at {_n(l.rate, 2)}/{pl.unit or 'unit'} vs PO rate {_n(pl.rate, 2)} "
                                      f"(+{(l.rate / pl.rate - 1) * 100:.1f}%) - overcharge {_n((l.rate - pl.rate) * l.qty, 2)}",
                                      pl.line, (l.rate - pl.rate) * l.qty))
            accepted = accepted_by_inv.get((norm(inv.invoice_no), pl.line)) if has_grn else None
            payable_qty = l.qty
            if accepted is None:
                exc.append(Exception_("no_grn", "high", f"Line {pl.line}: no goods receipt recorded against this invoice",
                                      pl.line, l.qty * min(l.rate, pl.rate)))
                payable_qty = 0.0
            elif l.qty > accepted * (1 + s.qty_tolerance_pct / 100):
                payable_qty = accepted
                exc.append(Exception_("qty_vs_grn", "high",
                                      f"Line {pl.line}: billed {l.qty:g} but stores accepted {accepted:g} "
                                      f"({l.qty - accepted:g} rejected/short) - excess {_n((l.qty - accepted) * min(l.rate, pl.rate), 2)}",
                                      pl.line, (l.qty - accepted) * min(l.rate, pl.rate)))
            billed_cum[pl.line] += l.qty
            if billed_cum[pl.line] > pl.qty:
                over = billed_cum[pl.line] - pl.qty
                exc.append(Exception_("qty_vs_po", "medium",
                                      f"Line {pl.line}: cumulative billed {billed_cum[pl.line]:g} exceeds PO quantity "
                                      f"{pl.qty:g} by {over:g} - needs a PO amendment before payment of the excess",
                                      pl.line, 0.0))
            lines.append(LineResult(pl.line, l.description, l.qty, l.rate, pl.rate, accepted, payable_qty,
                                    payable_qty * payable_rate))
        payable = sum(x.payable_value for x in lines)
        decision = "APPROVE" if not exc else ("REJECT" if any(e.kind in ("po_ref", "gstin") for e in exc) else "HOLD")
        results.append(InvoiceResult(inv.invoice_no, inv.invoice_date, decision, billed,
                                     payable if decision != "REJECT" else 0.0,
                                     billed - (payable if decision != "REJECT" else 0.0), lines, exc))

    status = [{"po_line": l.line, "description": l.description, "po_qty": l.qty, "accepted": total_accepted[l.line],
               "billed_valid": billed_cum[l.line], "open_qty": l.qty - total_accepted[l.line]} for l in po.lines]
    return BatchResult(po.po_no, po.vendor_name, results, status, po.gst_pct or 18.0)
