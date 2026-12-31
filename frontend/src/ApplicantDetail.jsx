import { useState } from "react";
import { Badge } from "./ApplicantList.jsx";
import { checkDecision, isOutdated, MIN_REASON, saveDecision } from "./decisions.js";

// Screen 2: one applicant. The officer reads the draft, the findings and the facts,
// then accepts the draft or overrides it with a reason.
export default function ApplicantDetail({ result, decision, onBack, onDecision }) {
  return (
    <>
      <button onClick={onBack}>&larr; Back to applicants</button>
      <h2>{result.applicant_name} <span className="muted">({result.applicant_id})</span></h2>

      <div className="columns">
        <section>
          <h3>Copilot draft: <Badge value={result.decision} /></h3>
          <p className="note">{result.note.text}</p>
          <p className="muted small">
            {result.note.written_by === "ai" ? "Worded by AI; numbers and rule IDs checked by code." : "Fixed template."}
            {result.note.check_problems.length > 0 && ` AI note not used: ${result.note.check_problems.join("; ")}`}
            {" "}Time {result.seconds} s, AI tokens {result.tokens}.
          </p>
        </section>
        <section>
          <OfficerDecisionForm result={result} decision={decision} onDecision={onDecision} />
        </section>
      </div>

      {result.warnings.length > 0 && <List title="Warnings" items={result.warnings} className="warning" />}
      {result.checks.length > 0 && <List title="Please check" items={result.checks} className="check" />}

      <h3>Policy findings</h3>
      <table>
        <thead><tr><th>Rule</th><th>Result</th><th>Detail</th><th>If failed</th></tr></thead>
        <tbody>
          {result.rules.map((r) => (
            <tr key={r.rule_id} className={r.status.toLowerCase()}>
              <td>{r.rule_id} {r.title}</td><td><b>{r.status}</b></td><td>{r.detail}</td><td>{r.if_failed}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>Facts and where they were read</h3>
      <table>
        <thead><tr><th>Fact</th><th>Value</th><th>Source (document, page, line)</th></tr></thead>
        <tbody>
          {result.facts.map((f) => (
            <tr key={f.name}>
              <td>{f.name}</td>
              <td>{f.value ?? <i>{f.status}</i>}{f.note && <div className="muted small">{f.note}</div>}</td>
              <td className="small">{f.sources.map((s, i) => (
                <div key={i}>{s.document.replace("_", " ")}{s.page ? ` p.${s.page}` : ""}: {s.line_text}</div>
              ))}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

function OfficerDecisionForm({ result, decision, onDecision }) {
  const [mode, setMode] = useState(null);          // null, "override"
  const [finalDecision, setFinalDecision] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const others = ["APPROVE", "REJECT", "REFER"].filter((d) => d !== result.decision);

  function send(action) {
    const final = action === "accept" ? result.decision : finalDecision;
    const problem = action === "override" && !finalDecision ? "Choose the new decision."
      : checkDecision(result, action, final, reason);
    if (problem) { setError(problem); return; }
    setError("");
    onDecision(saveDecision(window.localStorage, result, action, final, reason));
    setMode(null); setReason(""); setFinalDecision("");
  }

  return (
    <>
      <h3>Officer decision</h3>
      <p className="muted small">Saved in this browser only.</p>
      {decision && (
        <p>
          Recorded: <Badge value={decision.final_decision} />{" "}
          {decision.action === "accept" ? "draft accepted" : `draft overridden: "${decision.reason}"`}
          <span className="muted small"> ({decision.decided_at})</span>
        </p>
      )}
      {isOutdated(decision, result) && (
        <p className="outdated">Outdated: this decision was recorded for an earlier draft
          ({decision.draft_decision}). The file was analysed again and the draft changed. Please decide again.</p>
      )}
      {mode !== "override" ? (
        <p>
          <button onClick={() => send("accept")}>Accept draft ({result.decision})</button>{" "}
          <button onClick={() => setMode("override")}>Override</button>
        </p>
      ) : (
        <div className="override">
          <label>New decision{" "}
            <select value={finalDecision} onChange={(e) => setFinalDecision(e.target.value)}>
              <option value="">choose...</option>
              {others.map((d) => <option key={d}>{d}</option>)}
            </select>
          </label>
          <label>Reason (required, at least {MIN_REASON} characters)
            <textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)}
                      placeholder="Why the draft is not right for this file" />
          </label>
          <button onClick={() => send("override")}>Save override</button>{" "}
          <button onClick={() => { setMode(null); setError(""); }}>Cancel</button>
        </div>
      )}
      {error && <p className="error">{error}</p>}
    </>
  );
}

function List({ title, items, className }) {
  return (
    <div className={className}>
      <h3>{title}</h3>
      <ul>{items.map((item, i) => <li key={i}>{item}</li>)}</ul>
    </div>
  );
}
