"""Turn uploaded files (PDF, XLSX, CSV, TXT) into Claude content blocks."""
from __future__ import annotations

import csv
import io
from pathlib import Path

from openpyxl import load_workbook

from .llm import pdf_block, text_block


def spreadsheet_to_text(data: bytes, name: str) -> str:
    wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    out = []
    for ws in wb.worksheets:
        out.append(f"### Sheet: {ws.title}")
        buf = io.StringIO()
        w = csv.writer(buf)
        for row in ws.iter_rows(values_only=True):
            if row is None or all(c is None for c in row):
                continue
            w.writerow(["" if c is None else c for c in row])
        out.append(buf.getvalue())
    return f"File: {name}\n" + "\n".join(out)


def to_blocks(data: bytes, name: str) -> list[dict]:
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        return [pdf_block(data, name)]
    if ext in (".xlsx", ".xlsm"):
        return [text_block(spreadsheet_to_text(data, name))]
    if ext in (".csv", ".txt", ".md"):
        return [text_block(f"File: {name}\n" + data.decode("utf-8", errors="replace"))]
    raise ValueError(f"Unsupported file type: {name} (use PDF, XLSX, CSV or TXT)")
