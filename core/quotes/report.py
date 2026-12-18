"""Excel workbook and printable HTML report for Task 1."""
from __future__ import annotations

import html
import io
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .pipeline import Result

GREEN, RED, AMBER, GREY = "D9EAD3", "F4CCCC", "FCE5CD", "EEEEEE"


def inr(x) -> str:
    if x is None:
        return "-"
    neg = x < 0
    whole = f"{abs(x):.0f}"
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return ("-" if neg else "") + whole


def vendor_names(r: Result) -> dict[str, str]:
    return {k: q.vendor_name for k, q in r.quotes.items()}


# ---------------------------------------------------------------- Excel
def _sheet(wb, title, header, rows, widths):
    ws = wb.create_sheet(title)
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="C9DCCF")
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for row in rows:
        ws.append(row)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if isinstance(c.value, (int, float)):
                c.number_format = "#,##0"
    ws.freeze_panes = "A2"
    return ws


def to_excel(r: Result) -> bytes:
    a, names = r.analysis, vendor_names(r)
    wb = Workbook()
    wb.remove(wb.active)

    rows = [[names[v], s.rank, "Yes" if s.fully_acceptable else "No", s.items_quoted, s.items_acceptable,
             s.stated_subtotal, s.computed_subtotal, s.at_boq_qty, s.missing_item_loading, s.freight_loading,
             s.advance_finance_cost, s.normalised_total, s.delivery_weeks, s.advance_pct, s.warranty_months]
            for v, s in sorted(a.summaries.items(), key=lambda kv: kv[1].rank)]
    _sheet(wb, "Summary", ["Vendor", "Rank", "Technically & commercially acceptable", "Items quoted", "Items compliant",
                           "Stated subtotal", "Computed subtotal (qty x rate)", "At BOQ quantities",
                           "Missing-item loading", "Freight loading", "Advance finance cost",
                           "Normalised total (ex-GST)", "Delivery (weeks)", "Advance %", "Warranty (months)"],
           rows, [32, 6, 14, 8, 9, 14, 14, 14, 12, 12, 12, 16, 9, 9, 9])

    hdr = ["BOQ", "Description", "Unit", "BOQ qty"]
    for v in a.vendors:
        hdr += [f"{names[v]} - make", "rate", "amount @ BOQ qty", "status"]
    rows, fills = [], []
    for item in a.boq:
        row = [item["ref"], item["description"], item["unit"], item["qty"]]
        f = []
        for v in a.vendors:
            c = a.matrix[item["ref"]][v]
            row += [c.make or "", c.rate, c.amount_at_boq_qty,
                    (c.status + (" - " + c.deviation_text if c.deviation_text else "")) if c.quoted else "NOT QUOTED"]
            f.append(GREY if not c.quoted else RED if not c.acceptable else GREEN if c.is_l1_acceptable else None)
        rows.append(row)
        fills.append(f)
    ws = _sheet(wb, "Comparison", hdr, rows, [6, 46, 6, 8] + [16, 10, 14, 28] * len(a.vendors))
    for ri, f in enumerate(fills, 2):
        for vi, color in enumerate(f):
            if color:
                for ci in range(5 + vi * 4, 9 + vi * 4):
                    ws.cell(ri, ci).fill = PatternFill("solid", fgColor=color)
    ws.append([])
    ws.append(["", "Green = lowest compliant rate; red = deviation from spec; grey = not quoted"])

    rows = [[names[i.vendor], i.severity.upper(), i.category, i.boq_ref or "", i.message, i.impact_inr]
            for i in sorted(a.issues, key=lambda i: ({"high": 0, "medium": 1, "low": 2}[i.severity], i.vendor))]
    ws = _sheet(wb, "Discrepancies", ["Vendor", "Severity", "Category", "BOQ", "Finding", "INR impact"],
                rows, [30, 9, 13, 6, 80, 12])
    for row in ws.iter_rows(min_row=2):
        row[1].fill = PatternFill("solid", fgColor={"HIGH": RED, "MEDIUM": AMBER, "LOW": GREY}[row[1].value])

    rows = []
    for v, comp in r.compliance.items():
        for it in comp.items:
            rows.append([names[v], it.boq_ref, it.status, "; ".join(f"{d.parameter}: {d.offered} vs {d.required} ({d.severity})"
                                                                 for d in it.deviations), it.note])
        for c in comp.commercial:
            rows.append([names[v], c.topic, c.status, f"offered {c.offered} / required {c.required}", ""])
    _sheet(wb, "Spec compliance", ["Vendor", "BOQ / topic", "Status", "Deviations", "Evidence"], rows, [30, 10, 12, 60, 60])

    rows = [[ref, next(i["description"] for i in a.boq if i["ref"] == ref), names[v],
             a.matrix[ref][v].amount_at_boq_qty] for ref, v in a.split_award.items()]
    rows += [[], ["", "Split-award total incl. loadings", "", a.split_total],
             ["", f"Best single vendor ({names.get(a.best_single, '-')})", "", a.best_single_total],
             ["", "Saving from split award", "", a.split_saving], [],
             ["", "Negotiation targets with best single vendor", "", ""]]
    rows += [[t["boq_ref"], f"Rate {inr(t['current_rate'])} -> target {inr(t['target_rate'])} (benchmark: {names[t['benchmark_vendor']]})",
              names[t["vendor"]], t["saving"]] for t in a.negotiation_targets]
    rows += [["", "Total negotiation potential", "", a.negotiation_potential]]
    _sheet(wb, "Savings", ["BOQ", "Item", "Vendor", "INR"], rows, [6, 70, 30, 16])

    rec = r.recommendation
    ws = wb.create_sheet("Recommendation", 0)
    ws.column_dimensions["A"].width = 120
    lines = [("Executive summary", True), (rec.executive_summary, False), ("", False),
             ("Recommended award", True), (rec.recommended_strategy, False), ("", False), ("Ranking", True)]
    lines += [(f"{x.rank}. {x.vendor} - {x.rationale}", False) for x in sorted(rec.ranking, key=lambda x: x.rank)]
    lines += [("", False), ("Negotiation points", True)]
    lines += [(f"- {n.vendor}{' (item ' + n.boq_ref + ')' if n.boq_ref else ''}: {n.point} Target: {n.target}", False)
              for n in rec.negotiation_points]
    lines += [("", False), ("Clarifications before PO", True)]
    lines += [(f"- {c.vendor}: {c.question}", False) for c in rec.clarifications]
    lines += [("", False), ("Risks", True)] + [(f"- {x}", False) for x in rec.risks]
    for text, bold in lines:
        ws.append([text])
        ws.cell(ws.max_row, 1).font = Font(bold=bold, size=12 if bold else 11)
        ws.cell(ws.max_row, 1).alignment = Alignment(wrap_text=True, vertical="top")

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------- HTML
CSS = """
body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;color:#1d2a22;max-width:1100px;margin:32px auto;padding:0 20px;line-height:1.45}
h1{font-size:24px;margin:0} h2{font-size:17px;border-bottom:2px solid #2f6b47;padding-bottom:4px;margin-top:28px}
.sub{color:#5b6b61;font-size:13px} table{border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0}
th,td{border:1px solid #cfd8d2;padding:5px 7px;vertical-align:top;text-align:left} th{background:#e3eee7}
td.n{text-align:right;white-space:nowrap} .ok{background:#e6f3e9}.bad{background:#fbe3e3}.na{background:#eee;color:#777}.l1{font-weight:700}
.sev-high{color:#b3261e;font-weight:700}.sev-medium{color:#a15c00;font-weight:700}.sev-low{color:#666}
.kpis{display:flex;gap:12px;flex-wrap:wrap}.kpi{flex:1;min-width:170px;border:1px solid #cfd8d2;border-radius:8px;padding:10px 12px}
.kpi b{display:block;font-size:20px}.kpi span{font-size:12px;color:#5b6b61}
@media print{body{margin:0}h2{page-break-after:avoid}table{page-break-inside:auto}}
"""


def to_html(r: Result, title: str = "Techno-commercial evaluation") -> str:
    a, rec, names, e = r.analysis, r.recommendation, vendor_names(r), html.escape
    best = names.get(a.best_single, "None fully acceptable")
    k = [("Recommended (single)", best),
         ("Best single normalised total", "Rs " + inr(a.best_single_total)),
         ("Split-award saving", "Rs " + inr(a.split_saving)),
         ("Negotiation potential", "Rs " + inr(a.negotiation_potential)),
         ("Findings", f"{sum(i.severity == 'high' for i in a.issues)} high / {len(a.issues)} total")]
    out = [f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{e(title)}</title><style>{CSS}</style></head><body>",
           f"<h1>{e(title)}</h1><div class='sub'>{e(r.boq.project_name or '')} &middot; {len(a.boq)} BOQ items &middot; "
           f"{len(a.vendors)} bids &middot; generated {date.today():%d %b %Y} &middot; amounts INR ex-GST</div>",
           "<div class='kpis' style='margin-top:14px'>" +
           "".join(f"<div class='kpi'><span>{e(x)}</span><b>{e(y)}</b></div>" for x, y in k) + "</div>",
           "<h2>Recommendation</h2>", f"<p>{e(rec.executive_summary)}</p>", f"<p><b>Award:</b> {e(rec.recommended_strategy)}</p>",
           "<ol>" + "".join(f"<li><b>{e(x.vendor)}</b> - {e(x.rationale)}</li>" for x in sorted(rec.ranking, key=lambda x: x.rank)) + "</ol>"]

    out.append("<h2>Bid summary</h2><table><tr><th>Rank</th><th>Vendor</th><th>Acceptable</th><th>Stated subtotal</th>"
               "<th>Computed</th><th>At BOQ qty</th><th>Loadings (missing / freight / advance)</th><th>Normalised total</th>"
               "<th>Delivery</th><th>Advance</th><th>Warranty</th></tr>")
    for v, s in sorted(a.summaries.items(), key=lambda kv: kv[1].rank):
        out.append(f"<tr class='{'ok' if s.fully_acceptable else ''}'><td>{s.rank}</td><td>{e(names[v])}</td>"
                   f"<td>{'Yes' if s.fully_acceptable else 'No'}</td><td class='n'>{inr(s.stated_subtotal)}</td>"
                   f"<td class='n'>{inr(s.computed_subtotal)}</td><td class='n'>{inr(s.at_boq_qty)}</td>"
                   f"<td class='n'>{inr(s.missing_item_loading)} / {inr(s.freight_loading)} / {inr(s.advance_finance_cost)}</td>"
                   f"<td class='n'><b>{inr(s.normalised_total)}</b></td><td>{s.delivery_weeks or '-'} wk</td>"
                   f"<td>{s.advance_pct if s.advance_pct is not None else '-'}%</td><td>{s.warranty_months or '-'} mo</td></tr>")
    out.append("</table>")

    out.append("<h2>Item-wise comparison</h2><table><tr><th>BOQ</th><th>Description</th><th>Qty</th>" +
               "".join(f"<th>{e(names[v])}</th>" for v in a.vendors) + "</tr>")
    for item in a.boq:
        out.append(f"<tr><td>{e(item['ref'])}</td><td>{e(item['description'])}</td><td class='n'>{item['qty']:g} {e(item['unit'])}</td>")
        for v in a.vendors:
            c = a.matrix[item["ref"]][v]
            if not c.quoted:
                out.append("<td class='na'>not quoted</td>")
                continue
            cls = ("bad" if not c.acceptable else "ok") + (" l1" if c.is_l1_acceptable else "")
            dev = f"<br><small>{e(c.deviation_text)}</small>" if c.deviation_text else ""
            out.append(f"<td class='{cls}'>{inr(c.rate)} / {e(item['unit'])}<br><small>{e(c.make or '')}</small>{dev}</td>")
        out.append("</tr>")
    out.append("</table><div class='sub'>Bold green = lowest compliant rate; red = deviates from specification.</div>")

    out.append("<h2>Discrepancies and deviations</h2><table><tr><th>Severity</th><th>Vendor</th><th>BOQ</th><th>Category</th>"
               "<th>Finding</th><th>INR impact</th></tr>")
    for i in sorted(a.issues, key=lambda i: ({"high": 0, "medium": 1, "low": 2}[i.severity], i.vendor)):
        out.append(f"<tr><td class='sev-{i.severity}'>{i.severity.upper()}</td><td>{e(names[i.vendor])}</td>"
                   f"<td>{e(i.boq_ref or '')}</td><td>{e(i.category)}</td><td>{e(i.message)}</td>"
                   f"<td class='n'>{inr(i.impact_inr) if i.impact_inr is not None else ''}</td></tr>")
    out.append("</table>")

    out.append("<h2>Cost optimisation</h2>")
    if a.split_award:
        out.append(f"<p>Split award across compliant, commercially eligible bidders totals <b>Rs {inr(a.split_total)}</b> "
                   f"vs <b>Rs {inr(a.best_single_total)}</b> for the best single vendor - a saving of "
                   f"<b>Rs {inr(a.split_saving)}</b>.</p><table><tr><th>BOQ</th><th>Award to</th><th>Amount @ BOQ qty</th></tr>" +
                   "".join(f"<tr><td>{ref}</td><td>{e(names[v])}</td><td class='n'>{inr(a.matrix[ref][v].amount_at_boq_qty)}</td></tr>"
                           for ref, v in a.split_award.items()) + "</table>")
    if a.negotiation_targets:
        out.append(f"<p>Negotiation targets with {e(best)} (benchmarked against compliant rates from other bids), "
                   f"potential <b>Rs {inr(a.negotiation_potential)}</b>:</p><table><tr><th>BOQ</th><th>Current rate</th>"
                   "<th>Target rate</th><th>Benchmark</th><th>Saving</th></tr>" +
                   "".join(f"<tr><td>{t['boq_ref']}</td><td class='n'>{inr(t['current_rate'])}</td><td class='n'>{inr(t['target_rate'])}</td>"
                           f"<td>{e(names[t['benchmark_vendor']])}</td><td class='n'>{inr(t['saving'])}</td></tr>"
                           for t in a.negotiation_targets) + "</table>")
    out.append("<h3>Negotiation points</h3><ul>" + "".join(
        f"<li><b>{e(n.vendor)}</b>{' (item ' + e(n.boq_ref) + ')' if n.boq_ref else ''}: {e(n.point)} <i>Target: {e(n.target)}</i></li>"
        for n in rec.negotiation_points) + "</ul>")
    out.append("<h2>Clarifications to seek before PO</h2><ul>" +
               "".join(f"<li><b>{e(c.vendor)}</b>: {e(c.question)}</li>" for c in rec.clarifications) + "</ul>")
    out.append("<h2>Risks</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in rec.risks) + "</ul>")
    s = a.settings
    out.append(f"<h2>Method</h2><p class='sub'>Claude (claude-opus-5-5) extracted the BOQ, specification and quotes into "
               f"validated schemas and judged item-wise spec compliance. All amounts, checks and rankings were computed "
               f"deterministically: bids are compared at BOQ quantities; unquoted items are loaded at the highest rate "
               f"quoted by others; unpriced freight is loaded at {s.freight_loading_pct:g}%; advance payments are costed at "
               f"{s.cost_of_capital_pct:g}% p.a. over the delivery period; a vendor is eligible for award only if every "
               f"item complies and warranty &ge; {s.min_warranty_months:g} months and delivery &le; "
               f"{s.required_delivery_weeks:g} weeks.</p></body></html>")
    return "\n".join(out)
