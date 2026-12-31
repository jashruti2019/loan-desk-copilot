"""The web API (FastAPI). Thin layer: check the request, call the pipeline, return JSON.

Endpoints:
  GET  /api/health                  - is the server up, is an AI key set
  GET  /api/samples                 - sample applicants (development set only)
  POST /api/analyze/sample/{id}     - analyse a sample applicant's files
  POST /api/analyze                 - analyse uploaded files (application JSON + 2 PDFs)

Officer decisions (accept / override) are kept in the visitor's browser, not on
the server: visitors never see each other's decisions, and Vercel keeps no files.
"""

import json
import logging
import re
import uuid

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import ValidationError

from app import config
from app.models import AnalysisResult, Application
from app.pipeline import analyse

app = FastAPI(title="Loan Desk Copilot")


def setup_usage_log() -> None:
    """Write one line per analysed file (tokens, time, decision) to logs/usage.log."""
    usage = logging.getLogger("loan_desk.usage")
    usage.setLevel(logging.INFO)
    try:
        config.USAGE_LOG.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(config.USAGE_LOG, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        usage.addHandler(handler)
    except OSError:
        pass   # read-only disk (e.g. serverless): the server log still shows the line
    usage.addHandler(logging.StreamHandler())


setup_usage_log()


def load_application(raw: bytes) -> Application:
    try:
        return Application.model_validate(json.loads(raw))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(400, "The application file is not valid JSON.")
    except ValidationError as exc:
        fields = ", ".join(".".join(str(p) for p in e["loc"]) for e in exc.errors())
        raise HTTPException(400, f"The application form is missing or has invalid fields: {fields}.")


@app.get("/api/health")
def health():
    return {"ok": True, "ai_key_set": bool(config.GROQ_API_KEY), "model": config.GROQ_MODEL}


@app.get("/api/samples")
def samples():
    """List development applicants. Only application.json is read (never expected answers)."""
    result = []
    for folder in sorted(config.SAMPLES_DIR.iterdir()):
        form = folder / "application.json"
        if form.exists():
            app_form = json.loads(form.read_text(encoding="utf-8"))
            result.append({"id": folder.name, "name": app_form.get("name"),
                           "loan_amount": app_form.get("loan_amount"), "tenure_months": app_form.get("tenure_months")})
    return result


@app.post("/api/analyze/sample/{sample_id}", response_model=AnalysisResult)
def analyze_sample(sample_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", sample_id) or not (config.SAMPLES_DIR / sample_id).is_dir():
        raise HTTPException(404, "No such sample applicant.")
    folder = config.SAMPLES_DIR / sample_id
    try:
        application = load_application((folder / "application.json").read_bytes())
        return analyse(application, (folder / "salary_slip.pdf").read_bytes(),
                       (folder / "bank_statement.pdf").read_bytes())
    except FileNotFoundError:
        raise HTTPException(404, "This sample is missing one of its files.")


@app.post("/api/analyze", response_model=AnalysisResult)
async def analyze_upload(application: UploadFile = File(...), salary_slip: UploadFile = File(...),
                         bank_statement: UploadFile = File(...)):
    files = {}
    for name, upload in {"application": application, "salary_slip": salary_slip,
                         "bank_statement": bank_statement}.items():
        files[name] = await upload.read()
        if len(files[name]) > config.MAX_UPLOAD_BYTES:
            raise HTTPException(413, f"{name} is larger than 5 MB.")
    form = load_application(files["application"])
    # The app gives every upload its own ID, whatever the form says, so an upload can
    # never replace a sample or pick up another file's recorded decision.
    form.applicant_id = f"U-{uuid.uuid4().hex[:8].upper()}"
    return analyse(form, files["salary_slip"], files["bank_statement"])

