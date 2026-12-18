"""Generate the representative sample documents into samples/.

Run:  python scripts/make_samples.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

sys.path.insert(0, str(Path(__file__).parent))
from sample_data import AP, BOQ, PROJECT, SPEC_COMMERCIAL, SPEC_ITEMS, VENDORS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
T1 = ROOT / "samples" / "task1_quotes"
T2 = ROOT / "samples" / "task2_invoices"
NL = {"new_x": XPos.LMARGIN, "new_y": YPos.NEXT}


def inr(x: float) -> str:
    """Indian digit grouping: 12,34,567.00"""
    neg = x < 0
    s = f"{abs(x):.2f}"
    whole, frac = s.split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return ("-" if neg else "") + whole + "." + frac


class Doc(FPDF):
    def __init__(self, company: str, sub: str, footer: str = "SAMPLE DOCUMENT - fictitious, prepared for assignment evaluation"):
        super().__init__(format="A4")
        self.company, self.sub, self.footer_text = company, sub, footer
        self.set_auto_page_break(True, margin=18)
        self.set_margins(14, 14, 14)
        self.add_page()

    def header(self):
        self.set_font("Helvetica", "B", 15)
        self.cell(0, 8, self.company, **NL)
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(90, 90, 90)
        self.multi_cell(0, 4.2, self.sub, **NL)
        self.set_text_color(0, 0, 0)
        self.set_draw_color(40, 90, 60)
        self.set_line_width(0.6)
        self.line(14, self.get_y() + 1.5, 196, self.get_y() + 1.5)
        self.ln(5)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 7.5)
        self.set_text_color(130, 130, 130)
        self.cell(0, 5, f"{self.footer_text}   |   Page {self.page_no()}", align="C")
        self.set_text_color(0, 0, 0)

    def doc_title(self, text: str):
        self.set_font("Helvetica", "B", 12)
        self.cell(0, 8, text, align="C", **NL)
        self.ln(1)

    def kv(self, pairs: list[tuple[str, str]], col=38):
        for k, v in pairs:
            self.set_font("Helvetica", "B", 9)
            self.cell(col, 5, k)
            self.set_font("Helvetica", "", 9)
            self.multi_cell(0, 5, v, **NL)
        self.ln(2)

    def table(self, headers, rows, widths, aligns=None, font=8):
        aligns = aligns or ["L"] * len(headers)
        self.set_font("Helvetica", "B", font)
        self.set_fill_color(225, 236, 228)
        for h, w in zip(headers, widths):
            self.cell(w, 7, h, border=1, align="C", fill=True)
        self.ln()
        self.set_font("Helvetica", "", font)
        lh = 4.2
        for row in rows:
            # measure the tallest cell
            heights = []
            for txt, w in zip(row, widths):
                lines = self.multi_cell(w, lh, str(txt), dry_run=True, output="LINES")
                heights.append(len(lines) * lh + 1.6)
            h = max(heights)
            if self.get_y() + h > self.page_break_trigger:
                self.add_page()
            x0, y0 = self.get_x(), self.get_y()
            for txt, w, a in zip(row, widths, aligns):
                x, y = self.get_x(), self.get_y()
                self.rect(x, y, w, h)
                self.set_xy(x, y + 0.8)
                self.multi_cell(w, lh, str(txt), align=a)
                self.set_xy(x + w, y)
            self.set_xy(x0, y0 + h)
        self.ln(2)

    def para(self, text: str, size=9, bold=False):
        self.set_font("Helvetica", "B" if bold else "", size)
        self.multi_cell(0, 4.8, text, **NL)


# ---------------------------------------------------------------- Task 1
def make_boq():
    wb = Workbook()
    ws = wb.active
    ws.title = "BOQ"
    ws["A1"] = f"{PROJECT['buyer']} - {PROJECT['name']}"
    ws["A1"].font = Font(bold=True, size=12)
    ws["A2"] = f"Bill of Quantities  |  RFQ {PROJECT['rfq_no']} dated {PROJECT['rfq_date']}  |  SAMPLE - fictitious"
    hdr = ["Item No", "Description", "Unit", "Qty", "Unit Rate (INR)", "Amount (INR)", "Make offered", "Remarks"]
    ws.append([])
    ws.append(hdr)
    for c in ws[4]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="E1ECE4")
    for ref, desc, unit, qty in BOQ:
        ws.append([ref, desc, unit, qty, None, None, None, None])
    for col, w in zip("ABCDEFGH", [8, 70, 7, 8, 15, 15, 18, 20]):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=5):
        row[1].alignment = Alignment(wrap_text=True)
    wb.save(T1 / "BOQ_Plant2_Electrical.xlsx")


def make_spec():
    d = Doc(PROJECT["buyer"], f"Technical Specification  |  {PROJECT['name']}  |  RFQ {PROJECT['rfq_no']}")
    d.doc_title("TECHNICAL & COMMERCIAL SPECIFICATION")
    d.para("1. Scope", bold=True)
    d.para("Supply, installation, testing and commissioning of the electrical package listed in the BOQ for the new "
           "production line at Plant 2. Bidders shall quote against every BOQ item. Deviations from this specification "
           "must be listed explicitly in the bid; unlisted deviations may lead to rejection.")
    d.ln(2)
    d.para("2. Item-wise technical requirements", bold=True)
    boq = {r: desc for r, desc, *_ in BOQ}
    for ref, reqs in SPEC_ITEMS.items():
        d.para(f"Item {ref}: {boq[ref]}", size=9, bold=True)
        for r in reqs:
            d.para(f"   - {r}")
        d.ln(1)
    d.para("3. Commercial conditions", bold=True)
    for r in SPEC_COMMERCIAL:
        d.para(f"   - {r}")
    d.ln(2)
    d.para("4. Evaluation", bold=True)
    d.para("Bids will be evaluated on technical compliance first; technically acceptable bids will be compared on "
           "total landed cost (ex-GST, as GST input credit is available), delivery and payment terms.")
    d.output(str(T1 / "Technical_Specification.pdf"))


def make_quote(key: str, v: dict):
    d = Doc(v["name"], f"GSTIN {v['gstin']}  |  Plot 14, Industrial Area (sample address)  |  sales@example.com")
    d.doc_title("QUOTATION")
    d.kv([("Quotation No:", v["quote_no"]), ("Date:", v["date"]),
          ("To:", f"{PROJECT['buyer']}, Purchase Dept."),
          ("Ref:", f"Your RFQ {PROJECT['rfq_no']} dated {PROJECT['rfq_date']} - {PROJECT['name']}")])
    rows = []
    for ref, desc, make, qty, rate, amt, gst in v["lines"]:
        rows.append([ref, desc, make, f"{qty:g}", inr(rate), inr(amt), f"{gst}%"])
    d.table(["BOQ", "Description", "Make", "Qty", "Rate", "Amount", "GST"],
            rows, [11, 70, 27, 13, 22, 26, 13], ["C", "L", "L", "R", "R", "R", "C"])
    sub = v["stated_subtotal"]
    gst_amt = sum(l[5] * l[6] / 100 for l in v["lines"])
    d.set_font("Helvetica", "B", 9)
    for label, val in [("Sub-total (ex-GST)", inr(sub)), ("GST", inr(gst_amt)), ("Grand total", inr(sub + gst_amt))]:
        d.cell(156, 6, label, align="R")
        d.cell(26, 6, val, border=1, align="R", **NL)
    d.ln(4)
    d.para("Commercial terms", bold=True)
    d.kv([("Freight:", v["freight"]), ("Payment:", v["payment"]),
          ("Delivery:", f"{v['delivery_weeks']} weeks from date of PO"),
          ("Warranty:", v["warranty"]), ("Validity:", f"{v['validity_days']} days from date of quotation"),
          ("Taxes:", "GST extra as indicated against each item")], col=24)
    d.para("We trust our offer is in line with your requirement. For " + v["name"])
    d.ln(6)
    d.para("Authorised Signatory")
    d.output(str(T1 / v["file"]))


# ---------------------------------------------------------------- Task 2
def make_po():
    po, ven = AP["po"], AP["vendor"]
    d = Doc(PROJECT["buyer"], "Purchase Department  |  Udyog Vihar, Gurugram (sample)  |  GSTIN 06AAACU0000X1Z0 (sample)")
    d.doc_title("PURCHASE ORDER")
    d.kv([("PO No:", po["po_no"]), ("PO Date:", po["date"]),
          ("Vendor:", f"{ven['name']}  (GSTIN {ven['gstin']})"),
          ("Payment terms:", po["payment_terms"]), ("Delivery:", "Plant 2 stores, Gurugram")])
    rows = [[ln, code, desc, f"{q:g}", u, inr(r), inr(q * r)] for ln, code, desc, q, u, r in po["lines"]]
    d.table(["Line", "Item code", "Description", "Qty", "Unit", "Rate", "Amount"], rows,
            [12, 30, 66, 16, 12, 22, 24], ["C", "L", "L", "R", "C", "R", "R"])
    sub = sum(q * r for *_, q, _u, r in po["lines"])
    d.set_font("Helvetica", "B", 9)
    for label, val in [("Total (ex-GST)", sub), (f"GST @ {po['gst_pct']}%", sub * po["gst_pct"] / 100),
                       ("PO value", sub * (1 + po["gst_pct"] / 100))]:
        d.cell(158, 6, label, align="R")
        d.cell(24, 6, inr(val), border=1, align="R", **NL)
    d.ln(3)
    d.para("Price tolerance: invoices must be at PO rates. Quantity billed must not exceed quantity accepted at stores.")
    d.output(str(T2 / "PO_UG-PO-2026-0912.pdf"))


def make_grn():
    po_lines = {ln: (code, desc, u) for ln, code, desc, _q, u, _r in AP["po"]["lines"]}
    wb = Workbook()
    ws = wb.active
    ws.title = "GRN register"
    ws.append([f"{PROJECT['buyer']} - Plant 2 Stores - Goods Receipt register (SAMPLE - fictitious)"])
    ws["A1"].font = Font(bold=True)
    ws.append([])
    ws.append(["GRN No", "GRN Date", "PO No", "Vendor invoice / DC ref", "PO line", "Item code",
               "Description", "Unit", "Qty received", "Qty accepted", "Qty rejected", "Remarks"])
    for c in ws[3]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="E1ECE4")
    for g in AP["grns"]:
        for ln, rec, acc in g["lines"]:
            code, desc, u = po_lines[ln]
            remark = "" if rec == acc else "Damaged drum end - 20 m cut and rejected"
            ws.append([g["grn_no"], g["date"], AP["po"]["po_no"], g["invoice_ref"], ln, code, desc, u,
                       rec, acc, rec - acc, remark])
    for col, w in zip("ABCDEFGHIJKL", [13, 11, 17, 20, 8, 16, 44, 6, 12, 12, 12, 34]):
        ws.column_dimensions[col].width = w
    wb.save(T2 / "GRN_Register_Plant2.xlsx")


def make_invoice(inv: dict):
    ven, po = AP["vendor"], AP["po"]
    codes = {ln: code for ln, code, *_ in po["lines"]}
    d = Doc(ven["name"], f"GSTIN {ven['gstin']}  |  Cable Park, Sonipat (sample address)  |  accounts@example.com")
    d.doc_title("TAX INVOICE")
    d.kv([("Invoice No:", inv["inv_no"]), ("Invoice Date:", inv["date"]),
          ("Bill to:", f"{PROJECT['buyer']}, Plant 2, Gurugram"),
          ("Your PO:", inv["po_ref"]), ("Place of supply:", "Haryana (06)")], col=30)
    rows = [[ln, codes[ln], desc, f"{q:g}", "m", inr(r), inr(q * r)] for ln, desc, q, r in inv["lines"]]
    d.table(["PO line", "Item code", "Description", "Qty", "Unit", "Rate", "Taxable value"], rows,
            [15, 30, 63, 16, 12, 22, 24], ["C", "L", "L", "R", "C", "R", "R"])
    sub = sum(q * r for _ln, _d, q, r in inv["lines"])
    d.set_font("Helvetica", "B", 9)
    for label, val in [("Taxable value", sub), ("CGST @ 9%", sub * 0.09), ("SGST @ 9%", sub * 0.09),
                       ("Invoice total", sub * 1.18)]:
        d.cell(158, 6, label, align="R")
        d.cell(24, 6, inr(val), border=1, align="R", **NL)
    d.ln(3)
    d.para("Bank: Sample Bank, A/c 000000000000, IFSC SMPL0000000 (fictitious). Payment due as per PO terms.")
    d.output(str(T2 / inv["file"]))


def main():
    T1.mkdir(parents=True, exist_ok=True)
    T2.mkdir(parents=True, exist_ok=True)
    make_boq()
    make_spec()
    for k, v in VENDORS.items():
        make_quote(k, v)
    make_po()
    make_grn()
    for inv in AP["invoices"]:
        make_invoice(inv)
    for p in sorted((ROOT / "samples").rglob("*.*")):
        print(p.relative_to(ROOT), p.stat().st_size)


if __name__ == "__main__":
    main()
