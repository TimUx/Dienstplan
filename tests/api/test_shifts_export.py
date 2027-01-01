"""PDF and Excel schedule exports for the ranges the UI requests."""

import io
import sqlite3
from datetime import date

import openpyxl
import pytest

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
