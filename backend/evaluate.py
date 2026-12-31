"""Evaluate the copilot against the expected answers.

Run (from backend/):
    python evaluate.py                 # development set, uses cached AI answers when present
    python evaluate.py --fresh         # development set, new AI calls (honest time and tokens)

It reports:
  * fact accuracy     - 10 key facts per applicant vs expected.json
  * label accuracy    - every statement line's label vs transactions_truth.json
  * rule accuracy     - R1-R8 status vs expected.json
  * decision accuracy - APPROVE / REJECT / REFER vs expected.json
  * wrong approvals   - listed separately (the most expensive mistake)
  * response time and tokens per applicant

This script is the ONLY code that reads expected.json and transactions_truth.json;
the app itself never does. The final test set (data/test) is refused unless
--final-test is given, which must only happen once, with approval (Phase 5).
"""

import argparse
import json
import sys
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from app import config
from app.llm_client import QuotaExceeded
from app.models import Application
from app.pipeline import analyse

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "docs" / "eval-runs"
FACTS = ["monthly_income", "slip_net_pay", "existing_emis_total", "new_emi", "foir_percent", "average_balance",
         "bounce_count", "months_covered", "balance_breaks", "undeclared_emis"]


def expected_facts(exp: dict) -> dict:
    f = exp["facts"]
    return {"monthly_income": f["monthly_income"], "slip_net_pay": f["slip_net_pay"],
            "existing_emis_total": f["existing_emis_total"], "new_emi": exp["calculations"]["new_emi"],
            "foir_percent": exp["calculations"]["foir_percent"], "average_balance": f["average_balance"],
            "bounce_count": f["bounce_count"], "months_covered": f["months_covered"],
            "balance_breaks": len(f["balance_breaks"]), "undeclared_emis": len(f["undeclared_emis"])}


def same(name, got, want) -> bool:
    if got is None:
        return False
    if name == "undeclared_emis":
        return len(got) == want
    if isinstance(want, (int, list)):
        return got == want
    return Decimal(str(got)) == Decimal(str(want))


def evaluate_one(folder: Path) -> dict:
    application = Application.model_validate(json.loads((folder / "application.json").read_text()))
    result = analyse(application, (folder / "salary_slip.pdf").read_bytes(), (folder / "bank_statement.pdf").read_bytes())
    exp = json.loads((folder / "expected.json").read_text())
    truth = json.loads((folder / "transactions_truth.json").read_text())

    want = expected_facts(exp)
    facts = {name: {"got": result.key_facts.get(name), "want": want[name],
                    "ok": same(name, result.key_facts.get(name), want[name])} for name in FACTS}
    rules = {r.rule_id: {"got": r.status, "want": exp["rules"][r.rule_id], "ok": r.status == exp["rules"][r.rule_id]}
             for r in result.rules}

    labels = {"lines_read": len(result.transactions), "lines_expected": len(truth), "correct": 0, "pairs": []}
    if len(result.transactions) == len(truth):
        for t, tr in zip(result.transactions, truth):
            labels["pairs"].append((tr["label"], t.label or "other"))
            labels["correct"] += tr["label"] == (t.label or "other")
        labels["wrong"] = [{"line": t.index, "narration": t.narration, "got": t.label, "want": tr["label"]}
                           for t, tr in zip(result.transactions, truth) if tr["label"] != (t.label or "other")]
    return {"id": folder.name, "decision": result.decision, "expected_decision": exp["decision"],
            "facts": facts, "rules": rules, "labels": labels, "seconds": result.seconds, "tokens": result.tokens,
            "note_by": result.note.written_by, "note_problems": result.note.check_problems,
            "warnings": result.warnings, "checks": result.checks}


def class_scores(pairs: list[tuple[str, str]], label: str) -> str:
    tp = sum(1 for w, g in pairs if w == label and g == label)
    fp = sum(1 for w, g in pairs if w != label and g == label)
    fn = sum(1 for w, g in pairs if w == label and g != label)
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    return f"{label}: precision {precision:.0%}, recall {recall:.0%} ({tp + fn} true lines)"


def report(runs: list[dict], args) -> str:
    n = len(runs)
    fact_ok = sum(f["ok"] for r in runs for f in r["facts"].values())
    rule_ok = sum(x["ok"] for r in runs for x in r["rules"].values())
    dec_ok = sum(r["decision"] == r["expected_decision"] for r in runs)
    pairs = [p for r in runs for p in r["labels"]["pairs"]]
    label_ok = sum(w == g for w, g in pairs)
    wrong_approvals = [r for r in runs if r["decision"] == "APPROVE" and r["expected_decision"] != "APPROVE"]
    times = [r["seconds"] for r in runs]
    tokens = [r["tokens"] for r in runs]

    out = [f"## Evaluation: {args.set} set, {n} applicants, model {config.GROQ_MODEL}, "
           f"{'fresh AI calls' if args.fresh else 'cache allowed'}, {datetime.now():%Y-%m-%d %H:%M}", "",
           "| Measure | Result |", "|---|---|",
           f"| Fact accuracy | {fact_ok}/{n * len(FACTS)} ({fact_ok / (n * len(FACTS)):.0%}) |",
           f"| Label accuracy (statement lines) | {label_ok}/{len(pairs)} ({label_ok / max(len(pairs), 1):.1%}) |",
           f"| Rule accuracy | {rule_ok}/{n * 8} ({rule_ok / (n * 8):.0%}) |",
           f"| Decision accuracy | {dec_ok}/{n} ({dec_ok / n:.0%}) |",
           f"| **Wrong approvals** | **{len(wrong_approvals)}** {', '.join(r['id'] for r in wrong_approvals)} |",
           f"| Response time per applicant | mean {sum(times) / n:.1f} s, max {max(times):.1f} s |",
           f"| Tokens per applicant | mean {sum(tokens) / n:.0f}, total {sum(tokens)} |",
           f"| Notes worded by AI (passed checks) | {sum(r['note_by'] == 'ai' for r in runs)}/{n} |", "",
           "Label detail: " + "; ".join(class_scores(pairs, c) for c in ("salary", "emi", "bounce")), "",
           "| ID | Decision | Expected | Facts | Rules | Labels | Time | Tokens | Note |", "|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        lab = r["labels"]
        lab_txt = (f"{lab['correct']}/{lab['lines_expected']}" if lab["pairs"]
                   else f"lines read {lab['lines_read']} vs {lab['lines_expected']}")
        mark = "" if r["decision"] == r["expected_decision"] else " (WRONG)"
        out.append(f"| {r['id']} | {r['decision']}{mark} | {r['expected_decision']} | "
                   f"{sum(f['ok'] for f in r['facts'].values())}/{len(FACTS)} | "
                   f"{sum(x['ok'] for x in r['rules'].values())}/8 | {lab_txt} | {r['seconds']} s | {r['tokens']} | {r['note_by']} |")
    out += ["", "### Every failure", ""]
    for r in runs:
        problems = [f"fact {k}: got {v['got']}, expected {v['want']}" for k, v in r["facts"].items() if not v["ok"]]
        problems += [f"rule {k}: got {v['got']}, expected {v['want']}" for k, v in r["rules"].items() if not v["ok"]]
        problems += [f"label line {w['line']} '{w['narration'][:60]}': got {w['got']}, expected {w['want']}"
                     for w in r["labels"].get("wrong", [])]
        if r["decision"] != r["expected_decision"]:
            problems.insert(0, f"DECISION {r['decision']}, expected {r['expected_decision']}")
        if r["note_problems"]:
            problems.append("AI note rejected: " + "; ".join(r["note_problems"]))
        problems += [f"warning: {w}" for w in r["warnings"]]
        if problems:
            out.append(f"- **{r['id']}**")
            out += [f"  - {p}" for p in problems]
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", default="dev", choices=["dev", "test"])
    parser.add_argument("--fresh", action="store_true", help="ignore cached AI answers")
    parser.add_argument("--only", nargs="*", help="applicant ids, e.g. D01 D05")
    parser.add_argument("--pause", type=float, default=20, help="seconds between applicants (free token limit)")
    parser.add_argument("--final-test", action="store_true", help="required for --set test (Phase 5 only)")
    parser.add_argument("--patient", action="store_true",
                        help="wait out long rate limits (free tier refills about 1 request per 14 minutes)")
    args = parser.parse_args()
    if args.patient:
        config.GROQ_MAX_WAIT_SECONDS, config.GROQ_MAX_RETRIES = 1000, 30
    if args.set == "test" and not args.final_test:
        sys.exit("Refusing to run on data/test: it is the held-out final test (Phase 5, needs approval).")
    if args.fresh:
        config.AI_CACHE_READ = False

    folders = sorted(p for p in (ROOT / "data" / args.set).iterdir() if (p / "expected.json").exists())
    if args.only:
        folders = [f for f in folders if f.name in args.only]
    runs, stopped = [], ""
    for i, folder in enumerate(folders):
        if i and args.pause:
            time.sleep(args.pause)
        print(f"running {folder.name} ...", flush=True)
        try:
            runs.append(evaluate_one(folder))
        except QuotaExceeded as exc:     # finish the missing ones later with --only
            stopped = f"Stopped at {folder.name}: {exc} Run the rest later with --only."
            print(stopped, flush=True)
            break
        print(f"  {runs[-1]['decision']} (expected {runs[-1]['expected_decision']}) "
              f"{runs[-1]['seconds']} s {runs[-1]['tokens']} tokens", flush=True)

    # save first, then print (so a console problem can never lose the results)
    if not runs:
        sys.exit("No applicant finished, nothing saved.")
    text = report(runs, args) + (f"\n\n**Incomplete run.** {stopped}" if stopped else "")
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (RESULTS_DIR / f"{args.set}-{stamp}.md").write_text(text + "\n", encoding="utf-8")
    (RESULTS_DIR / f"{args.set}-{stamp}.json").write_text(json.dumps(runs, indent=2, default=str), encoding="utf-8")
    print("\n" + text.encode("ascii", "replace").decode("ascii"))
    print(f"\nSaved docs/eval-runs/{args.set}-{stamp}.md and .json")


if __name__ == "__main__":
    main()
