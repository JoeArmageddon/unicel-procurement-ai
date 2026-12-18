"""Task 2 pipeline: PO + GRN + invoices -> 3-way match -> exception notes and vendor emails."""
from __future__ import annotations

import io
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from ..files import to_blocks
from ..llm import Usage, structured, text_block
from .match import BatchResult, MatchSettings, match
from .schemas import APNarrative, GrnRegister, Invoice, PurchaseOrder

EXTRACT_SYSTEM = (
    "You are an accounts-payable assistant at an Indian manufacturing company. Transcribe documents into "
    "structured data exactly as printed - never fix arithmetic, rates or quantities. Indian digit grouping "
    "(12,34,567.00) means 1234567.00. Return null for anything not stated."
)

NARRATIVE_SYSTEM = (
    "You are the finance controller's assistant. You receive the computed result of a 3-way match (PO, goods "
    "receipt, invoice). Use only the figures given. Write crisp notes for the AP clerk and, for every invoice "
    "that is held or rejected, a courteous but firm email to the vendor that cites the invoice number, the PO, "
    "the exact discrepancy and the corrected amount or the document needed (credit note, revised invoice, PO "
    "amendment). Sign emails as 'Accounts Payable, Unicel Greens Pvt. Ltd.'"
)


@dataclass
class APResult:
    po: PurchaseOrder
    grn: GrnRegister
    invoices: list[Invoice]
    batch: BatchResult
    narrative: APNarrative
    usage: Usage = field(default_factory=Usage)


def extract_po(data: bytes, name: str, usage: Usage) -> PurchaseOrder:
    return structured(label="PO extraction", system=EXTRACT_SYSTEM, schema=PurchaseOrder, usage=usage,
                      content=[*to_blocks(data, name), text_block("Extract this purchase order.")])


def extract_grn(data: bytes, name: str, po: PurchaseOrder, usage: Usage) -> GrnRegister:
    return structured(label="GRN extraction", system=EXTRACT_SYSTEM, schema=GrnRegister, usage=usage, content=[
        *to_blocks(data, name),
        text_block("PO lines: " + "; ".join(f"{l.line} = {l.item_code or ''} {l.description}" for l in po.lines) +
                   "\n\nExtract every goods-receipt line, one entry per GRN per PO line, using the PO line numbers.")])


def extract_invoice(data: bytes, name: str, po: PurchaseOrder, usage: Usage) -> Invoice:
    return structured(label=f"Invoice extraction ({name})", system=EXTRACT_SYSTEM, schema=Invoice, usage=usage, content=[
        *to_blocks(data, name),
        text_block("PO lines: " + "; ".join(f"{l.line} = {l.item_code or ''} {l.description}" for l in po.lines) +
                   "\n\nExtract this vendor invoice and map each line to the PO line it bills.")])


def narrate(batch: BatchResult, usage: Usage) -> APNarrative:
    return structured(label="Exception notes", system=NARRATIVE_SYSTEM, schema=APNarrative, usage=usage, effort="high",
                      content=[text_block(json.dumps(batch.to_dict(), indent=1, default=str))])


def run(po_file: tuple[bytes, str], grn_file: tuple[bytes, str], invoice_files: list[tuple[bytes, str]],
        settings: MatchSettings | None = None, progress: Callable[[str], None] = lambda _m: None,
        api_key: str | None = None) -> APResult:
    usage = Usage(api_key=api_key)
    progress("Reading purchase order")
    po = extract_po(*po_file, usage)
    progress(f"Reading goods receipts and {len(invoice_files)} invoices in parallel")
    with ThreadPoolExecutor(max_workers=6) as ex:
        f_grn = ex.submit(extract_grn, *grn_file, po, usage)
        f_inv = [ex.submit(extract_invoice, d, n, po, usage) for d, n in invoice_files]
        grn = f_grn.result()
        invoices = [f.result() for f in f_inv]
    progress("Matching invoices against PO and receipts")
    batch = match(po, grn, invoices, settings)
    progress("Writing exception notes and vendor emails")
    narrative = narrate(batch, usage)
    return APResult(po, grn, invoices, batch, narrative, usage)


def to_excel(r: APResult) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Decisions"
    notes = {n.invoice_no: n for n in r.narrative.invoices}
    ws.append(["Invoice", "Date", "Decision", "Billed (ex-GST)", "Payable (ex-GST)", "Blocked (ex-GST)", "Exceptions", "Note"])
    colors = {"APPROVE": "D9EAD3", "HOLD": "FCE5CD", "REJECT": "F4CCCC"}
    for i in r.batch.invoices:
        ws.append([i.invoice_no, i.invoice_date, i.decision, i.billed_taxable, i.payable_taxable, i.blocked_taxable,
                   "\n".join(e.message for e in i.exceptions), notes.get(i.invoice_no).explanation if i.invoice_no in notes else ""])
        ws.cell(ws.max_row, 3).fill = PatternFill("solid", fgColor=colors[i.decision])
    t = r.batch.totals
    ws.append([])
    ws.append(["Total", "", "", t["billed"], t["payable"], t["blocked"]])
    for c in ws[1]:
        c.font = Font(bold=True)
    for col, w in zip("ABCDEFGH", [18, 11, 10, 15, 15, 15, 70, 70]):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if isinstance(c.value, float):
                c.number_format = "#,##0.00"
    ws2 = wb.create_sheet("Vendor emails")
    ws2.append(["Invoice", "Subject", "Body"])
    for n in r.narrative.invoices:
        if n.vendor_email_body:
            ws2.append([n.invoice_no, n.vendor_email_subject, n.vendor_email_body])
    ws2.column_dimensions["A"].width, ws2.column_dimensions["B"].width, ws2.column_dimensions["C"].width = 18, 50, 110
    for row in ws2.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws3 = wb.create_sheet("PO line status")
    ws3.append(["PO line", "Description", "PO qty", "Accepted at stores", "Billed (valid invoices)", "Open qty"])
    for s in r.batch.po_line_status:
        ws3.append([s["po_line"], s["description"], s["po_qty"], s["accepted"], s["billed_valid"], s["open_qty"]])
    ws3.column_dimensions["B"].width = 50
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
