"""Structured shapes Claude fills in for Task 1 (techno-commercial evaluation)."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


# ------------------------------------------------------------------ extraction
class BoqItem(BaseModel):
    ref: str = Field(description="BOQ item number exactly as printed, e.g. '1' or '2.3'")
    description: str
    unit: str
    qty: float


class Boq(BaseModel):
    project_name: Optional[str]
    items: list[BoqItem]


class SpecRequirement(BaseModel):
    boq_ref: str = Field(description="BOQ item this requirement applies to")
    parameter: str = Field(description="Short name, e.g. 'Winding material', 'Short-time rating', 'Approved makes'")
    required_value: str = Field(description="The requirement as stated, e.g. 'Copper', '25 kA for 3 s'")
    mandatory: bool


class CommercialRequirement(BaseModel):
    topic: Literal["payment", "delivery", "warranty", "validity", "freight", "taxes", "other"]
    requirement: str


class Spec(BaseModel):
    item_requirements: list[SpecRequirement]
    commercial_requirements: list[CommercialRequirement]


class QuoteLine(BaseModel):
    boq_ref: Optional[str] = Field(description="Matching BOQ item number, or null if the line matches no BOQ item")
    quoted_description: str
    make: Optional[str]
    qty: float
    unit: Optional[str]
    unit_rate: float = Field(description="Rate per unit, ex-GST, in INR")
    amount_printed: float = Field(description="Line amount exactly as printed on the quote, even if it looks wrong")
    gst_pct: Optional[float] = Field(description="GST % stated for this line, or null if not stated")


class CommercialTerms(BaseModel):
    freight_text: str
    freight_included: Optional[bool]
    payment_text: str
    advance_pct: Optional[float] = Field(description="% of value payable with the order / as advance")
    pre_dispatch_pct: Optional[float] = Field(description="% payable after manufacture but before dispatch (e.g. against proforma)")
    delivery_weeks: Optional[float]
    warranty_text: str
    warranty_months: Optional[float] = Field(
        description="Warranty in months counted from supply/dispatch. If the vendor states both a from-supply and a "
                    "from-commissioning period (e.g. '18 months from supply or 12 months from commissioning'), use the "
                    "from-supply figure (18). Use the from-commissioning figure only if that is all that is stated.")
    validity_days: Optional[float]


class Quote(BaseModel):
    vendor_name: str
    quote_no: Optional[str]
    quote_date: Optional[str]
    gstin: Optional[str]
    lines: list[QuoteLine]
    stated_subtotal: Optional[float] = Field(description="Ex-GST subtotal exactly as printed")
    stated_grand_total: Optional[float]
    terms: CommercialTerms
    vendor_listed_deviations: list[str] = Field(description="Deviations the vendor explicitly declared; empty if none")


# ------------------------------------------------------------------ compliance
class Deviation(BaseModel):
    parameter: str
    required: str
    offered: str
    severity: Literal["critical", "major", "minor"] = Field(
        description="critical = fails a mandatory safety/performance rating; major = materially different "
                    "product or capacity; minor = documentation/make/cosmetic")


class ItemCompliance(BaseModel):
    boq_ref: str
    status: Literal["compliant", "deviation", "unclear", "not_quoted"]
    deviations: list[Deviation]
    note: str = Field(description="One sentence; quote the offer text that supports the verdict")


class CommercialCheck(BaseModel):
    topic: Literal["payment", "delivery", "warranty", "validity", "freight", "taxes", "other"]
    required: str
    offered: str
    status: Literal["meets", "deviation", "unclear"]


class VendorCompliance(BaseModel):
    items: list[ItemCompliance]
    commercial: list[CommercialCheck]


# ------------------------------------------------------------------ recommendation
class VendorRanking(BaseModel):
    vendor: str
    rank: int
    rationale: str


class NegotiationPoint(BaseModel):
    vendor: str
    boq_ref: Optional[str]
    point: str
    target: str = Field(description="Concrete target, e.g. 'Rs 1,040/m (L1 compliant rate)'")


class Clarification(BaseModel):
    vendor: str
    question: str


class Recommendation(BaseModel):
    executive_summary: str = Field(description="4-6 sentences for the founder: what was evaluated, the answer, the money")
    recommended_strategy: str = Field(description="Award decision: single vendor or split, with the reasoning")
    ranking: list[VendorRanking]
    negotiation_points: list[NegotiationPoint]
    clarifications: list[Clarification]
    risks: list[str]
