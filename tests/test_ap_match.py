from core.ap.match import match
from tests import fixtures as fx


def run():
    return {r.invoice_no: r for r in match(*fx.ap_docs()).invoices}


def test_clean_invoice_approved():
    r = run()["KCL/26-27/1042"]
    assert r.decision == "APPROVE" and r.blocked_taxable == 0


def test_price_and_quantity_exceptions_held():
    r = run()["KCL/26-27/1107"]
    kinds = {e.kind for e in r.exceptions}
    assert r.decision == "HOLD" and {"price", "qty_vs_grn", "qty_vs_po"} <= kinds
    # payable = 600 m at PO rate 1150 + 380 m at 595
    assert r.payable_taxable == 600 * 1150 + 380 * 595
    assert r.blocked_taxable == 600 * 45 + 20 * 595


def test_renumbered_duplicate_rejected():
    r = run()["KCL-26-27-1042R"]
    assert r.decision == "REJECT" and r.duplicate_of == "KCL/26-27/1042"


def test_batch_totals():
    b = match(*fx.ap_docs())
    t = b.totals
    assert (t["approve"], t["hold"], t["reject"]) == (1, 1, 1)
    assert t["blocked"] == 600 * 45 + 20 * 595 + (1000 * 1150 + 800 * 595 + 1500 * 78)
