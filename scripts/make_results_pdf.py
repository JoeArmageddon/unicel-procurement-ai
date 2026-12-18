"""Build the results report (HTML + PDF) from the recorded live run in sample_outputs/.

Run:  python scripts/make_results_pdf.py
Writes docs/Results_Report.html and Results_Report.pdf (repo root). Needs Google Chrome for the PDF.
"""
from __future__ import annotations

import html
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.persist import load_ap, load_quotes  # noqa: E402
from core.quotes.report import inr  # noqa: E402

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
e = html.escape


def rs(x) -> str:
    return "–" if x is None else ("−" if x < 0 else "") + "₹" + inr(abs(x))


def lakh(x) -> str:
    if x is None:
        return "–"
    return f"₹{x / 1e5:.2f} L" if abs(x) >= 1e5 else rs(x)


CSS = """
@page { size: A4; margin: 16mm 15mm 18mm; }
@page cover { margin: 0; }
* { box-sizing: border-box; }
body { font: 9.6pt/1.5 "Inter", -apple-system, "Segoe UI", Roboto, sans-serif; color: #0f1d16; margin: 0;
  -webkit-print-color-adjust: exact; print-color-adjust: exact; }
h1, h2, h3 { margin: 0; }
.serif { font-family: "Instrument Serif", Georgia, serif; font-weight: 400; }
.mono { font-family: "JetBrains Mono", ui-monospace, Menlo, monospace; }
.eyebrow { font: 500 7.6pt "JetBrains Mono", monospace; letter-spacing: .1em; text-transform: uppercase; color: #2f8a57; }
.muted { color: #6d7a72; }
.cover { page: cover; height: 100vh; padding: 28mm 22mm; color: #fff; position: relative; overflow: hidden; page-break-after: always;
  background: radial-gradient(900px 400px at 90% -10%, rgba(159,224,180,.30), transparent 60%),
              radial-gradient(600px 300px at -10% 110%, rgba(159,224,180,.18), transparent 60%), #173f2c; }
.cover .eyebrow { color: #9fe0b4; }
.cover h1 { font: 400 46pt/1.02 "Instrument Serif", Georgia, serif; margin: 18mm 0 8mm; max-width: 150mm; }
.cover h1 em { color: #9fe0b4; }
.cover p { color: #cfe0d5; font-size: 11.5pt; max-width: 140mm; }
.cover .stats { position: absolute; left: 22mm; right: 22mm; bottom: 46mm; display: grid; grid-template-columns: repeat(4, 1fr); gap: 6mm; }
.cover .stats b { display: block; font: 400 26pt/1 "Instrument Serif", Georgia, serif; color: #fff; }
.cover .stats span { font-size: 8.5pt; color: #a9c7b4; }
.cover .foot { position: absolute; left: 22mm; right: 22mm; bottom: 20mm; display: flex; justify-content: space-between;
  border-top: 1px solid rgba(255,255,255,.18); padding-top: 5mm; font-size: 9pt; color: #cfe0d5; }
section { page-break-before: always; }
section.cont { page-break-before: auto; margin-top: 9mm; }
h2 { font: 400 24pt/1.1 "Instrument Serif", Georgia, serif; margin: 2mm 0 4mm; }
h3 { font-size: 10.5pt; margin: 6mm 0 2.5mm; }
p { margin: 0 0 3mm; }
.lead { font-size: 10.5pt; color: #3b4a42; }
.card { border: 1px solid #e2e6df; border-radius: 3mm; padding: 4mm 5mm; margin: 3mm 0; break-inside: avoid; }
.hero { display: grid; grid-template-columns: 1.3fr 1fr; border: 1px solid #e2e6df; border-radius: 3mm; overflow: hidden; break-inside: avoid; }
.hero .main { padding: 5mm 6mm; background: #f1f8f3; }
.hero .who { font: 400 22pt/1.1 "Instrument Serif", Georgia, serif; margin: 2mm 0 1mm; }
.hero .kpis { display: grid; grid-template-columns: 1fr 1fr; }
.hero .kpi { padding: 4mm 5mm; border-left: 1px solid #eef0eb; border-bottom: 1px solid #eef0eb; }
.hero .kpi:nth-last-child(-n+2) { border-bottom: 0; }
.kpi span { font-size: 7.8pt; color: #6d7a72; display: block; }
.kpi b { font: 400 19pt/1.15 "Instrument Serif", Georgia, serif; }
.good { color: #2f8a57; } .bad { color: #c2412d; } .warn { color: #b7791f; }
table { width: 100%; border-collapse: collapse; font-size: 8.4pt; margin: 2mm 0 3mm; }
th { text-align: left; font-weight: 600; font-size: 7.2pt; text-transform: uppercase; letter-spacing: .04em; color: #6d7a72;
  background: #f6f8f4; padding: 2mm 2.4mm; border-bottom: 1px solid #e2e6df; }
td { padding: 2mm 2.4mm; border-bottom: 1px solid #eef0eb; vertical-align: top; }
tr { break-inside: avoid; }
td.r, th.r { text-align: right; } td.c { text-align: center; }
.num { font-variant-numeric: tabular-nums; white-space: nowrap; }
.pill { display: inline-block; padding: .4mm 2mm; border-radius: 10mm; font-size: 7.4pt; font-weight: 600; white-space: nowrap; }
.pill.ok { background: #e5f5ea; color: #1d6b40; } .pill.no { background: #fbe9e5; color: #c2412d; }
.pill.am { background: #fbf1df; color: #b7791f; } .pill.gr { background: #eef0eb; color: #3b4a42; }
.cell-ok { background: #e9f6ed; } .cell-dev { background: #fcebe7; } .cell-nq { background: #f1f2ef; color: #8a948e; }
.vk { display: inline-block; width: 4.2mm; height: 4.2mm; line-height: 4.2mm; text-align: center; border-radius: 1mm;
  color: #fff; font: 600 6.8pt "JetBrains Mono", monospace; margin-right: 1.2mm; vertical-align: -.6mm; }
.vA { background: #2c7a7b; } .vB { background: #c47f17; } .vC { background: #4c5fd5; }
ul { margin: 0 0 3mm; padding-left: 4.5mm; } li { margin-bottom: 1.4mm; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 5mm; }
.email { white-space: pre-wrap; font-size: 8.4pt; background: #fafbf8; border: 1px solid #eef0eb; border-radius: 2mm; padding: 3.5mm 4mm; color: #3b4a42; }
.shot { width: 100%; border: 1px solid #e2e6df; border-radius: 2.5mm; margin: 2mm 0 1mm; }
.cap { font-size: 7.8pt; color: #6d7a72; margin-bottom: 4mm; }
.dec { font: 700 7.4pt "JetBrains Mono", monospace; letter-spacing: .06em; padding: .8mm 2.2mm; border-radius: 1.2mm; }
.dec.APPROVE { background: #e5f5ea; color: #1d6b40; } .dec.HOLD { background: #fbf1df; color: #b7791f; } .dec.REJECT { background: #fbe9e5; color: #c2412d; }
.check { color: #2f8a57; font-weight: 700; }
"""


def planted_checks(r, ap) -> list[tuple[str, str, str, bool]]:
    a = r.analysis
    iss = a.issues

    def has(v, cat, ref=None, text=None):
        return any(i.vendor == v and i.category == cat and (ref is None or i.boq_ref == ref)
                   and (text is None or text.lower() in i.message.lower()) for i in iss)

    def dev(v, ref):
        return any(it.boq_ref == ref and it.status == "deviation" for it in r.compliance[v].items)

    dec = {i.invoice_no: i.decision for i in ap.batch.invoices}
    return [
        ("Voltaris", "Line 5 amount printed ₹5,13,000; 450 × ₹1,180 = ₹5,31,000", "Arithmetic", has("A", "arithmetic", "5")),
        ("Voltaris", "Aluminium-wound transformer; spec requires copper", "Technical", dev("A", "1")),
        ("Voltaris", "Freight 'extra at actuals'; loaded for comparison", "Commercial", has("A", "commercial", text="freight")),
        ("Voltaris", "30% advance + 70% before dispatch; spec max 20% advance", "Commercial", has("A", "commercial", text="advance")),
        ("Shreeji", "VCB panel 20 kA vs 25 kA required", "Technical", dev("B", "2")),
        ("Shreeji", "APFC 350 kVAr vs 400 kVAr required", "Technical", dev("B", "4")),
        ("Shreeji", "LT cable quoted for 400 m vs 450 m in BOQ", "Quantity", has("B", "quantity", "5")),
        ("Shreeji", "GST at 12% on cables vs 18% applicable", "GST", has("B", "gst")),
        ("Shreeji", "Cable tray 1.6 mm vs 2 mm minimum", "Technical", dev("B", "8")),
        ("Shreeji", "Earthing (item 9) not quoted", "Missing item", has("B", "missing_item", "9")),
        ("Shreeji", "12-month warranty, 14-week delivery: not eligible", "Commercial", has("B", "commercial", text="not eligible")),
        ("Shreeji", "15-day validity vs 30 days required", "Commercial", has("B", "commercial", text="validity")),
        ("Northgrid", "Stated subtotal ₹51,43,900 vs ₹50,83,900 sum of lines", "Total", has("C", "total")),
        ("Invoice 1042", "Clean invoice → approve", "3-way match", dec.get("KCL/26-27/1042") == "APPROVE"),
        ("Invoice 1107", "Rate ₹1,195 vs PO ₹1,150; billed 400 m vs 380 m accepted → hold", "3-way match", dec.get("KCL/26-27/1107") == "HOLD"),
        ("Invoice 1042-R", "Renumbered duplicate → reject", "3-way match", dec.get("KCL-26-27-1042R") == "REJECT"),
    ]


def build() -> str:
    r = load_quotes(ROOT / "sample_outputs" / "task1_run.json")
    ap = load_ap(ROOT / "sample_outputs" / "task2_run.json")
    a, rec, names = r.analysis, r.recommendation, {k: q.vendor_name for k, q in r.quotes.items()}
    best = a.summaries[a.best_single]
    t = ap.batch.totals
    checks = planted_checks(r, ap)
    caught = sum(c[3] for c in checks)
    cost = r.usage.cost_usd + ap.usage.cost_usd
    vk = lambda k: f'<span class="vk v{k}">{k}</span>'  # noqa: E731
    shot = lambda n: (ROOT / "docs" / "screenshots" / n).as_uri()  # noqa: E731

    o = [f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Results Report - AI for procurement and payables</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Instrument+Serif:ital@0;1&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>
<div class="cover">
  <div class="eyebrow">Unicel Greens Pvt. Ltd. · AI Officer (Founder's Office) · Assignment results</div>
  <h1>From a stack of PDFs to a <em>defensible decision</em>.</h1>
  <p>Two working AI applications for a manufacturer's money flows: <b>vendor bid evaluation</b> for projects, and an
  <b>invoice 3-way match</b> for accounts payable. This report shows what they produced on a representative document set,
  and how far each result can be trusted.</p>
  <div class="stats">
    <div><b>{caught}/{len(checks)}</b><span>planted problems caught</span></div>
    <div><b>{lakh(a.negotiation_potential)}</b><span>negotiation potential found</span></div>
    <div><b>{lakh(t['blocked_incl_gst'])}</b><span>stopped before payment</span></div>
    <div><b>${cost:.2f}</b><span>Claude cost for both runs</span></div>
  </div>
  <div class="foot"><span>Prepared by Kshitij Takiar</span><span>{date.today():%d %B %Y}</span></div>
</div>

<section>
  <div class="eyebrow">Summary</div><h2>What was built, and what it found</h2>
  <p class="lead">Unicel Greens asked for two working AI solutions. Task 1 was a manufacturing project intelligence platform
  for vendor quotations, specifications and BOQs. Task 2 was an AI solution for another business function. Both are built as one web
  application, with Claude ({e(r.usage.log[0].split('(')[-1].rstrip(')') if r.usage.log else 'claude-opus-5-5')})
  doing the reading and judgement, and tested Python doing every calculation.</p>
  <div class="two">
    <div class="card"><div class="eyebrow">Task 1 · Bid evaluation</div>
      <p style="margin-top:2mm"><b>Award to {e(names[a.best_single] if best else '–')}</b> at {rs(a.best_single_total)} (normalised, ex-GST),
      the only one of three bids that meets the specification, warranty and delivery terms. The lowest-looking bid
      ({e(names['B'])}, {lakh(a.summaries['B'].normalised_total)}) fails on a 20 kA vs 25 kA switchgear rating, an undersized
      capacitor bank and a missing item. Negotiating the winner to compliant competitor rates is worth up to
      <b>{rs(a.negotiation_potential)}</b>. Splitting the order saves only {rs(a.split_saving)}, which is not worth the interface risk.</p></div>
    <div class="card"><div class="eyebrow">Task 2 · Invoice 3-way match</div>
      <p style="margin-top:2mm">Of {t['invoices']} invoices worth {lakh(t['billed'])} (ex-GST), <b>{t['approve']} is approved,
      {t['hold']} is held and {t['reject']} is rejected</b>. <b>{lakh(t['blocked_incl_gst'])}</b> including GST is stopped before
      payment: a renumbered duplicate invoice, a rate billed above the PO, and material billed after stores rejected it.
      Each exception comes with a drafted vendor email and an upstream process fix.</p></div>
  </div>
  <h3>How far the results can be trusted</h3>
  <p>The sample documents were generated from known data with problems planted deliberately, so the output could be
  checked against ground truth. A script (<span class="mono">scripts/check_extraction.py</span>) confirms that every
  extracted quantity, rate, amount, GST rate and subtotal matches the source documents exactly.</p>
  <table><tr><th>Document</th><th>Planted problem</th><th>Type</th><th class="c">Caught</th></tr>
  {''.join(f'<tr><td>{e(d)}</td><td>{e(p)}</td><td>{e(k)}</td><td class="c">{"<span class=check>✓</span>" if ok else "<span class=bad>✗</span>"}</td></tr>' for d, p, k, ok in checks)}
  </table>
  <p class="muted">Claude also raised two genuine points that were not planted: Voltaris's quote does not confirm the
  copper-bonded earthing electrode, or CEIG (electrical inspector) approval liaison within installation. Both appear as
  clarifications to resolve before the PO.</p>
</section>

<section>
  <div class="eyebrow">Task 1 · Bid evaluation</div><h2>Recommendation</h2>
  <div class="hero"><div class="main"><div class="eyebrow">Recommended single award</div>
    <div class="who">{e(names[a.best_single] if best else '–')}</div><div class="muted">{rs(a.best_single_total)} normalised · ex-GST</div></div>
    <div class="kpis">
      <div class="kpi"><span>Split-award saving</span><b class="good">{lakh(a.split_saving)}</b></div>
      <div class="kpi"><span>Negotiation potential</span><b class="good">{lakh(a.negotiation_potential)}</b></div>
      <div class="kpi"><span>High-severity findings</span><b class="bad">{sum(i.severity == 'high' for i in a.issues)}</b></div>
      <div class="kpi"><span>Bids eligible</span><b>{sum(s.fully_acceptable for s in a.summaries.values())} of {len(a.summaries)}</b></div>
    </div></div>
  <h3>Executive summary <span class="muted" style="font-weight:400">(written by Claude from the computed figures)</span></h3>
  <p>{e(rec.executive_summary)}</p>
  <h3>Award strategy</h3><p>{e(rec.recommended_strategy)}</p>
  <h3>Bids, normalised to a like-for-like cost (₹, ex-GST)</h3>
  <table><tr><th>#</th><th>Vendor</th><th>Eligible</th><th class="r">Quoted</th><th class="r">At BOQ qty</th>
    <th class="r">Missing items</th><th class="r">Freight</th><th class="r">Cost of advance</th><th class="r">Normalised</th>
    <th>Delivery</th><th>Advance</th><th>Warranty</th></tr>
  {''.join(f'<tr><td>{s.rank}</td><td>{vk(v)}{e(names[v])}</td><td><span class="pill {"ok" if s.fully_acceptable else "no"}">{"Yes" if s.fully_acceptable else "No"}</span></td><td class="r num">{inr(s.stated_subtotal)}</td><td class="r num">{inr(s.at_boq_qty)}</td><td class="r num">{inr(s.missing_item_loading)}</td><td class="r num">{inr(s.freight_loading)}</td><td class="r num">{inr(s.advance_finance_cost)}</td><td class="r num"><b>{inr(s.normalised_total)}</b></td><td>{s.delivery_weeks:g} wk</td><td>{s.advance_pct:g}%</td><td>{s.warranty_months:g} mo</td></tr>' for v, s in sorted(a.summaries.items(), key=lambda kv: kv[1].rank))}
  </table>
  <p class="muted">Bids are priced at BOQ quantities so a short-quoted quantity cannot look cheaper. An unquoted item is loaded at
  the highest rate quoted by another bidder. Unpriced freight is loaded at {a.settings.freight_loading_pct:g}%, and money paid before
  delivery is costed at {a.settings.cost_of_capital_pct:g}% a year.</p>
</section>

<section>
  <div class="eyebrow">Task 1 · Bid evaluation</div><h2>Item-wise comparison</h2>
  <table><tr><th>#</th><th>BOQ item</th><th class="r">Qty</th>{''.join(f'<th>{vk(v)}{e(names[v].split()[0])}</th>' for v in a.vendors)}</tr>
  {''.join(
      f'<tr><td>{e(it["ref"])}</td><td>{e(it["description"])}</td><td class="r num">{it["qty"]:g} {e(it["unit"])}</td>' +
      ''.join(
          (f'<td class="cell-nq">Not quoted</td>' if not c.quoted else
           f'<td class="{"cell-dev" if not c.acceptable else "cell-ok" if c.is_l1_acceptable else ""}"><b class="num">{rs(c.rate)}</b>'
           f'{" <span class=pill style=background:#2f8a57;color:#fff>L1</span>" if c.is_l1_acceptable else ""}<br>'
           f'<span class="muted">{e(c.make or "")}</span>{"<br><span class=bad>qty " + format(c.qty, "g") + "</span>" if c.qty != it["qty"] else ""}'
           f'{"<br><span class=bad>" + e(c.deviation_text) + "</span>" if c.deviation_text and not c.acceptable else ""}</td>')
          for c in [a.matrix[it["ref"]][v] for v in a.vendors]) + '</tr>' for it in a.boq)}
  </table>
  <p class="muted">Green = lowest rate that meets the specification (L1). Red = deviates from the specification.</p>
  <h3>Negotiation targets with {e(names[a.best_single] if best else '–')}</h3>
  <table><tr><th>Item</th><th class="r">Current rate</th><th class="r">Target</th><th>Benchmark (compliant offer)</th><th class="r">Saving</th></tr>
  {''.join(f'<tr><td>{e(x["boq_ref"])}</td><td class="r num">{rs(x["current_rate"])}</td><td class="r num"><b>{rs(x["target_rate"])}</b></td><td>{vk(x["benchmark_vendor"])}{e(names[x["benchmark_vendor"]])}</td><td class="r num good"><b>{rs(x["saving"])}</b></td></tr>' for x in a.negotiation_targets)}
  <tr><td colspan="4"><b>Total negotiation potential</b></td><td class="r num good"><b>{rs(a.negotiation_potential)}</b></td></tr></table>
</section>

<section>
  <div class="eyebrow">Task 1 · Bid evaluation</div><h2>Findings</h2>
  <table><tr><th>Severity</th><th>Vendor</th><th>Item</th><th>Type</th><th>Finding</th><th class="r">₹ impact</th></tr>
  {''.join(f'<tr><td><span class="pill {dict(high="no", medium="am", low="gr")[i.severity]}">{i.severity.upper()}</span></td><td>{vk(i.vendor)}{e(names[i.vendor].split()[0])}</td><td>{e(i.boq_ref or "")}</td><td>{e(i.category.replace("_", " "))}</td><td>{e(i.message)}</td><td class="r num">{rs(i.impact_inr) if i.impact_inr else ""}</td></tr>' for i in sorted(a.issues, key=lambda i: (["high", "medium", "low"].index(i.severity), i.vendor)))}
  </table>
</section>

<section>
  <div class="eyebrow">Task 1 · Bid evaluation</div><h2>Before issuing the PO</h2>
  <div class="two">
    <div><h3>Negotiation points</h3><ul>{''.join(f'<li><b>{e(n.vendor)}</b>{" · item " + e(n.boq_ref) if n.boq_ref else ""}: {e(n.point)} <span class="good">Target: {e(n.target)}</span></li>' for n in rec.negotiation_points)}</ul></div>
    <div><h3>Clarifications to seek</h3><ul>{''.join(f'<li><b>{e(c.vendor)}</b>: {e(c.question)}</li>' for c in rec.clarifications)}</ul>
      <h3>Risks</h3><ul>{''.join(f'<li>{e(x)}</li>' for x in rec.risks)}</ul></div>
  </div>
</section>

<section>
  <div class="eyebrow">Task 2 · Finance &amp; accounts payable</div><h2>Invoice 3-way match</h2>
  <p class="lead"><b>The problem.</b> Around project sites, part deliveries, rejected material, rate changes and re-sent invoices
  pile up. Manual matching is slow, so invoices often get paid on the vendor's figures. The tool checks every invoice against the
  purchase order and what stores actually accepted <i>before</i> payment.</p>
  <div class="hero"><div class="main"><div class="eyebrow">PO {e(ap.batch.po_no)} · {e(ap.batch.vendor)}</div>
    <div class="who">{lakh(t['blocked_incl_gst'])} stopped before payment</div>
    <div><span class="dec APPROVE">{t['approve']} APPROVE</span> <span class="dec HOLD">{t['hold']} HOLD</span> <span class="dec REJECT">{t['reject']} REJECT</span></div></div>
    <div class="kpis">
      <div class="kpi"><span>Invoices checked</span><b>{t['invoices']}</b></div>
      <div class="kpi"><span>Billed (ex-GST)</span><b>{lakh(t['billed'])}</b></div>
      <div class="kpi"><span>Payable now (ex-GST)</span><b class="good">{lakh(t['payable'])}</b></div>
      <div class="kpi"><span>Blocked (ex-GST)</span><b class="bad">{lakh(t['blocked'])}</b></div>
    </div></div>
  <h3>Summary <span class="muted" style="font-weight:400">(written by Claude)</span></h3><p>{e(ap.narrative.summary)}</p>
  <table><tr><th>Invoice</th><th>Decision</th><th class="r">Billed</th><th class="r">Payable</th><th class="r">Blocked</th><th>Exceptions</th></tr>
  {''.join(f'<tr><td class="mono">{e(i.invoice_no)}</td><td><span class="dec {i.decision}">{i.decision}</span></td><td class="r num">{rs(i.billed_taxable)}</td><td class="r num">{rs(i.payable_taxable)}</td><td class="r num bad">{rs(i.blocked_taxable) if i.blocked_taxable else "–"}</td><td>{"<br>".join(e(x.message) for x in i.exceptions) or "Matches PO and GRN"}</td></tr>' for i in ap.batch.invoices)}
  </table>
  <h3>Process insights</h3><ul>{''.join(f'<li>{e(x)}</li>' for x in ap.narrative.process_insights)}</ul>
</section>

<section>
  <div class="eyebrow">Task 2 · Finance &amp; accounts payable</div><h2>Drafted vendor emails</h2>
  {''.join(f'<div class="card"><b>{e(n.vendor_email_subject)}</b><div class="email" style="margin-top:2mm">{e(n.vendor_email_body)}</div></div>' for n in ap.narrative.invoices if n.vendor_email_body)}
</section>

<section>
  <div class="eyebrow">How it works</div><h2>Method and architecture</h2>
  <img class="shot" src="{shot('09_architecture.png')}" style="width:80%"><div class="cap">The Architecture page of the application.</div>
  <div class="two">
    <div><h3>Division of labour</h3><ul>
      <li><b>Claude reads.</b> Native PDF and spreadsheet input is turned into schema-validated data. Numbers are copied
      exactly as printed, so vendor errors surface instead of being silently corrected.</li>
      <li><b>Claude judges.</b> Each offer is checked item by item against the specification, with a severity and the quoted
      evidence for every verdict.</li>
      <li><b>Code counts.</b> Arithmetic checks, normalisation, eligibility, savings and payable amounts are plain Python,
      covered by 18 automated tests. The model never produces a total.</li>
      <li><b>Claude explains.</b> The award memo and vendor emails are written only from the computed figures.</li></ul></div>
    <div><h3>Run statistics</h3><table>
      <tr><td>Task 1 Claude calls</td><td class="r num">{r.usage.calls}</td></tr>
      <tr><td>Task 1 tokens (in / out)</td><td class="r num">{r.usage.input_tokens:,} / {r.usage.output_tokens:,}</td></tr>
      <tr><td>Task 2 Claude calls</td><td class="r num">{ap.usage.calls}</td></tr>
      <tr><td>Task 2 tokens (in / out)</td><td class="r num">{ap.usage.input_tokens:,} / {ap.usage.output_tokens:,}</td></tr>
      <tr><td>Approximate API cost, both tasks</td><td class="r num"><b>${cost:.2f}</b></td></tr>
      <tr><td>Wall-clock time</td><td class="r num">about 2 min + 1 min</td></tr></table>
      <h3>Sample documents</h3><p>All vendors, makes, GSTINs and prices are fictitious. Unicel Greens agreed by email to a
      self-prepared representative set: an 11 kV / LT electrical package (10 BOQ items, a specification, 3 quotations)
      and a cable purchase order with a GRN register and 3 invoices.</p></div>
  </div>
</section>

<section>
  <div class="eyebrow">Appendix</div><h2>Application screens</h2>
  <img class="shot" src="{shot('03_bid_result.png')}" style="max-height:225mm;object-fit:cover;object-position:top"><div class="cap">Bid evaluation: the result of the live run.</div>
</section>
<section>
  <img class="shot" src="{shot('08_invoice_result.png')}" style="max-height:240mm;object-fit:cover;object-position:top"><div class="cap">Invoice 3-way match: the result of the live run.</div>
</section>
</body></html>"""]
    return "".join(o)


def main() -> None:
    out_html = ROOT / "docs" / "Results_Report.html"
    out_pdf = ROOT / "Results_Report.pdf"
    out_html.write_text(build())
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=8000",
                    "--allow-file-access-from-files", f"--print-to-pdf={out_pdf}", out_html.as_uri()],
                   check=True, capture_output=True)
    print(out_html.relative_to(ROOT), out_pdf.relative_to(ROOT), f"{out_pdf.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
