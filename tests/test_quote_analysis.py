from core.quotes.analysis import analyse
from tests import fixtures as fx


def run():
    return analyse(fx.boq(), fx.quotes(), fx.compliance())


def cats(a, vendor):
    return {(i.category, i.boq_ref) for i in a.issues if i.vendor == vendor}


def test_arithmetic_error_found_on_vendor_a_line_5():
    a = run()
    hits = [i for i in a.issues if i.vendor == "A" and i.category == "arithmetic"]
    assert len(hits) == 1 and hits[0].boq_ref == "5" and hits[0].impact_inr == 18000


def test_stated_total_error_on_vendor_c():
    a = run()
    hits = [i for i in a.issues if i.vendor == "C" and i.category == "total"]
    assert len(hits) == 1 and hits[0].impact_inr == -60000


def test_vendor_b_quantity_gst_and_missing_item():
    c = cats(run(), "B")
    assert ("quantity", "5") in c
    assert {("gst", r) for r in ("5", "6", "7")} <= c
    assert ("missing_item", "9") in c


def test_only_c_is_fully_acceptable_and_ranked_first():
    a = run()
    assert [v for v, s in a.summaries.items() if s.fully_acceptable] == ["C"]
    assert a.best_single == "C" and a.summaries["C"].rank == 1


def test_normalisation_uses_boq_qty_and_loads_missing_items():
    a = run()
    b = a.summaries["B"]
    # B quoted 400 m of item 5 at 1095; compare at BOQ 450 m
    assert a.matrix["5"]["B"].amount_at_boq_qty == 450 * 1095
    # item 9 missing -> loaded at highest other offer (C: 12 x 12,400)
    assert b.missing_item_loading == 148800


def test_split_award_skips_non_compliant_items_and_ineligible_vendors():
    a = run()
    assert "B" not in a.split_award.values()          # B fails warranty/delivery minimums
    assert a.split_award["1"] == "C"                  # A's transformer is aluminium-wound
    assert a.split_saving is not None and a.split_saving > 0


def test_negotiation_targets_point_at_lower_rates():
    a = run()
    assert a.negotiation_potential > 0
    for t in a.negotiation_targets:
        assert t["target_rate"] < t["current_rate"]


def test_unclear_items_stay_acceptable_but_need_clarification():
    from core.quotes.schemas import ItemCompliance
    comp = fx.compliance()
    comp["C"].items[1] = ItemCompliance(boq_ref="2", status="unclear", deviations=[], note="relay make not stated")
    a = analyse(fx.boq(), fx.quotes(), comp)
    assert a.summaries["C"].fully_acceptable
    assert any(i.vendor == "C" and i.category == "clarification" and i.boq_ref == "2" for i in a.issues)
