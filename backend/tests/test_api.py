"""API tests. The pipeline is replaced by a stub, so no AI or PDFs are needed."""

import json

import pytest
from fastapi.testclient import TestClient

from app import main
from app.models import AnalysisResult, Note

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def stub_pipeline(monkeypatch):
    monkeypatch.setattr(main.config, "GROQ_API_KEY", "test-key")   # the pipeline is stubbed; no AI call is made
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


# ---------- Public demo ----------
from app import config
from app.llm_client import QuotaExceeded


def test_saved_result_is_served_without_any_ai_call(monkeypatch):
    def no_ai(*args, **kwargs):
        raise AssertionError("the saved result must not run the pipeline")
    monkeypatch.setattr(main, "analyse", no_ai)
    body = client.get("/api/saved/D01").json()
    assert body["saved_at"] == "2026-12-31 18:14" and "frozen-before-test" in body["version"]
    assert body["result"]["applicant_id"] == "D01" and body["result"]["decision"] == "APPROVE"


def test_unknown_saved_result_is_404():
    assert client.get("/api/saved/D99").status_code == 404
    assert client.get("/api/saved/..%2Fsecret").status_code == 404


def test_samples_say_when_their_saved_result_is_from():
    samples = {s["id"]: s for s in client.get("/api/samples").json()}
    assert samples["D01"]["saved_at"] == "2026-12-31 18:14"


def test_live_run_out_of_quota_gives_a_clear_429(monkeypatch):
    def out_of_quota(*args, **kwargs):
        raise QuotaExceeded("The free AI quota is used up for now. Try again in about 14 minutes.")
    monkeypatch.setattr(main, "analyse", out_of_quota)
    response = client.post("/api/analyze/sample/D01")
    assert response.status_code == 429
    assert "quota" in response.json()["detail"] and "Saved results still work" in response.json()["detail"]


def test_uploads_over_4_mb_in_total_are_refused(monkeypatch):
    monkeypatch.setattr(config, "MAX_UPLOAD_TOTAL_BYTES", 1000)
    form = {"name": "X", "loan_amount": "1000", "tenure_months": 12, "application_date": "2026-12-15"}
    files = {"application": ("a.json", json.dumps(form)), "salary_slip": ("s.pdf", b"%PDF" + b"0" * 600),
             "bank_statement": ("b.pdf", b"%PDF" + b"0" * 600)}
    response = client.post("/api/analyze", files=files)
    assert response.status_code == 413 and "4 MB" in response.json()["detail"]


def test_usage_log_setup_survives_a_read_only_disk(monkeypatch, tmp_path):
    blocker = tmp_path / "a-file"
    blocker.write_text("x")
    monkeypatch.setattr(config, "USAGE_LOG", blocker / "logs" / "usage.log")
    main.setup_usage_log()      # must not raise


def test_samples_listed_from_saved_results_when_the_sample_files_are_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "SAMPLES_DIR", tmp_path / "not-deployed")
    samples = {s["id"]: s for s in client.get("/api/samples").json()}
    assert len(samples) == 10 and samples["D06"]["name"] == "Arjun Mehta"
    assert samples["D06"]["saved_at"] == "2026-12-31 18:14" and samples["D06"]["live"] is False


def test_samples_with_files_can_run_live():
    assert all(s["live"] for s in client.get("/api/samples").json())


# ---------- Design pass: list summary and sample downloads ----------
def test_samples_carry_a_short_summary_of_the_saved_result():
    samples = {s["id"]: s for s in client.get("/api/samples").json()}
    d06 = samples["D06"]["summary"]
    assert d06["decision"] == "REJECT"
    assert {r["rule_id"]: r["status"] for r in d06["rules"]}["R8"] == "FAIL"
    assert "QUICKRUPEE FINTECH PVT (Rs 9,500.00 a month)" in next(r["detail"] for r in d06["rules"] if r["rule_id"] == "R8")
    assert d06["key_facts"]["foir_percent"] == "53.83"
    assert "facts" not in d06 and "transactions" not in d06          # kept small
    assert d06["draft_id"]                                          # to mark an old officer decision outdated


def test_sample_files_can_be_downloaded():
    response = client.get("/api/sample-file/D01/salary_slip.pdf")
    assert response.status_code == 200 and response.content.startswith(b"%PDF")
    assert "attachment" in response.headers["content-disposition"]
    assert client.get("/api/sample-file/D01/application.json").json()["name"] == "Meera Joshi"


def test_only_the_three_input_files_can_be_downloaded():
    assert client.get("/api/sample-file/D01/expected.json").status_code == 404
    assert client.get("/api/sample-file/..%2F..%2F.env/salary_slip.pdf").status_code == 404
    assert client.get("/api/sample-file/D99/salary_slip.pdf").status_code == 404


def test_live_run_without_an_ai_key_says_so_clearly(monkeypatch):
    monkeypatch.setattr(config, "GROQ_API_KEY", "")
    response = client.post("/api/analyze/sample/D01")
    assert response.status_code == 503
    assert "GROQ_API_KEY" in response.json()["detail"] and "Saved results still work" in response.json()["detail"]
