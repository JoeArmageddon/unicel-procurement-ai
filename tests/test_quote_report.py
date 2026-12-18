from openpyxl import load_workbook
import io

from core.quotes.report import to_excel, to_html
from tests import fixtures as fx


def test_reports_render():
    r = fx.result()
    wb = load_workbook(io.BytesIO(to_excel(r)))
    assert wb.sheetnames == ["Recommendation", "Summary", "Comparison", "Discrepancies", "Spec compliance", "Savings"]
    h = to_html(r)
    assert "Northgrid" in h and "not quoted" in h and "50,83,900" in h
