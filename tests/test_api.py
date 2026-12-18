"""API tests using saved runs built from ground truth (no Claude calls)."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import server
from core.ap.match import match
from core.ap.pipeline import APResult
from core.ap.schemas import APNarrative, InvoiceNote
from core.persist import save_ap, save_quotes
from tests import fixtures as fx


@pytest.fixture()
def client(tmp_path, monkeypatch):
    save_quotes(fx.result(), tmp_path / "task1_run.json")
    p, g, i = fx.ap_docs()
    b = match(p, g, i)
    n = APNarrative(summary="s", invoices=[InvoiceNote(invoice_no=x.invoice_no, explanation="e",
                                                       vendor_email_subject=None, vendor_email_body=None)
                                           for x in b.invoices], process_insights=[])
    save_ap(APResult(p, g, i, b, n), tmp_path / "task2_run.json")
    monkeypatch.setattr(server, "OUTPUTS", tmp_path)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return TestClient(server.app)


def test_config_and_frontend(client):
    c = client.get("/api/config").json()
    assert c["saved"] == {"quotes": True, "invoices": True} and not c["server_key"]
    assert "Procurement" in client.get("/").text


def test_saved_quotes_view_and_recompute(client):
    rid = client.post("/api/saved/quotes").json()["run_id"]
    v = client.get(f"/api/runs/{rid}").json()
    assert v["best_single"] == "C" and len(v["matrix"]) == 10
    # loosening the warranty rule makes A eligible; recomputed without any AI call
    v2 = client.get(f"/api/runs/{rid}", params={"settings": json.dumps({"min_warranty_months": 6, "required_delivery_weeks": 20})}).json()
    assert any(s["commercially_eligible"] for s in v2["summaries"] if s["vendor"] == "B")


def test_reports_download(client):
    rid = client.post("/api/saved/quotes").json()["run_id"]
    assert client.get(f"/api/runs/{rid}/report.xlsx").content[:2] == b"PK"
    assert "<html" in client.get(f"/api/runs/{rid}/report.html").text
    rid2 = client.post("/api/saved/invoices").json()["run_id"]
    assert client.get(f"/api/runs/{rid2}/report.xlsx").content[:2] == b"PK"


def test_saved_invoices_view(client):
    rid = client.post("/api/saved/invoices").json()["run_id"]
    t = client.get(f"/api/runs/{rid}").json()["batch"]["totals"]
    assert (t["approve"], t["hold"], t["reject"]) == (1, 1, 1)


def test_live_run_requires_key(client):
    r = client.post("/api/quotes/run", data={"use_samples": "true"})
    assert r.status_code == 400 and "API key" in r.json()["detail"]
