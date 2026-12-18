"""Save and reload runs as JSON so sample outputs can be shown without calling the API.

Only Claude's outputs are stored; the deterministic analysis is recomputed on load.
"""
from __future__ import annotations

import json
from pathlib import Path

from .ap.match import match
from .ap.pipeline import APResult
from .ap.schemas import APNarrative, GrnRegister, Invoice, PurchaseOrder
from .llm import Usage
from .quotes.analysis import analyse
from .quotes.pipeline import Result
from .quotes.schemas import Boq, Quote, Recommendation, Spec, VendorCompliance


def _usage(u: Usage) -> dict:
    return {"calls": u.calls, "input_tokens": u.input_tokens, "output_tokens": u.output_tokens, "log": u.log}


def save_quotes(r: Result, path: Path) -> None:
    path.write_text(json.dumps({
        "boq": r.boq.model_dump(), "spec": r.spec.model_dump(),
        "quotes": {k: q.model_dump() for k, q in r.quotes.items()},
        "compliance": {k: c.model_dump() for k, c in r.compliance.items()},
        "recommendation": r.recommendation.model_dump(), "usage": _usage(r.usage),
    }, indent=1))


def load_quotes(path: Path) -> Result:
    d = json.loads(path.read_text())
    boq = Boq.model_validate(d["boq"])
    quotes = {k: Quote.model_validate(v) for k, v in d["quotes"].items()}
    comp = {k: VendorCompliance.model_validate(v) for k, v in d["compliance"].items()}
    return Result(boq, Spec.model_validate(d["spec"]), quotes, comp, analyse(boq, quotes, comp),
                  Recommendation.model_validate(d["recommendation"]), Usage(**{k: v for k, v in d.get("usage", {}).items() if k != "api_key"}))


def save_ap(r: APResult, path: Path) -> None:
    path.write_text(json.dumps({
        "po": r.po.model_dump(), "grn": r.grn.model_dump(), "invoices": [i.model_dump() for i in r.invoices],
        "narrative": r.narrative.model_dump(), "usage": _usage(r.usage),
    }, indent=1))


def load_ap(path: Path) -> APResult:
    d = json.loads(path.read_text())
    po, grn = PurchaseOrder.model_validate(d["po"]), GrnRegister.model_validate(d["grn"])
    invs = [Invoice.model_validate(i) for i in d["invoices"]]
    return APResult(po, grn, invs, match(po, grn, invs), APNarrative.model_validate(d["narrative"]), Usage(**{k: v for k, v in d.get("usage", {}).items() if k != "api_key"}))
