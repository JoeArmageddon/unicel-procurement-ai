"""FastAPI backend: runs the pipelines as background jobs and serves the custom frontend.

Run locally:  uvicorn server:app --reload --port 8000
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from dataclasses import asdict, fields
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from core.ap import pipeline as ap_pipeline
from core.ap.match import MatchSettings, match
from core.llm import MODEL, LLMError
from core.persist import load_ap, load_quotes, save_ap, save_quotes
from core.quotes import pipeline as q_pipeline
from core.quotes.analysis import Settings, analyse
from core.quotes.report import to_excel, to_html

ROOT = Path(__file__).resolve().parent
SAMPLES, OUTPUTS, STATIC = ROOT / "samples", ROOT / "sample_outputs", ROOT / "static"
ALLOW_SAVE = os.environ.get("ALLOW_SAVE", "1") == "1"


def _load_env_file() -> None:
    """Minimal .env support so a local key works without exporting it."""
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env_file()

SAMPLE_SET = {
    "quotes": {"boq": "task1_quotes/BOQ_Plant2_Electrical.xlsx", "spec": ["task1_quotes/Technical_Specification.pdf"],
               "quotes": ["task1_quotes/Quote_A_Voltaris.pdf", "task1_quotes/Quote_B_Shreeji.pdf",
                          "task1_quotes/Quote_C_Northgrid.pdf"]},
    "invoices": {"po": "task2_invoices/PO_UG-PO-2026-0912.pdf", "grn": "task2_invoices/GRN_Register_Plant2.xlsx",
                 "invoices": ["task2_invoices/Invoice_KCL_1042.pdf", "task2_invoices/Invoice_KCL_1107.pdf",
                              "task2_invoices/Invoice_KCL_1042-R.pdf"]},
}

app = FastAPI(title="Unicel Greens - AI Officer assignment")
JOBS: dict[str, dict] = {}
RUNS: dict[str, tuple[str, object]] = {}   # run_id -> (kind, Result | APResult)
LOCK = threading.Lock()


# ---------------------------------------------------------------- helpers
def _sample(path: str) -> tuple[bytes, str]:
    p = SAMPLES / path
    return p.read_bytes(), p.name


async def _read(f: UploadFile) -> tuple[bytes, str]:
    return await f.read(), f.filename or "upload"


def _settings(cls, raw: Optional[str]):
    if not raw:
        return cls()
    try:
        d = json.loads(raw)
    except json.JSONDecodeError:
        raise HTTPException(400, "settings must be JSON")
    allowed = {f.name for f in fields(cls)}
    return cls(**{k: float(v) for k, v in d.items() if k in allowed and v is not None})


def _usage(u) -> dict:
    return {"calls": u.calls, "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
            "cost_usd": round(u.cost_usd, 3), "log": u.log}


def _start_job(kind: str, work) -> str:
    job_id = uuid.uuid4().hex[:12]
    job = {"id": job_id, "kind": kind, "status": "running", "steps": [], "error": None, "run_id": None,
           "started": time.time()}
    JOBS[job_id] = job

    def progress(msg: str) -> None:
        job["steps"].append({"t": round(time.time() - job["started"], 1), "msg": msg})

    def target() -> None:
        try:
            result = work(progress)
            with LOCK:
                RUNS[job_id] = (kind, result)
            job["run_id"], job["status"] = job_id, "done"
            progress("Done")
        except LLMError as e:
            job["status"], job["error"] = "error", str(e)
        except Exception as e:  # surface anything unexpected to the UI rather than hanging
            job["status"], job["error"] = "error", f"{type(e).__name__}: {e}"

    threading.Thread(target=target, daemon=True).start()
    return job_id


def _get_run(run_id: str) -> tuple[str, object]:
    if run_id not in RUNS:
        raise HTTPException(404, "Run not found (the server may have restarted - run again or open the saved run)")
    return RUNS[run_id]


# ---------------------------------------------------------------- views (JSON for the frontend)
def quotes_view(run_id: str, r, s: Settings) -> dict:
    a = analyse(r.boq, r.quotes, r.compliance, s)
    names = {k: q.vendor_name for k, q in r.quotes.items()}
    return {
        "run_id": run_id, "kind": "quotes", "project": r.boq.project_name,
        "vendors": [{"key": k, "name": q.vendor_name, "quote_no": q.quote_no, "date": q.quote_date, "gstin": q.gstin,
                     "terms": q.terms.model_dump()} for k, q in r.quotes.items()],
        "boq": a.boq,
        "summaries": [{**asdict(sm), "name": names[v]} for v, sm in sorted(a.summaries.items(), key=lambda kv: kv[1].rank)],
        "matrix": [{**item, "cells": {v: asdict(a.matrix[item["ref"]][v]) for v in a.vendors}} for item in a.boq],
        "issues": [{**asdict(i), "vendor_name": names[i.vendor]} for i in a.issues],
        "best_single": a.best_single, "best_single_total": a.best_single_total,
        "split": {"award": [{"ref": ref, "vendor": v, "amount": a.matrix[ref][v].amount_at_boq_qty}
                            for ref, v in a.split_award.items()],
                  "total": a.split_total, "saving": a.split_saving},
        "negotiation": {"targets": a.negotiation_targets, "potential": a.negotiation_potential},
        "compliance": {k: c.model_dump() for k, c in r.compliance.items()},
        "spec": r.spec.model_dump(),
        "recommendation": r.recommendation.model_dump(),
        "settings": asdict(s), "usage": _usage(r.usage), "model": MODEL,
    }


def invoices_view(run_id: str, r, s: MatchSettings) -> dict:
    b = match(r.po, r.grn, r.invoices, s)
    return {
        "run_id": run_id, "kind": "invoices",
        "po": r.po.model_dump(), "grn": r.grn.model_dump(), "batch": b.to_dict(),
        "narrative": r.narrative.model_dump(), "settings": asdict(s), "usage": _usage(r.usage), "model": MODEL,
    }


# ---------------------------------------------------------------- API
@app.get("/api/config")
def config():
    return {"model": MODEL, "server_key": bool(os.environ.get("ANTHROPIC_API_KEY")), "allow_save": ALLOW_SAVE,
            "saved": {"quotes": (OUTPUTS / "task1_run.json").exists(), "invoices": (OUTPUTS / "task2_run.json").exists()},
            "samples": SAMPLE_SET, "defaults": {"quotes": asdict(Settings()), "invoices": asdict(MatchSettings())}}


@app.post("/api/quotes/run")
async def run_quotes(use_samples: bool = Form(False), settings: Optional[str] = Form(None),
                     boq: Optional[UploadFile] = File(None), spec: list[UploadFile] = File(default=[]),
                     quotes: list[UploadFile] = File(default=[]), x_api_key: Optional[str] = Header(None)):
    if not (x_api_key or os.environ.get("ANTHROPIC_API_KEY")):
        raise HTTPException(400, "No Claude API key configured. Add one in Settings or open the saved run.")
    s = _settings(Settings, settings)
    if use_samples:
        ss = SAMPLE_SET["quotes"]
        docs = q_pipeline.Docs(boq=_sample(ss["boq"]), spec=[_sample(p) for p in ss["spec"]],
                               quotes={chr(65 + i): _sample(p) for i, p in enumerate(ss["quotes"])})
    else:
        if not boq or not spec or len(quotes) < 2:
            raise HTTPException(400, "Upload a BOQ, at least one specification file and at least two quotations.")
        docs = q_pipeline.Docs(boq=await _read(boq), spec=[await _read(f) for f in spec],
                               quotes={chr(65 + i): await _read(f) for i, f in enumerate(quotes)})
    return {"job_id": _start_job("quotes", lambda p: q_pipeline.run(docs, s, progress=p, api_key=x_api_key))}


@app.post("/api/invoices/run")
async def run_invoices(use_samples: bool = Form(False), settings: Optional[str] = Form(None),
                       po: Optional[UploadFile] = File(None), grn: Optional[UploadFile] = File(None),
                       invoices: list[UploadFile] = File(default=[]), x_api_key: Optional[str] = Header(None)):
    if not (x_api_key or os.environ.get("ANTHROPIC_API_KEY")):
        raise HTTPException(400, "No Claude API key configured. Add one in Settings or open the saved run.")
    s = _settings(MatchSettings, settings)
    if use_samples:
        ss = SAMPLE_SET["invoices"]
        po_f, grn_f, inv_f = _sample(ss["po"]), _sample(ss["grn"]), [_sample(p) for p in ss["invoices"]]
    else:
        if not po or not grn or not invoices:
            raise HTTPException(400, "Upload a purchase order, a GRN register and at least one invoice.")
        po_f, grn_f, inv_f = await _read(po), await _read(grn), [await _read(f) for f in invoices]
    return {"job_id": _start_job("invoices", lambda p: ap_pipeline.run(po_f, grn_f, inv_f, s, progress=p, api_key=x_api_key))}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    if job_id not in JOBS:
        raise HTTPException(404, "Job not found")
    j = JOBS[job_id]
    return {k: j[k] for k in ("id", "kind", "status", "steps", "error", "run_id")} | {"elapsed": round(time.time() - j["started"], 1)}


@app.post("/api/saved/{kind}")
def open_saved(kind: str):
    path = OUTPUTS / ("task1_run.json" if kind == "quotes" else "task2_run.json")
    if kind not in ("quotes", "invoices") or not path.exists():
        raise HTTPException(404, "No saved run")
    run_id = f"saved-{kind}"
    with LOCK:
        RUNS[run_id] = (kind, load_quotes(path) if kind == "quotes" else load_ap(path))
    return {"run_id": run_id}


@app.get("/api/runs/{run_id}")
def get_run(run_id: str, settings: Optional[str] = None):
    kind, r = _get_run(run_id)
    if kind == "quotes":
        return quotes_view(run_id, r, _settings(Settings, settings))
    return invoices_view(run_id, r, _settings(MatchSettings, settings))


@app.get("/api/runs/{run_id}/report.{fmt}")
def report(run_id: str, fmt: str, settings: Optional[str] = None):
    kind, r = _get_run(run_id)
    if kind == "quotes":
        r.analysis = analyse(r.boq, r.quotes, r.compliance, _settings(Settings, settings))
        if fmt == "html":
            return HTMLResponse(to_html(r), headers={"Content-Disposition": 'attachment; filename="bid_evaluation.html"'})
        data, name = to_excel(r), "bid_evaluation.xlsx"
    else:
        if fmt != "xlsx":
            raise HTTPException(404, "Only xlsx for invoice runs")
        r.batch = match(r.po, r.grn, r.invoices, _settings(MatchSettings, settings))
        data, name = ap_pipeline.to_excel(r), "invoice_match.xlsx"
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.post("/api/runs/{run_id}/save")
def save_run(run_id: str):
    if not ALLOW_SAVE:
        raise HTTPException(403, "Saving is disabled on this deployment")
    kind, r = _get_run(run_id)
    OUTPUTS.mkdir(exist_ok=True)
    (save_quotes if kind == "quotes" else save_ap)(r, OUTPUTS / ("task1_run.json" if kind == "quotes" else "task2_run.json"))
    return {"saved": True}


# ---------------------------------------------------------------- static frontend
app.mount("/samples", StaticFiles(directory=SAMPLES), name="samples")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    return FileResponse(STATIC / "index.html")
