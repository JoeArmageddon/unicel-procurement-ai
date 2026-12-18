"""Deterministic techno-commercial analysis.

Claude reads the documents and judges spec compliance; every number in the report is
computed here in plain Python so it can be audited and unit-tested.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Optional

from .schemas import Boq, Quote, VendorCompliance


@dataclass
class Settings:
    expected_gst_pct: float = 18.0
    freight_loading_pct: float = 2.5     # added when freight is "extra" / unpriced
    cost_of_capital_pct: float = 12.0    # annual, used to cost advance payments
    max_advance_pct: float = 20.0
    dispatch_to_delivery_weeks: float = 2.0  # pre-dispatch money is locked up roughly this long
    required_delivery_weeks: float = 12.0
    min_warranty_months: float = 18.0
    min_validity_days: float = 30.0


@dataclass
class Issue:
    vendor: str
    category: str      # arithmetic | total | quantity | missing_item | unmapped_line | gst | technical | commercial
    severity: str      # high | medium | low
    message: str
    boq_ref: Optional[str] = None
    impact_inr: Optional[float] = None


@dataclass
class Cell:
    quoted: bool
    make: Optional[str] = None
    qty: Optional[float] = None
    rate: Optional[float] = None
    amount_at_boq_qty: Optional[float] = None
    status: str = "unknown"          # compliant | deviation | unclear | not_quoted | unknown
    acceptable: bool = False
    deviation_text: str = ""
    is_l1: bool = False              # lowest rate among all vendors
    is_l1_acceptable: bool = False   # lowest rate among technically acceptable offers


@dataclass
class VendorSummary:
    vendor: str
    stated_subtotal: Optional[float]
    computed_subtotal: float          # sum(qty x rate) as quoted
    at_boq_qty: float                 # sum(BOQ qty x rate) for quoted items
    missing_item_loading: float
    freight_loading: float
    advance_finance_cost: float
    normalised_total: float           # the comparable number (ex-GST)
    items_quoted: int
    items_acceptable: int
    critical_or_major: int
    fully_acceptable: bool
    commercially_eligible: bool       # meets warranty and delivery minimums
    delivery_weeks: Optional[float]
    advance_pct: Optional[float]
    warranty_months: Optional[float]
    rank: int = 0


@dataclass
class Analysis:
    vendors: list[str]
    boq: list[dict]
    matrix: dict[str, dict[str, Cell]]          # boq_ref -> vendor -> cell
    summaries: dict[str, VendorSummary]
    issues: list[Issue]
    best_single: Optional[str]
    best_single_total: Optional[float]
    split_award: dict[str, str]                 # boq_ref -> vendor
    split_total: Optional[float]
    split_saving: Optional[float]
    negotiation_targets: list[dict] = field(default_factory=list)
    negotiation_potential: float = 0.0
    settings: Settings = field(default_factory=Settings)

    def to_dict(self) -> dict:
        return asdict(self)


def _n(x: float, dec: int = 0) -> str:
    """Indian digit grouping (12,34,567) for messages shown to Indian finance teams."""
    neg, x = x < 0, abs(x)
    whole, _, frac = f"{x:.{dec}f}".partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        head = ",".join(re.findall(r"\d{1,2}(?=(?:\d{2})*$)", head))
        whole = f"{head},{tail}"
    return ("-" if neg else "") + whole + (f".{frac}" if frac else "")


def _close(a: float, b: float, tol_abs: float = 1.0, tol_rel: float = 0.001) -> bool:
    return abs(a - b) <= max(tol_abs, tol_rel * max(abs(a), abs(b)))


def analyse(boq: Boq, quotes: dict[str, Quote], compliance: dict[str, VendorCompliance] | None = None,
            settings: Settings | None = None) -> Analysis:
    s = settings or Settings()
    compliance = compliance or {}
    vendors = list(quotes)
    boq_items = {i.ref: i for i in boq.items}
    issues: list[Issue] = []
    matrix: dict[str, dict[str, Cell]] = {ref: {} for ref in boq_items}

    # ---- per-vendor line checks
    for v, q in quotes.items():
        comp_items = {c.boq_ref: c for c in (compliance.get(v).items if v in compliance else [])}
        seen: set[str] = set()
        for ln in q.lines:
            calc = ln.qty * ln.unit_rate
            if not _close(calc, ln.amount_printed):
                issues.append(Issue(v, "arithmetic", "high",
                                    f"Line amount printed {_n(ln.amount_printed)} but {ln.qty:g} x {_n(ln.unit_rate, 2)} = {_n(calc)}",
                                    ln.boq_ref, calc - ln.amount_printed))
            if ln.gst_pct is not None and not _close(ln.gst_pct, s.expected_gst_pct, 0.01, 0):
                issues.append(Issue(v, "gst", "medium",
                                    f"GST charged at {ln.gst_pct:g}% vs {s.expected_gst_pct:g}% applicable - invoice will be "
                                    f"short-taxed / input credit mismatch",
                                    ln.boq_ref, round(calc * (s.expected_gst_pct - ln.gst_pct) / 100, 2)))
            if ln.boq_ref is None or ln.boq_ref not in boq_items:
                issues.append(Issue(v, "unmapped_line", "low", f"Line '{ln.quoted_description[:60]}' matches no BOQ item"))
                continue
            if ln.boq_ref in seen:
                issues.append(Issue(v, "unmapped_line", "medium", "Multiple lines quoted against one BOQ item", ln.boq_ref))
                continue
            seen.add(ln.boq_ref)
            item = boq_items[ln.boq_ref]
            if not _close(ln.qty, item.qty, 0.001, 0):
                issues.append(Issue(v, "quantity", "high",
                                    f"Quoted qty {ln.qty:g} {item.unit} vs BOQ {item.qty:g} - price understated by "
                                    f"{_n((item.qty - ln.qty) * ln.unit_rate)}",
                                    ln.boq_ref, (item.qty - ln.qty) * ln.unit_rate))
            comp = comp_items.get(ln.boq_ref)
            status = comp.status if comp else "unknown"
            devs = comp.deviations if comp else []
            serious = [d for d in devs if d.severity in ("critical", "major")]
            # "unclear" = the offer is silent on a parameter. Standard practice treats silence as a clarification
            # point, not a deviation, so the item stays acceptable but is listed for confirmation before PO.
            acceptable = status in ("compliant", "unclear", "unknown") or (status == "deviation" and not serious)
            if status == "unclear":
                issues.append(Issue(v, "clarification", "low",
                                    f"Offer silent on a specified parameter - confirm before PO: {comp.note}", ln.boq_ref))
            matrix[ln.boq_ref][v] = Cell(
                quoted=True, make=ln.make, qty=ln.qty, rate=ln.unit_rate,
                amount_at_boq_qty=item.qty * ln.unit_rate, status=status, acceptable=acceptable,
                deviation_text="; ".join(f"{d.parameter}: {d.offered} (req. {d.required})" for d in devs))
            for d in devs:
                issues.append(Issue(v, "technical", {"critical": "high", "major": "high", "minor": "low"}[d.severity],
                                    f"{d.parameter}: offered {d.offered}, required {d.required} ({d.severity})", ln.boq_ref))
        for ref in boq_items:
            if ref not in seen:
                matrix[ref][v] = Cell(quoted=False, status="not_quoted")
                issues.append(Issue(v, "missing_item", "high", f"BOQ item {ref} not quoted", ref))
        # commercial
        if v in compliance:
            for c in compliance[v].commercial:
                # payment and freight are costed deterministically below
                if c.status == "deviation" and c.topic not in ("payment", "freight"):
                    issues.append(Issue(v, "commercial", "medium", f"{c.topic}: offered '{c.offered}' vs required '{c.required}'"))

        computed = sum(ln.qty * ln.unit_rate for ln in q.lines)
        printed = sum(ln.amount_printed for ln in q.lines)
        if q.stated_subtotal is not None and not _close(q.stated_subtotal, printed):
            issues.append(Issue(v, "total", "high",
                                f"Stated subtotal {_n(q.stated_subtotal)} does not equal sum of printed lines {_n(printed)} "
                                f"(difference {_n(q.stated_subtotal - printed)})", None, printed - q.stated_subtotal))

    # ---- L1 flags and missing-item loading (price a gap at the highest rate offered by others)
    for ref, row in matrix.items():
        rates = [c.rate for c in row.values() if c.quoted]
        ok_rates = [c.rate for c in row.values() if c.quoted and c.acceptable]
        for c in row.values():
            if c.quoted:
                c.is_l1 = bool(rates) and c.rate == min(rates)
                c.is_l1_acceptable = c.acceptable and bool(ok_rates) and c.rate == min(ok_rates)

    summaries: dict[str, VendorSummary] = {}
    for v, q in quotes.items():
        at_boq = sum(matrix[ref][v].amount_at_boq_qty or 0 for ref in matrix)
        missing_load = 0.0
        for ref, row in matrix.items():
            if not row[v].quoted:
                others = [c.amount_at_boq_qty for c in row.values() if c.quoted]
                missing_load += max(others) if others else 0.0
        base = at_boq + missing_load
        t = q.terms
        freight = 0.0 if t.freight_included else base * s.freight_loading_pct / 100
        weeks = t.delivery_weeks or s.required_delivery_weeks
        coc = s.cost_of_capital_pct / 100
        adv_cost = base * coc * ((t.advance_pct or 0) / 100 * weeks / 52 +
                                 (t.pre_dispatch_pct or 0) / 100 * s.dispatch_to_delivery_weeks / 52)
        eligible = ((t.warranty_months is None or t.warranty_months >= s.min_warranty_months) and
                    (t.delivery_weeks is None or t.delivery_weeks <= s.required_delivery_weeks))
        cells = [matrix[ref][v] for ref in matrix]
        crit = sum(1 for i in issues if i.vendor == v and i.category == "technical" and i.severity == "high")
        summaries[v] = VendorSummary(
            vendor=v, stated_subtotal=q.stated_subtotal,
            computed_subtotal=sum(ln.qty * ln.unit_rate for ln in q.lines),
            at_boq_qty=at_boq, missing_item_loading=missing_load, freight_loading=freight,
            advance_finance_cost=adv_cost, normalised_total=base + freight + adv_cost,
            items_quoted=sum(c.quoted for c in cells), items_acceptable=sum(c.acceptable for c in cells),
            critical_or_major=crit, fully_acceptable=eligible and all(c.quoted and c.acceptable for c in cells),
            commercially_eligible=eligible,
            delivery_weeks=t.delivery_weeks, advance_pct=t.advance_pct, warranty_months=t.warranty_months)
        # commercial threshold checks (deterministic, complement Claude's reading)
        if t.advance_pct is not None and t.advance_pct > s.max_advance_pct:
            issues.append(Issue(v, "commercial", "medium",
                                f"{t.advance_pct:g}% advance with PO (+{t.pre_dispatch_pct or 0:g}% before dispatch) vs max "
                                f"{s.max_advance_pct:g}% advance - working-capital cost ~{_n(adv_cost)}", None, adv_cost))
        if not eligible:
            issues.append(Issue(v, "commercial", "high",
                                f"Not eligible for award as offered: warranty {'not stated' if t.warranty_months is None else f'{t.warranty_months:g} months'} (min "
                                f"{s.min_warranty_months:g}), delivery {'not stated' if t.delivery_weeks is None else f'{t.delivery_weeks:g} weeks'} (max "
                                f"{s.required_delivery_weeks:g})"))
        if not t.freight_included:
            issues.append(Issue(v, "commercial", "low",
                                f"Freight not included ('{t.freight_text}') - loaded at {s.freight_loading_pct:g}% "
                                f"= {_n(freight)} for comparison", None, freight))

    ranked = sorted(summaries.values(), key=lambda x: (not x.fully_acceptable, x.normalised_total))
    for i, sm in enumerate(ranked, 1):
        sm.rank = i
    acceptable_vendors = [sm for sm in ranked if sm.fully_acceptable]
    best = acceptable_vendors[0] if acceptable_vendors else None

    # ---- split award: cheapest acceptable offer per item, carrying that vendor's loadings pro rata
    split: dict[str, str] = {}
    split_total = 0.0
    for ref, row in matrix.items():
        cands = [(c.amount_at_boq_qty, v) for v, c in row.items()
                 if c.quoted and c.acceptable and summaries[v].commercially_eligible]
        if not cands:
            split_total = None
            break
        amt, v = min(cands)
        sm = summaries[v]
        load = (sm.freight_loading + sm.advance_finance_cost) / max(sm.at_boq_qty + sm.missing_item_loading, 1)
        split[ref] = v
        split_total += amt * (1 + load)

    # ---- negotiation: where the best single vendor is above the lowest rate anyone quoted
    targets, potential = [], 0.0
    if best:
        for ref, row in matrix.items():
            mine = row[best.vendor]
            # benchmark only against offers that meet the spec - a cheaper non-compliant price is not a fair target
            l1 = min((c.rate for c in row.values() if c.quoted and c.acceptable), default=None)
            if mine.quoted and l1 is not None and mine.rate > l1 * 1.005:
                gap = (mine.rate - l1) * boq_items[ref].qty
                potential += gap
                l1_vendor = next(vv for vv, c in row.items() if c.quoted and c.acceptable and c.rate == l1)
                targets.append({"vendor": best.vendor, "boq_ref": ref, "current_rate": mine.rate, "target_rate": l1,
                                "benchmark_vendor": l1_vendor, "saving": gap})

    return Analysis(
        vendors=vendors,
        boq=[i.model_dump() for i in boq.items],
        matrix=matrix, summaries=summaries, issues=issues,
        best_single=best.vendor if best else None,
        best_single_total=best.normalised_total if best else None,
        split_award=split, split_total=split_total,
        split_saving=(best.normalised_total - split_total) if (best and split_total is not None) else None,
        negotiation_targets=targets, negotiation_potential=potential, settings=s)
