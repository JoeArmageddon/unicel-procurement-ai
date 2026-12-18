"""Ground-truth structured data for the sample documents (what a perfect extraction returns).

Used by the unit tests and by the app's offline 'engine check' so the deterministic
analysis can be verified without calling the API.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from sample_data import BOQ, VENDORS  # noqa: E402

from core.quotes.schemas import (  # noqa: E402
    Boq, BoqItem, CommercialCheck, CommercialTerms, Deviation, ItemCompliance, Quote, QuoteLine, VendorCompliance,
)


def boq() -> Boq:
    return Boq(project_name="Plant 2", items=[BoqItem(ref=r, description=d, unit=u, qty=q) for r, d, u, q in BOQ])


def quotes() -> dict[str, Quote]:
    out = {}
    adv = {"A": 30.0, "B": 50.0, "C": 10.0}
    pre = {"A": 70.0, "B": 50.0, "C": 0.0}
    warranty = {"A": 18.0, "B": 12.0, "C": 24.0}
    for k, v in VENDORS.items():
        out[k] = Quote(
            vendor_name=v["name"], quote_no=v["quote_no"], quote_date=v["date"], gstin=v["gstin"],
            lines=[QuoteLine(boq_ref=r, quoted_description=d, make=m, qty=q, unit=None, unit_rate=rate,
                             amount_printed=amt, gst_pct=g) for r, d, m, q, rate, amt, g in v["lines"]],
            stated_subtotal=v["stated_subtotal"], stated_grand_total=None,
            terms=CommercialTerms(
                freight_text=v["freight"], freight_included="Included" in v["freight"], payment_text=v["payment"],
                advance_pct=adv[k], pre_dispatch_pct=pre[k], delivery_weeks=v["delivery_weeks"], warranty_text=v["warranty"],
                warranty_months=warranty[k], validity_days=v["validity_days"]),
            vendor_listed_deviations=[])
    return out


def _ok(ref):
    return ItemCompliance(boq_ref=ref, status="compliant", deviations=[], note="meets spec")


def _dev(ref, param, req, off, sev):
    return ItemCompliance(boq_ref=ref, status="deviation", note="see deviation",
                          deviations=[Deviation(parameter=param, required=req, offered=off, severity=sev)])


def compliance() -> dict[str, VendorCompliance]:
    refs = [r for r, *_ in BOQ]
    a = {r: _ok(r) for r in refs}
    a["1"] = _dev("1", "Winding material", "Copper", "Aluminium", "major")
    b = {r: _ok(r) for r in refs}
    b["2"] = _dev("2", "Short-time rating", "25 kA for 3 s", "20 kA for 3 s", "critical")
    b["4"] = _dev("4", "Rating", "400 kVAr", "350 kVAr", "major")
    b["8"] = _dev("8", "Sheet thickness", "2 mm", "1.6 mm", "major")
    b["9"] = ItemCompliance(boq_ref="9", status="not_quoted", deviations=[], note="not offered")
    c = {r: _ok(r) for r in refs}
    comm_b = [CommercialCheck(topic="warranty", required="18 months", offered="12 months", status="deviation"),
              CommercialCheck(topic="delivery", required="12 weeks", offered="14 weeks", status="deviation"),
              CommercialCheck(topic="validity", required="30 days", offered="15 days", status="deviation")]
    return {"A": VendorCompliance(items=list(a.values()), commercial=[]),
            "B": VendorCompliance(items=list(b.values()), commercial=comm_b),
            "C": VendorCompliance(items=list(c.values()), commercial=[])}


def result():
    """A full Task 1 Result built from ground truth plus a placeholder recommendation (no API call)."""
    from core.quotes.analysis import analyse
    from core.quotes.pipeline import Result
    from core.quotes.schemas import Recommendation, Spec, VendorRanking

    b, q, c = boq(), quotes(), compliance()
    a = analyse(b, q, c)
    rec = Recommendation(executive_summary="Placeholder summary (offline test).", recommended_strategy="Placeholder.",
                         ranking=[VendorRanking(vendor=q[v].vendor_name, rank=s.rank, rationale="-")
                                  for v, s in a.summaries.items()],
                         negotiation_points=[], clarifications=[], risks=[])
    return Result(b, Spec(item_requirements=[], commercial_requirements=[]), q, c, a, rec)


def ap_docs():
    from sample_data import AP
    from core.ap.schemas import GrnLine, GrnRegister, Invoice, InvoiceLine, POLine, PurchaseOrder

    po = AP["po"]
    p = PurchaseOrder(po_no=po["po_no"], po_date=po["date"], vendor_name=AP["vendor"]["name"],
                      vendor_gstin=AP["vendor"]["gstin"], gst_pct=po["gst_pct"], payment_terms=po["payment_terms"],
                      lines=[POLine(line=l, item_code=c, description=d, qty=q, unit=u, rate=r) for l, c, d, q, u, r in po["lines"]])
    g = GrnRegister(lines=[GrnLine(grn_no=x["grn_no"], grn_date=x["date"], po_no=po["po_no"], invoice_ref=x["invoice_ref"],
                                   po_line=l, qty_received=rec, qty_accepted=acc, remarks=None)
                           for x in AP["grns"] for l, rec, acc in x["lines"]])
    invs = [Invoice(invoice_no=i["inv_no"], invoice_date=i["date"], vendor_name=AP["vendor"]["name"],
                    vendor_gstin=AP["vendor"]["gstin"], po_ref=i["po_ref"],
                    lines=[InvoiceLine(po_line=l, description=d, qty=q, rate=r, taxable_value=q * r) for l, d, q, r in i["lines"]],
                    taxable_total=None, tax_total=None, invoice_total=None) for i in AP["invoices"]]
    return p, g, invs
