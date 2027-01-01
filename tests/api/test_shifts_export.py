"""PDF and Excel schedule exports for the ranges the UI requests."""

import io
import sqlite3
from datetime import date

import openpyxl
import pytest
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table

RANGES = [
    ("week", "2026-12-28", "2027-01-03"),
    ("month", "2027-01-01", "2027-01-31"),
    ("year", "2027-01-01", "2027-12-31"),
]
SHIFT_DATE = "2027-01-02"
ABSENCE_DATE = "2027-01-03"


@pytest.fixture
def planned_employee(test_db):
    """Give one team member a shift and a sick day inside every tested range."""
    with sqlite3.connect(test_db) as conn:
        emp_id, name = conn.execute(
            "SELECT Id, Vorname || ' ' || Name FROM Employees WHERE TeamId IS NOT NULL ORDER BY Id LIMIT 1"
        ).fetchone()
        conn.execute(
            "INSERT INTO ShiftAssignments (EmployeeId, ShiftTypeId, Date)"
            " SELECT ?, Id, ? FROM ShiftTypes WHERE Code = 'F'",
            (emp_id, SHIFT_DATE),
        )
        conn.execute(
            "INSERT INTO Absences (EmployeeId, Type, StartDate, EndDate) VALUES (?, 2, ?, ?)",
            (emp_id, ABSENCE_DATE, ABSENCE_DATE),
        )
    conn.close()
    return name


def _export(client, kind, view, start, end):
    return client.get(
        f"/api/shifts/export/{kind}", params={"startDate": start, "endDate": end, "view": view}
    )


@pytest.mark.parametrize("view, start, end", RANGES)
def test_pdf_export_returns_document(admin_client, planned_employee, view, start, end):
    resp = _export(admin_client, "pdf", view, start, end)
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF-")
    assert resp.content.rstrip().endswith(b"%%EOF")


@pytest.fixture
def pdf_layout(monkeypatch):
    """Record the titles and tables that are laid out, plus the page count."""
    layout = {"titles": [], "tables": []}
    original_build = SimpleDocTemplate.build

    def build(doc, flowables, *args, **kwargs):
        layout["titles"] = [f.text for f in flowables if isinstance(f, Paragraph)]
        layout["tables"] = [f for f in flowables if isinstance(f, Table)]
        original_build(doc, flowables, *args, **kwargs)
        layout["pages"] = doc.page
        layout["page_width"] = doc.pagesize[0]

    monkeypatch.setattr(SimpleDocTemplate, "build", build)
    return layout


@pytest.mark.parametrize("view, start, end", RANGES)
def test_pdf_tables_fit_the_page(admin_client, pdf_layout, view, start, end):
    assert _export(admin_client, "pdf", view, start, end).status_code == 200
    for table in pdf_layout["tables"]:
        assert sum(table._colWidths) <= pdf_layout["page_width"]


def test_year_pdf_has_one_page_per_month(admin_client, planned_employee, pdf_layout):
    assert _export(admin_client, "pdf", *RANGES[2]).status_code == 200
    assert pdf_layout["pages"] == 12
    assert pdf_layout["titles"][0] == "Dienstplan - Monat: Januar 2027"
    assert pdf_layout["titles"][11] == "Dienstplan - Monat: Dezember 2027"

    days = [len(table._cellvalues[0]) - 1 for table in pdf_layout["tables"]]
    assert days == [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    for table in pdf_layout["tables"]:
        assert any(planned_employee in str(row[0]) for row in table._cellvalues)
    january = next(r for r in pdf_layout["tables"][0]._cellvalues if planned_employee in str(r[0]))
    assert january[1:4] == ["-", "F", "AU"]


@pytest.mark.parametrize("view, start, end", RANGES)
def test_excel_export_contains_shift_and_absence(admin_client, planned_employee, view, start, end):
    resp = _export(admin_client, "excel", view, start, end)
    assert resp.status_code == 200, resp.text
    sheet = openpyxl.load_workbook(io.BytesIO(resp.content)).active

    first, last = date.fromisoformat(start), date.fromisoformat(end)
    assert sheet.max_column == (last - first).days + 2  # name column + one per day

    row = next(r for r in sheet.iter_rows(values_only=True) if planned_employee in str(r[0]))
    assert row[(date.fromisoformat(SHIFT_DATE) - first).days + 1] == "F"
    assert row[(date.fromisoformat(ABSENCE_DATE) - first).days + 1] == "AU"


def test_exports_use_german_day_and_month_names(admin_client, pdf_layout):
    expected = ["Fr\n01.01", "Sa\n02.01", "So\n03.01", "Mo\n04.01", "Di\n05.01", "Mi\n06.01", "Do\n07.01"]

    assert _export(admin_client, "pdf", *RANGES[1]).status_code == 200
    assert pdf_layout["tables"][0]._cellvalues[0][1:8] == expected

    resp = _export(admin_client, "excel", *RANGES[1])
    sheet = openpyxl.load_workbook(io.BytesIO(resp.content)).active
    assert sheet.title == "Januar 2027"
    assert [cell.value for cell in sheet[1][1:8]] == expected
