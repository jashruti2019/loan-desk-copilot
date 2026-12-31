"""Save the real results of the 10 dev applicants for the public demo.

Opening a sample in the demo shows its saved result, so visitors do not use the
free AI quota. The results come from the version tagged frozen-before-test and
from the AI replies of the fresh dev run on that version (2026-12-31 18:14),
which are still in the local AI cache (backend/.ai_cache, not committed).

Rules this script enforces:
  * backend/app must be identical to the tag, so the code is the frozen code;
  * no network: if any AI reply is not in the cache, the script stops
    (it never saves a template note or a result made with different AI replies);
  * time and tokens are copied from the fresh run's record, because replaying
    from the cache takes no AI time and uses 0 tokens.

Run from the repo root:  python scripts/save_results.py
Writes backend/saved_results/D01.json ... D10.json.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import llm_client  # noqa: E402
from app.llm_client import AIError  # noqa: E402
from app.models import Application  # noqa: E402
from app.pipeline import analyse  # noqa: E402

TAG = "frozen-before-test"
FRESH_RUN = ROOT / "docs" / "eval-runs" / "dev-20261231-181420.json"
SAVED_AT = "2026-12-31 18:14"
OUT = ROOT / "backend" / "saved_results"


def main() -> None:
    changed = subprocess.run(["git", "diff", "--quiet", TAG, "--", "backend/app"], cwd=ROOT).returncode
    if changed:
        sys.exit(f"backend/app differs from {TAG}: saved results must come from the frozen code.")
    commit = subprocess.run(["git", "rev-parse", "--short", f"{TAG}^{{commit}}"], cwd=ROOT,
                            capture_output=True, text=True, check=True).stdout.strip()

    def no_network(*args, **kwargs):
        raise AIError("not in the cache")
    llm_client.httpx.post = no_network

    rows = json.loads(FRESH_RUN.read_text(encoding="utf-8"))
    fresh = {r["id"]: r for r in (rows if isinstance(rows, list) else rows["results"])}
    OUT.mkdir(exist_ok=True)
    for folder in sorted((ROOT / "data" / "dev").iterdir()):
        application = Application.model_validate(json.loads((folder / "application.json").read_text()))
        result = analyse(application, (folder / "salary_slip.pdf").read_bytes(),
                         (folder / "bank_statement.pdf").read_bytes())
        if any("not in the cache" in w for w in result.warnings) or result.note.written_by != "ai":
            sys.exit(f"{folder.name}: an AI reply was missing from the cache; nothing more saved.")
        record = fresh[folder.name]
        if result.decision != record["decision"]:
            sys.exit(f"{folder.name}: decision {result.decision} differs from the fresh run's {record['decision']}.")
        result.seconds, result.tokens = record["seconds"], record["tokens"]
        saved = {"saved_at": SAVED_AT, "version": f"{TAG} ({commit})", "result": result.model_dump(mode="json")}
        (OUT / f"{folder.name}.json").write_text(json.dumps(saved, indent=1, ensure_ascii=False) + "\n",
                                                 encoding="utf-8")
        print(folder.name, result.decision, "saved")


if __name__ == "__main__":
    main()
