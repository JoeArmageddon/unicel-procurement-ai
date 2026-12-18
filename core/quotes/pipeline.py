"""Task 1 pipeline: documents -> structured data -> compliance -> analysis -> recommendation."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable

from ..files import to_blocks
from ..llm import Usage, structured, text_block
from .analysis import Analysis, Settings, analyse
from .schemas import Boq, Quote, Recommendation, Spec, VendorCompliance

EXTRACT_SYSTEM = (
    "You are a procurement engineer at an Indian manufacturing company. You transcribe project documents into "
    "structured data with complete fidelity. Copy numbers exactly as printed - never correct arithmetic, "
    "quantities or totals, because downstream checks rely on the printed values. Indian digit grouping "
    "(12,34,567.00) means 1234567.00. If something is not stated, return null rather than guessing."
)

COMPLIANCE_SYSTEM = (
    "You are a senior electrical/project engineer doing the technical evaluation of a vendor bid against the "
    "buyer's specification. Judge each BOQ item strictly against the stated requirements. A lower rating than "
    "required (current, short-circuit, kVAr, thickness, material) is a deviation even if the vendor does not "
    "call it one. A make outside the approved-makes list is a deviation. Vendor quotations rarely restate every "
    "spec line: when the quoted description and approved make are consistent with the requirement and nothing in "
    "the offer contradicts it, mark the item 'compliant'. Use 'unclear' only when a mandatory, performance- or "
    "safety-critical parameter is genuinely absent and cannot be inferred, and name that parameter in the note. "
    "Judge technical conformity only: quantities, prices and GST are checked separately, so do not raise them "
    "as deviations. Do not invent requirements that are not in the spec."
)

RECOMMEND_SYSTEM = (
    "You are the founder's-office analyst preparing an award recommendation for a manufacturing project. You "
    "are given a fully computed techno-commercial analysis. Use ONLY the numbers provided - do not recompute or "
    "invent figures. Be direct: say which vendor(s) to award, why, what to negotiate and what to clarify before "
    "issuing the PO. Amounts are INR, ex-GST."
)


@dataclass
class Docs:
    boq: tuple[bytes, str]
    spec: list[tuple[bytes, str]]
    quotes: dict[str, tuple[bytes, str]]   # vendor label -> (data, filename)


@dataclass
class Result:
    boq: Boq
    spec: Spec
    quotes: dict[str, Quote]
    compliance: dict[str, VendorCompliance]
    analysis: Analysis
    recommendation: Recommendation
    usage: Usage = field(default_factory=Usage)


def extract_boq(data: bytes, name: str, usage: Usage) -> Boq:
    return structured(label="BOQ extraction", system=EXTRACT_SYSTEM, schema=Boq, usage=usage, content=[
        *to_blocks(data, name),
        text_block("Extract every BOQ line item (number, description, unit, quantity). Skip headings and blank rows."),
    ])


def extract_spec(files: list[tuple[bytes, str]], boq: Boq, usage: Usage) -> Spec:
    blocks = [b for data, name in files for b in to_blocks(data, name)]
    return structured(label="Spec extraction", system=EXTRACT_SYSTEM, schema=Spec, usage=usage, effort="high", content=[
        *blocks,
        text_block(
            "BOQ items for reference:\n" + "\n".join(f"{i.ref}: {i.description}" for i in boq.items) +
            "\n\nList every technical requirement, one parameter per entry, tagged with the BOQ item it applies to "
            "(include approved makes as a parameter). Requirements written into the BOQ description itself "
            "(ratings, sizes, quantities of conductors) count too. Then list the commercial conditions."),
    ])


def extract_quote(label: str, data: bytes, name: str, boq: Boq, usage: Usage) -> Quote:
    return structured(label=f"Quote extraction ({label})", system=EXTRACT_SYSTEM, schema=Quote, usage=usage, content=[
        *to_blocks(data, name),
        text_block(
            "Buyer's BOQ:\n" + "\n".join(f"{i.ref}: {i.description} | {i.qty:g} {i.unit}" for i in boq.items) +
            "\n\nExtract this vendor quotation. Map each quoted line to the BOQ item it offers (use the vendor's "
            "BOQ reference if printed, otherwise match on description). Copy qty, rate and amount exactly as "
            "printed. advance_pct = % payable with the order; pre_dispatch_pct = % payable before dispatch "
            "(e.g. against proforma); 0 when none."),
    ])


def check_compliance(label: str, spec: Spec, boq: Boq, quote: Quote, usage: Usage) -> VendorCompliance:
    payload = {
        "boq": [i.model_dump() for i in boq.items],
        "specification": spec.model_dump(),
        "vendor_offer": {
            "vendor": quote.vendor_name,
            "lines": [ln.model_dump(include={"boq_ref", "quoted_description", "make", "qty", "unit"}) for ln in quote.lines],
            "terms": quote.terms.model_dump(),
            "vendor_listed_deviations": quote.vendor_listed_deviations,
        },
    }
    return structured(label=f"Compliance ({label})", system=COMPLIANCE_SYSTEM, schema=VendorCompliance, usage=usage,
                      effort="high", content=[text_block(
                          json.dumps(payload, indent=1) +
                          "\n\nReturn one entry per BOQ item (status not_quoted if the vendor did not offer it) and one "
                          "commercial check per commercial requirement.")])


def recommend(analysis: Analysis, quotes: dict[str, Quote], usage: Usage) -> Recommendation:
    a = analysis
    brief = {
        "vendors": {k: q.vendor_name for k, q in quotes.items()},
        "vendor_summaries": {k: vars(v) for k, v in a.summaries.items()},
        "best_single_vendor": a.best_single, "best_single_total": a.best_single_total,
        "split_award": a.split_award, "split_total": a.split_total, "split_saving_vs_best_single": a.split_saving,
        "negotiation_targets_for_best_single": a.negotiation_targets,
        "negotiation_potential": a.negotiation_potential,
        "issues": [vars(i) for i in a.issues],
        "settings": vars(a.settings),
        "item_matrix": {ref: {v: {"rate": c.rate, "status": c.status, "acceptable": c.acceptable,
                                  "deviation": c.deviation_text, "make": c.make}
                              for v, c in row.items()} for ref, row in a.matrix.items()},
    }
    return structured(label="Recommendation", system=RECOMMEND_SYSTEM, schema=Recommendation, usage=usage,
                      effort="high", content=[text_block(json.dumps(brief, indent=1, default=str))])


def run(docs: Docs, settings: Settings | None = None, progress: Callable[[str], None] = lambda _m: None,
        api_key: str | None = None) -> Result:
    usage = Usage(api_key=api_key)
    progress("Reading BOQ")
    boq = extract_boq(*docs.boq, usage)
    progress(f"BOQ: {len(boq.items)} items. Reading specification and {len(docs.quotes)} quotes in parallel")
    with ThreadPoolExecutor(max_workers=6) as ex:
        f_spec = ex.submit(extract_spec, docs.spec, boq, usage)
        f_quotes = {k: ex.submit(extract_quote, k, d, n, boq, usage) for k, (d, n) in docs.quotes.items()}
        spec = f_spec.result()
        quotes = {k: f.result() for k, f in f_quotes.items()}
    progress("Checking each bid against the specification")
    with ThreadPoolExecutor(max_workers=6) as ex:
        f_comp = {k: ex.submit(check_compliance, k, spec, boq, q, usage) for k, q in quotes.items()}
        compliance = {k: f.result() for k, f in f_comp.items()}
    progress("Computing comparison, discrepancies and savings")
    analysis = analyse(boq, quotes, compliance, settings)
    progress("Writing recommendation")
    rec = recommend(analysis, quotes, usage)
    return Result(boq, spec, quotes, compliance, analysis, rec, usage)
