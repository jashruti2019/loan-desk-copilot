import { useState } from "react";
import { Badge, rupees } from "./ApplicantList.jsx";
import { checkDecision, isOutdated, MIN_REASON, saveDecision } from "./decisions.js";
import { exactPercent, linkParts } from "./numbers.js";

// Screen 2: one applicant. The officer reads the draft, the findings and the facts,
// then accepts the draft or overrides it with a reason. Every money or % figure can be
// clicked to show where it was read (document, page, exact line) and how it was worked out.
export default function ApplicantDetail({ entry, decision, busy, onBack, onDecision, onRunLive }) {
  const result = entry.result;
  const [openFacts, setOpenFacts] = useState([]);

  function toggleFact(name) {
    setOpenFacts((open) => (open.includes(name) ? open.filter((n) => n !== name) : [...open, name]));
  }

  function showFact(name) {        // from a number in the note or a rule: open its row and go there
    setOpenFacts((open) => (open.includes(name) ? open : [...open, name]));
    setTimeout(() => document.getElementById(factId(name))?.scrollIntoView({ behavior: "smooth", block: "center" }), 0);
  }

  const linked = (text) => <Linked text={text} facts={result.facts} onPick={showFact} />;

  return (
    <>
      <button onClick={onBack}>&larr; Back to applicants</button>
      <h2>{result.applicant_name} <span className="muted">({result.applicant_id})</span></h2>
      <div className={`origin ${entry.origin}`}>
        {entry.origin === "saved"
          ? <><b>Saved result</b> from {entry.savedAt}: the real AI result of the version frozen before the
              final test ({entry.version}). Opening it used no AI quota.</>
          : <><b>Live result</b>: analysed just now with the AI ({result.tokens} tokens, {result.seconds} s).</>}
        {onRunLive && (
          <button onClick={onRunLive} disabled={busy}>
            {busy ? "Running live... (usually under 15 seconds)" : entry.origin === "saved" ? "Run live" : "Run live again"}
          </button>
        )}
      </div>

      <div className="columns">
        <section>
          <h3>Copilot draft: <Badge value={result.decision} /></h3>
          <p className="note">{linked(result.note.text)}</p>
          <p className="muted small">
            {result.note.written_by === "ai" ? "Worded by AI; numbers and rule IDs checked by code." : "Fixed template."}
            {result.note.check_problems.length > 0 && ` AI note not used: ${result.note.check_problems.join("; ")}`}
            {" "}Time {result.seconds} s, AI tokens {result.tokens}. Click a figure to see its source.
          </p>
          {result.suggestion && (
            <div className="suggestion">
              <b>Suggestion, not an approval.</b> FOIR is the only failed rule. The largest loan that fits at
              the same tenure is <b>{rupees(result.suggestion.loan_amount)}</b> over {result.suggestion.tenure_months} months
              (EMI {rupees(result.suggestion.emi)}, FOIR {exactPercent(result.suggestion.foir)}), rounded down
              to Rs 1,000 and rechecked against all eight rules. The officer decides whether to offer it.
            </div>
          )}
        </section>
        <section>
          <OfficerDecisionForm result={result} decision={decision} onDecision={onDecision} />
        </section>
      </div>

      {result.alerts.length > 0 && (
        <div className="alerts">
          {result.alerts.map((a) => (
            <div key={a.kind} className="alert">
              <h3>{a.title}</h3>
              <ul>{a.lines.map((line, i) => <li key={i}>{linked(line)}</li>)}</ul>
              {a.sources.length > 0 && (
                <details>
                  <summary>Show {a.sources.length} statement line{a.sources.length > 1 ? "s" : ""}</summary>
                  {a.sources.map((s, i) => <SourceLine key={i} source={s} />)}
                </details>
              )}
            </div>
          ))}
        </div>
      )}

      {result.warnings.length > 0 && <List title="Warnings" items={result.warnings} className="warning" />}
      {result.checks.length > 0 && <List title="Please check" items={result.checks} className="check" />}

      <h3>Policy findings</h3>
      <table>
        <thead><tr><th>Rule</th><th>Result</th><th>Detail</th><th>If failed</th></tr></thead>
        <tbody>
          {result.rules.map((r) => (
            <tr key={r.rule_id} className={r.status.toLowerCase()}>
              <td>{r.rule_id} {r.title}</td><td><b>{r.status}</b></td><td>{linked(r.detail)}</td><td>{r.if_failed}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>Facts (click a value for its source and working)</h3>
      <table>
        <thead><tr><th>Fact</th><th>Value</th><th>Sources</th></tr></thead>
        <tbody>
          {result.facts.map((f) => (
            <FactRow key={f.name} fact={f} open={openFacts.includes(f.name)} onToggle={() => toggleFact(f.name)} />
          ))}
        </tbody>
      </table>
    </>
  );
}

const factId = (name) => "fact-" + name.replace(/[^A-Za-z0-9]+/g, "-");

function Linked({ text, facts, onPick }) {
  return linkParts(text, facts).map((part, i) => (part.fact
    ? <button key={i} className="num" onClick={() => onPick(part.fact)} title="Show source">{part.text}</button>
    : <span key={i}>{part.text}</span>));
}

const SHOWN_SOURCES = 3;   // longer lists stay closed until clicked

function FactRow({ fact, open, onToggle }) {
  const sources = fact.sources;
  const hasDetail = sources.length > 0 || fact.working;
  return (
    <>
      <tr id={factId(fact.name)} className={open ? "open" : ""}>
        <td>{fact.name}</td>
        <td>
          {fact.value === null ? <i>{fact.status}</i>
            : hasDetail ? <button className="num" onClick={onToggle}>{fact.value}</button> : fact.value}
          {fact.note && <div className="muted small">{fact.note}</div>}
        </td>
        <td className="small muted">{sources.length ? `${sources.length} line${sources.length > 1 ? "s" : ""}` : "-"}</td>
      </tr>
      {open && hasDetail && (
        <tr className="source-row">
          <td colSpan={3}>
            {fact.working && <div className="working"><b>Working:</b> {fact.working}</div>}
            {sources.slice(0, SHOWN_SOURCES).map((s, i) => <SourceLine key={i} source={s} />)}
            {sources.length > SHOWN_SOURCES && (
              <details>
                <summary>Show all {sources.length} source lines</summary>
                {sources.slice(SHOWN_SOURCES).map((s, i) => <SourceLine key={i} source={s} />)}
              </details>
            )}
          </td>
        </tr>
      )}
    </>
  );
}

function SourceLine({ source }) {
  return (
    <div className="source">
      <span className="muted">{source.document.replace("_", " ")}{source.page ? `, page ${source.page}` : ""}:</span>{" "}
      <code>{source.line_text}</code>
    </div>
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
