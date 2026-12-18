"""Ground truth for the representative sample documents.

Everything here is fictitious: vendors, makes, GSTINs, people and prices are invented
for the assignment. The same data drives the PDF/XLSX generator and the unit tests,
so the deliberately planted problems are listed next to the data that contains them.
"""

PROJECT = {
    "name": "Plant 2 - Electrical Package for New Production Line",
    "buyer": "Unicel Greens Pvt. Ltd. (sample project)",
    "rfq_no": "UG/P2/ELEC/RFQ-014",
    "rfq_date": "2026-11-20",
}

# ---------------------------------------------------------------- BOQ
BOQ = [
    # ref, description, unit, qty
    ("1", "1000 kVA, 11/0.433 kV oil-filled distribution transformer, ONAN, Dyn11", "No", 1),
    ("2", "11 kV indoor VCB panel, 630 A, 25 kA for 3 s, with numerical protection relay", "No", 1),
    ("3", "LT main PCC panel, 1600 A, 4-pole ACB incomer, 50 kA, form 3b", "No", 1),
    ("4", "Automatic power factor correction (APFC) panel, 400 kVAr, detuned 7%", "No", 1),
    ("5", "LT power cable, 3.5C x 300 sq mm, Al, XLPE, armoured, 1.1 kV", "m", 450),
    ("6", "HT power cable, 3C x 240 sq mm, Al, XLPE, armoured, 11 kV (E)", "m", 120),
    ("7", "LT control/power cable, 4C x 16 sq mm, Cu, XLPE, armoured, 1.1 kV", "m", 600),
    ("8", "Perforated GI cable tray, 300 mm wide, 2 mm thick, with accessories", "m", 250),
    ("9", "Maintenance-free chemical earthing electrode, 3 m, with pit and cover", "No", 12),
    ("10", "Installation, testing and commissioning of the above", "Lot", 1),
]

# ---------------------------------------------------------------- Technical spec
SPEC_ITEMS = {
    "1": [
        "Rating 1000 kVA, 11/0.433 kV, ONAN cooling, vector group Dyn11",
        "Winding material: electrolytic grade COPPER only",
        "Losses: Energy Efficiency Level 2 as per IS 1180 (Part 1)",
        "Off-circuit tap changer, +5% to -10% in steps of 2.5%",
        "Approved makes: Trivolt, Indus Transformers, Meghdoot Electricals",
    ],
    "2": [
        "Rated current 630 A, short-time rating 25 kA for 3 s",
        "Vacuum circuit breaker, draw-out type, with numerical relay (50/51, 50N/51N)",
        "Approved makes: Sarvak Switchgear, Northfield Controls",
    ],
    "3": [
        "Main busbar 1600 A, aluminium or copper, short-circuit withstand 50 kA for 1 s",
        "Incomer: 1600 A 4-pole ACB with microprocessor release",
        "Construction form 3b, IP54",
    ],
    "4": [
        "Total 400 kVAr in steps, with 7% detuned reactors",
        "Thyristor or contactor switching, with APFC relay",
    ],
    "5": ["Aluminium conductor, XLPE insulated, armoured, IS 7098 (Part 1)",
          "Approved makes: Kaveri Cables, Rathi Wires, Lumen Cables"],
    "6": ["11 kV (E) grade, XLPE, aluminium, armoured, IS 7098 (Part 2)",
          "Approved makes: Kaveri Cables, Rathi Wires, Lumen Cables"],
    "7": ["Copper conductor, XLPE, armoured, IS 7098 (Part 1)",
          "Approved makes: Kaveri Cables, Rathi Wires, Lumen Cables"],
    "8": ["Hot-dip galvanised, perforated, minimum 2 mm sheet thickness"],
    "9": ["Maintenance-free chemical earthing, copper-bonded electrode, 3 m, IS 3043"],
    "10": ["Includes laying, termination, testing as per IS, CEIG approval liaison"],
}

SPEC_COMMERCIAL = [
    "Prices to be quoted ex-works plus freight separately, GST extra at applicable rate (18% for all items in this package)",
    "Minimum warranty: 18 months from supply or 12 months from commissioning, whichever is earlier",
    "Delivery required within 12 weeks of purchase order",
    "Quotation validity minimum 30 days",
    "Payment terms preferred: maximum 20% advance against PBG, balance on delivery",
]

# ---------------------------------------------------------------- Vendor quotes
# line: ref, description as quoted, make, qty, unit_rate, amount_as_printed, gst_pct, technical note
VENDORS = {
    "A": {
        "name": "Voltaris Power Systems Pvt. Ltd.",
        "file": "Quote_A_Voltaris.pdf",
        "quote_no": "VPS/Q/2611/087",
        "date": "2026-11-26",
        "gstin": "06AAFCV1234K1Z9",
        "lines": [
            ("1", "1000 kVA 11/0.433 kV distribution transformer, ONAN, Dyn11, EEL-2, ALUMINIUM winding, OCTC +5 to -10%", "Trivolt", 1, 1385000, 1385000, 18),
            ("2", "11 kV VCB panel 630 A 25 kA 3 s, draw-out, numerical relay 50/51 50N/51N", "Sarvak Switchgear", 1, 465000, 465000, 18),
            ("3", "LT PCC 1600 A, 4P ACB incomer with microprocessor release, 50 kA, form 3b, IP54", "Voltaris (own make)", 1, 742000, 742000, 18),
            ("4", "APFC panel 400 kVAr, 7% detuned, contactor switching", "Voltaris (own make)", 1, 318000, 318000, 18),
            ("5", "3.5C x 300 sq mm Al XLPE armoured 1.1 kV cable", "Kaveri Cables", 450, 1180, 513000, 18),  # PLANTED: 450*1180 = 531000
            ("6", "3C x 240 sq mm Al XLPE armoured 11 kV (E) cable", "Kaveri Cables", 120, 2240, 268800, 18),
            ("7", "4C x 16 sq mm Cu XLPE armoured 1.1 kV cable", "Kaveri Cables", 600, 610, 366000, 18),
            ("8", "Perforated GI cable tray 300 mm x 2 mm with accessories", "Local", 250, 1150, 287500, 18),
            ("9", "Chemical earthing electrode 3 m maintenance-free with pit", "Local", 12, 11500, 138000, 18),
            ("10", "Installation, testing and commissioning", "-", 1, 385000, 385000, 18),
        ],
        "stated_subtotal": 4868300,  # sum of printed amounts (consistent with the wrong line)
        "freight": "Extra at actuals",
        "payment": "30% advance with PO, 70% before dispatch",
        "delivery_weeks": 10,
        "warranty": "18 months from supply or 12 months from commissioning",
        "validity_days": 30,
    },
    "B": {
        "name": "Shreeji Electro Controls",
        "file": "Quote_B_Shreeji.pdf",
        "quote_no": "SEC/2026/1143",
        "date": "2026-11-28",
        "gstin": "24ABZPS5678L1Z2",
        "lines": [
            ("1", "Distribution transformer 1000 kVA 11/0.433 kV ONAN Dyn11, copper wound, EEL-2, OCTC", "Meghdoot Electricals", 1, 1495000, 1495000, 18),
            ("2", "HT VCB panel 11 kV 630 A, 20 kA for 3 s, numerical relay", "Northfield Controls", 1, 398000, 398000, 18),  # PLANTED: 20 kA < 25 kA
            ("3", "LT main panel 1600 A ACB 4P incomer, 50 kA, form 3b, IP54", "Shreeji (own make)", 1, 655000, 655000, 18),
            ("4", "APFC panel 350 kVAr, 7% detuned reactors, thyristor switching", "Shreeji (own make)", 1, 276000, 276000, 18),  # PLANTED: 350 < 400 kVAr
            ("5", "LT cable 3.5C x 300 sq mm Al XLPE armd 1.1 kV", "Rathi Wires", 400, 1095, 438000, 12),  # PLANTED: qty 400 vs 450; GST 12%
            ("6", "HT cable 3C x 240 sq mm Al XLPE armd 11 kV (E)", "Rathi Wires", 120, 2190, 262800, 12),  # PLANTED: GST 12%
            ("7", "4C x 16 sq mm Cu XLPE armd cable", "Rathi Wires", 600, 585, 351000, 12),  # PLANTED: GST 12%
            ("8", "GI perforated cable tray 300 mm, 1.6 mm thick", "Local", 250, 980, 245000, 18),  # PLANTED: 1.6 mm < 2 mm
            # item 9 earthing NOT QUOTED (PLANTED)
            ("10", "Erection, testing and commissioning", "-", 1, 310000, 310000, 18),
        ],
        "stated_subtotal": 4430800,
        "freight": "Included up to site",
        "payment": "50% advance with PO, 50% against proforma before dispatch",
        "delivery_weeks": 14,
        "warranty": "12 months from supply",
        "validity_days": 15,
    },
    "C": {
        "name": "Northgrid Switchgear & Cables LLP",
        "file": "Quote_C_Northgrid.pdf",
        "quote_no": "NGSC-Q-26-0419",
        "date": "2026-11-27",
        "gstin": "07AAKFN9012M1Z5",
        "lines": [
            ("1", "1000 kVA 11/0.433 kV ONAN Dyn11 transformer, copper winding, IS 1180 EEL-2, OCTC +5/-10% 2.5% steps", "Indus Transformers", 1, 1540000, 1540000, 18),
            ("2", "11 kV VCB panel, 630 A, 25 kA 3 s, draw-out, numerical relay 50/51/50N/51N", "Sarvak Switchgear", 1, 489000, 489000, 18),
            ("3", "LT PCC 1600 A Cu busbar, 4P ACB 50 kA, form 3b, IP54", "Northgrid (own make)", 1, 798000, 798000, 18),
            ("4", "APFC 400 kVAr, 7% detuned, thyristor switching, APFC relay", "Northgrid (own make)", 1, 342000, 342000, 18),
            ("5", "3.5C x 300 sq mm Al XLPE armoured cable 1.1 kV", "Lumen Cables", 450, 1040, 468000, 18),
            ("6", "3C x 240 sq mm Al XLPE armoured cable 11 kV (E)", "Lumen Cables", 120, 2080, 249600, 18),
            ("7", "4C x 16 sq mm Cu XLPE armoured cable 1.1 kV", "Lumen Cables", 600, 560, 336000, 18),
            ("8", "HDG perforated cable tray 300 mm, 2 mm, with bends and couplers", "Local", 250, 1210, 302500, 18),
            ("9", "Maintenance-free chemical earthing, Cu-bonded 3 m electrode, with pit", "Local", 12, 12400, 148800, 18),
            ("10", "Installation, testing, commissioning and CEIG liaison", "-", 1, 410000, 410000, 18),
        ],
        "stated_subtotal": 5143900,  # PLANTED: true sum is 5083900 (overstated by 60,000)
        "freight": "Included up to site",
        "payment": "10% advance against PBG, 90% on delivery",
        "delivery_weeks": 8,
        "warranty": "24 months from commissioning",
        "validity_days": 45,
    },
}

PLANTED_ISSUES = {
    "A": ["line 5 arithmetic (450 x 1180 = 531000, printed 513000)",
          "transformer aluminium winding (spec: copper)",
          "freight extra at actuals",
          "30% advance (spec: max 20%)"],
    "B": ["VCB 20 kA (spec 25 kA)", "APFC 350 kVAr (spec 400)", "LT cable qty 400 m (BOQ 450)",
          "GST 12% on cables (spec 18%)", "cable tray 1.6 mm (spec 2 mm)", "earthing not quoted",
          "warranty 12 months (spec 18)", "delivery 14 weeks (spec 12)", "validity 15 days (spec 30)",
          "50% advance"],
    "C": ["stated subtotal 5143900 vs computed 5083900"],
}

# ---------------------------------------------------------------- Task 2: 3-way match
AP = {
    "vendor": {"name": "Kaveri Cables Ltd.", "gstin": "06AABCK4321P1Z7"},
    "po": {
        "po_no": "UG/PO/2026/0912",
        "date": "2026-10-05",
        "lines": [
            # line, item code, description, qty, unit, rate
            ("10", "CBL-AL-3.5x300", "3.5C x 300 sq mm Al XLPE armoured 1.1 kV cable", 1000, "m", 1150),
            ("20", "CBL-CU-4x16", "4C x 16 sq mm Cu XLPE armoured 1.1 kV cable", 800, "m", 595),
            ("30", "CBL-CU-2x2.5", "2C x 2.5 sq mm Cu PVC armoured control cable", 1500, "m", 78),
        ],
        "gst_pct": 18,
        "payment_terms": "45 days from receipt of material",
    },
    "grns": [
        {"grn_no": "GRN-P2-1187", "date": "2026-10-28", "invoice_ref": "KCL/26-27/1042",
         "lines": [("10", 1000, 1000), ("20", 800, 800), ("30", 1500, 1500)]},  # line, received, accepted
        {"grn_no": "GRN-P2-1265", "date": "2026-11-18", "invoice_ref": "KCL/26-27/1107",
         "lines": [("10", 600, 600), ("20", 400, 380)]},  # 20 m of line 20 rejected (damaged drum end)
    ],
    "invoices": [
        {"file": "Invoice_KCL_1042.pdf", "inv_no": "KCL/26-27/1042", "date": "2026-10-27",
         "po_ref": "UG/PO/2026/0912",
         "lines": [("10", "3.5C x 300 sq mm Al XLPE armd cable", 1000, 1150),
                   ("20", "4C x 16 sq mm Cu XLPE armd cable", 800, 595),
                   ("30", "2C x 2.5 sq mm Cu PVC armd cable", 1500, 78)],
         "expected": "clean - approve"},
        {"file": "Invoice_KCL_1107.pdf", "inv_no": "KCL/26-27/1107", "date": "2026-11-17",
         "po_ref": "UG/PO/2026/0912",
         "lines": [("10", "3.5C x 300 sq mm Al XLPE armd cable", 600, 1195),   # PLANTED: rate 1195 vs PO 1150
                   ("20", "4C x 16 sq mm Cu XLPE armd cable", 400, 595)],     # PLANTED: billed 400, accepted 380
         "expected": "hold - price variance on line 10, billed qty > accepted on line 20; line 10 cumulative qty 1600 > PO 1000"},
        {"file": "Invoice_KCL_1042-R.pdf", "inv_no": "KCL-26-27-1042R", "date": "2026-10-27",
         "po_ref": "UG/PO/2026/0912",
         "lines": [("10", "3.5C x 300 sq mm Al XLPE armd cable", 1000, 1150),
                   ("20", "4C x 16 sq mm Cu XLPE armd cable", 800, 595),
                   ("30", "2C x 2.5 sq mm Cu PVC armd cable", 1500, 78)],
         "expected": "reject - duplicate of KCL/26-27/1042 (same amount, date, lines; renumbered)"},
    ],
}
