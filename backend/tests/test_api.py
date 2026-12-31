"""API tests. The pipeline is replaced by a stub, so no AI or PDFs are needed."""

import json

import pytest
from fastapi.testclient import TestClient

from app import main
from app.models import AnalysisResult, Note

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def stub_pipeline(monkeypatch):
    def fake_analyse(application, slip_pdf, statement_pdf):
        return AnalysisResult(applicant_id=application.applicant_id, applicant_name=application.name,
                              decision="REFER", facts=[], rules=[], note=Note(text="x", written_by="template"))
    monkeypatch.setattr(main, "analyse", fake_analyse)


def upload(form_id="D01"):
    form = {"applicant_id": form_id, "name": "Test Person", "loan_amount": "100000", "tenure_months": 12,
            "application_date": "2026-12-15", "employer": "X", "declared_emis": []}
    files = {"application": ("a.json", json.dumps(form)), "salary_slip": ("s.pdf", b"%PDF"),
             "bank_statement": ("b.pdf", b"%PDF")}
    return client.post("/api/analyze", files=files)


def test_upload_gets_its_own_id_even_if_the_form_says_d01():
    response = upload("D01")
    assert response.status_code == 200, response.text
    assert response.json()["applicant_id"].startswith("U-")


def test_two_uploads_never_share_an_id():
    first, second = upload().json()["applicant_id"], upload().json()["applicant_id"]
    assert first != second


def test_officer_decisions_are_not_stored_on_the_server():
    assert client.get("/api/decisions").status_code in (404, 405)
