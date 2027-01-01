"""The web API (FastAPI). Thin layer: check the request, call the pipeline, return JSON.

Endpoints:
  GET  /api/health                  - is the server up, is an AI key set
  GET  /api/samples                 - sample applicants (development set only)
  GET  /api/saved/{id}              - a sample's saved result from the frozen version (no AI call)
  GET  /api/sample-file/{id}/{name} - download a sample's input file (to try the upload)
  POST /api/analyze/sample/{id}     - analyse a sample applicant's files live
  POST /api/analyze                 - analyse uploaded files (application JSON + 2 PDFs)

Officer decisions (accept / override) are kept in the visitor's browser, not on
the server: visitors never see each other's decisions, and Vercel keeps no files.
If the free AI quota is used up, a live run returns 429 with a clear message;
saved results keep working because they need no AI call.
"""

import json
import logging
import re
import uuid

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from app import config
from app.llm_client import QuotaExceeded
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


def valid_id(sample_id: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_-]+", sample_id))


def load_saved(sample_id: str) -> dict | None:
    path = config.SAVED_RESULTS_DIR / f"{sample_id}.json"
    if not valid_id(sample_id) or not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def summary(saved: dict | None) -> dict | None:
    """What the applicant list shows straight away: decision, rule results and key numbers."""
    if not saved:
        return None
    result = saved["result"]
    return {"decision": result["decision"], "draft_id": result["draft_id"], "key_facts": result["key_facts"],
            "rules": [{k: r[k] for k in ("rule_id", "status", "detail")} for r in result["rules"]]}


def run_analysis(application: Application, slip: bytes, statement: bytes) -> AnalysisResult:
    if not config.GROQ_API_KEY:     # say so instead of returning a REFER draft made without the AI
        raise HTTPException(503, "Live runs need an AI key: add GROQ_API_KEY to the .env file and restart "
                                 "the server. Saved results still work.")
    try:
        return analyse(application, slip, statement)
    except QuotaExceeded as exc:
        raise HTTPException(429, f"{exc} Saved results still work.")


@app.get("/api/samples")
def samples():
    """List development applicants. Only application.json is read (never expected answers).

    If the sample files are not on this server, the saved results are listed instead:
    they can be opened, but not run live ("live": false).
    """
    result = []
    folders = sorted(config.SAMPLES_DIR.iterdir()) if config.SAMPLES_DIR.is_dir() else []
    for folder in folders:
        form = folder / "application.json"
        if form.exists():
            app_form = json.loads(form.read_text(encoding="utf-8"))
            saved = load_saved(folder.name)
            result.append({"id": folder.name, "name": app_form.get("name"),
                           "loan_amount": app_form.get("loan_amount"), "tenure_months": app_form.get("tenure_months"),
                           "saved_at": saved["saved_at"] if saved else None, "summary": summary(saved),
                           "live": True})
    if not result and config.SAVED_RESULTS_DIR.is_dir():
        for path in sorted(config.SAVED_RESULTS_DIR.glob("*.json")):
            saved = json.loads(path.read_text(encoding="utf-8"))
            result.append({"id": path.stem, "name": saved["result"]["applicant_name"], "loan_amount": None,
                           "tenure_months": None, "saved_at": saved["saved_at"], "summary": summary(saved),
                           "live": False})
    return result


@app.get("/api/saved/{sample_id}")
def saved_result(sample_id: str):
    """The real result of the frozen version for a sample (no AI call, no quota)."""
    saved = load_saved(sample_id)
    if saved is None:
        raise HTTPException(404, "No saved result for this applicant.")
    return saved


SAMPLE_FILES = {"application.json", "salary_slip.pdf", "bank_statement.pdf"}   # never expected answers


@app.get("/api/sample-file/{sample_id}/{name}")
def sample_file(sample_id: str, name: str):
    path = config.SAMPLES_DIR / sample_id / name
    if not valid_id(sample_id) or name not in SAMPLE_FILES or not path.is_file():
        raise HTTPException(404, "No such sample file.")
    return FileResponse(path, filename=f"{sample_id}_{name}")


@app.post("/api/analyze/sample/{sample_id}", response_model=AnalysisResult)
def analyze_sample(sample_id: str):
    if not valid_id(sample_id) or not (config.SAMPLES_DIR / sample_id).is_dir():
        raise HTTPException(404, "No such sample applicant.")
    folder = config.SAMPLES_DIR / sample_id
    try:
        application = load_application((folder / "application.json").read_bytes())
        slip, statement = (folder / "salary_slip.pdf").read_bytes(), (folder / "bank_statement.pdf").read_bytes()
    except FileNotFoundError:
        raise HTTPException(404, "This sample is missing one of its files.")
    return run_analysis(application, slip, statement)


@app.post("/api/analyze", response_model=AnalysisResult)
async def analyze_upload(application: UploadFile = File(...), salary_slip: UploadFile = File(...),
                         bank_statement: UploadFile = File(...)):
    files = {}
    for name, upload in {"application": application, "salary_slip": salary_slip,
                         "bank_statement": bank_statement}.items():
        files[name] = await upload.read()
    if sum(len(data) for data in files.values()) > config.MAX_UPLOAD_TOTAL_BYTES:
        raise HTTPException(413, "The three files are larger than 4 MB in total. Please upload smaller files.")
    form = load_application(files["application"])
    # The app gives every upload its own ID, whatever the form says, so an upload can
    # never replace a sample or pick up another file's recorded decision.
    form.applicant_id = f"U-{uuid.uuid4().hex[:8].upper()}"
    return run_analysis(form, files["salary_slip"], files["bank_statement"])


# In Docker, the built screens are served from the same server (on Vercel, by Vercel itself).
if config.FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIST, html=True), name="screens")

