"""Structured shapes for Task 2 (accounts-payable 3-way match)."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class POLine(BaseModel):
    line: str = Field(description="PO line number as printed, e.g. '10'")
    item_code: Optional[str]
    description: str
    qty: float
    unit: Optional[str]
    rate: float


class PurchaseOrder(BaseModel):
    po_no: str
    po_date: Optional[str]
    vendor_name: str
    vendor_gstin: Optional[str]
    gst_pct: Optional[float]
    payment_terms: Optional[str]
    lines: list[POLine]


class GrnLine(BaseModel):
    grn_no: str
    grn_date: Optional[str]
    po_no: Optional[str]
    invoice_ref: Optional[str] = Field(description="Vendor invoice / delivery challan number recorded at receipt")
    po_line: str
    qty_received: float
    qty_accepted: float
    remarks: Optional[str]


class GrnRegister(BaseModel):
    lines: list[GrnLine]


class InvoiceLine(BaseModel):
    po_line: Optional[str] = Field(description="PO line this invoice line bills; use the printed PO line, else match on description/item code")
    description: str
    qty: float
    rate: float
    taxable_value: float = Field(description="As printed")


class Invoice(BaseModel):
    invoice_no: str
    invoice_date: Optional[str]
    vendor_name: str
    vendor_gstin: Optional[str]
    po_ref: Optional[str]
    lines: list[InvoiceLine]
    taxable_total: Optional[float]
    tax_total: Optional[float]
    invoice_total: Optional[float]


class InvoiceNote(BaseModel):
    invoice_no: str
    explanation: str = Field(description="2-3 sentences for the AP clerk: what is wrong and what to do")
    vendor_email_subject: Optional[str] = Field(description="Null when the invoice is approved")
    vendor_email_body: Optional[str] = Field(description="Polite, specific email to the vendor; null when approved")


class APNarrative(BaseModel):
    summary: str = Field(description="3-4 sentences for the finance head: batch outcome and money protected")
    invoices: list[InvoiceNote]
    process_insights: list[str] = Field(description="Patterns worth fixing upstream (e.g. stores accepting over-PO quantities)")


Decision = Literal["APPROVE", "HOLD", "REJECT"]
