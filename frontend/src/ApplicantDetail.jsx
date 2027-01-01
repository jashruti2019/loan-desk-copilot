import { useEffect, useRef, useState } from "react";
import { Badge } from "./ApplicantList.jsx";
import { checkDecision, isOutdated, MIN_REASON, saveDecision } from "./decisions.js";
import { display, foirSplit, inr, interestRate, limits, loanTerms, rupee, splitRules } from "./format.js";
import { exactPercent, linkParts } from "./numbers.js";

const findFact = (result, prefix) => result.facts.find((f) => f.name.startsWith(prefix));

// Screen 2: one applicant. Header and alerts first, then the key numbers and FOIR,
// then the draft note beside the officer's decision, then the rules and all facts.
// Any figure can be clicked: a side panel shows its working, document, page and line.
export default function ApplicantDetail({ entry, decision, busy, onBack, onDecision, onRunLive }) {
  const result = entry.result;
  const [panelFact, setPanelFact] = useState(null);
  const openFact = (name) => setPanelFact(result.facts.find((f) => f.name === name) ?? null);
  const linked = (text) => <Linked text={text} facts={result.facts} onPick={openFact} />;
  const terms = loanTerms(result);
  const { open, passed } = splitRules(result.rules);

  return (
    <>
      <a className="back" href="#" onClick={(e) => { e.preventDefault(); onBack(); }}>&larr; All applicants</a>

      <header className="card file-header">
        <div>
          <h1>{result.applicant_name}</h1>
          <p className="meta tabular">
            {result.applicant_id}{terms && <> · Loan {terms.amount} · {terms.months} months</>}
          </p>
          <div className="origin-line">
            <OriginTag entry={entry} />
            {onRunLive && (
              <button onClick={onRunLive} disabled={busy} aria-busy={busy}>
                {busy ? <><span className="spinner" /> Running live (usually under 15 seconds)</>
                  : entry.origin === "saved" ? "Run live" : "Run live again"}
              </button>
            )}
          </div>
        </div>
        <div className="draft">
          <span className="muted small">Copilot draft</span>
          <Badge value={result.decision} large />
          <a className="jump" href="#officer" onClick={(e) => { e.preventDefault();
            document.getElementById("officer")?.scrollIntoView({ behavior: "smooth" }); }}>Go to officer decision</a>
        </div>
      </header>

      <div className="main-grid">
        <div className="main-col">
          {result.alerts.map((a) => (
            <section key={a.kind} className="alert" aria-label={a.title}>
              <h2>{display(a.title)}</h2>
              <ul>{a.lines.map((line, i) => <li key={i}>{linked(line)}</li>)}</ul>
              {a.sources.length > 0 && (
                <details>
                  <summary>Show {a.sources.length} statement line{a.sources.length > 1 ? "s" : ""}</summary>
                  {a.sources.map((s, i) => <SourceLine key={i} source={s} />)}
                </details>
              )}
            </section>
          ))}
          {result.warnings.length > 0 && <Notice title="Warnings" items={result.warnings} />}
          {result.checks.length > 0 && <Notice title="Please check" items={result.checks} />}

          <div className="stats">
            <Stat result={result} prefix="Net monthly income" label="Monthly income" sub="Median salary credit"
                  onOpen={setPanelFact} />
            <Stat result={result} prefix="Existing EMIs" label="Existing EMIs" onOpen={setPanelFact}
                  sub={(f) => (f.note ? `${f.note.split("; ").length} loan${f.note.split("; ").length > 1 ? "s" : ""} a month` : "None found")} />
            <Stat result={result} prefix="New EMI" label="New EMI" sub={interestRate(result) ? `${interestRate(result)} a year, reducing balance` : "Reducing balance"} onOpen={setPanelFact} />
            <Stat result={result} prefix="Average daily balance" label="Average balance" sub="Daily, over the statement"
                  onOpen={setPanelFact} />
          </div>

          <FoirBar result={result} onOpen={() => openFact("FOIR")} />

          <section className="card" aria-labelledby="note-title">
            <h2 id="note-title">Draft note</h2>
            <p className="note-text">{linked(result.note.text)}</p>
            <p className="provenance muted small">
              {result.note.written_by === "ai" ? "Worded by the AI; every number and rule in it was checked by code."
                : "Fixed template (the AI wording did not pass the code checks)."}
              {" "}Click an underlined figure to see where it comes from.
            </p>
            {result.suggestion && (
              <div className="suggestion">
                <b>Suggestion, not an approval.</b> FOIR is the only failed check. The largest loan that fits at the
                same tenure is <b className="tabular">{inr(result.suggestion.loan_amount)}</b> over {result.suggestion.tenure_months} months
                (EMI {inr(result.suggestion.emi)}, FOIR {exactPercent(result.suggestion.foir)}), rounded down to ₹1,000
                and rechecked against all eight rules. The officer decides whether to offer it.
              </div>
            )}
          </section>

          <section className="card" aria-labelledby="rules-title">
            <h2 id="rules-title">Policy checks</h2>
            {open.length > 0 ? (
              <ul className="rules">{open.map((r) => <RuleItem key={r.rule_id} rule={r} linked={linked} />)}</ul>
            ) : <p className="muted">No check failed.</p>}
            {passed.length > 0 && (
              <details className="section" style={{ marginTop: 12 }}>
                <summary>{passed.length} check{passed.length > 1 ? "s" : ""} passed</summary>
                <ul className="rules">{passed.map((r) => <RuleItem key={r.rule_id} rule={r} linked={linked} />)}</ul>
              </details>
            )}
          </section>

          <section className="card">
            <details className="section">
              <summary>All facts and sources</summary>
              <ul className="facts">
                {result.facts.map((f) => (
                  <li key={f.name}>
                    <span className="fact-name">{f.name}</span>
                    <span>
                      {f.value === null ? <i className="muted">{f.status}</i>
                        : f.sources.length || f.working
                          ? <button className="fig" onClick={() => setPanelFact(f)}>{display(f.value)}</button>
                          : display(f.value)}
                      {f.note && <span className="fact-note">{display(f.note)}</span>}
                    </span>
                    <span className="count">{f.sources.length ? `${f.sources.length} line${f.sources.length > 1 ? "s" : ""}` : ""}</span>
                  </li>
                ))}
              </ul>
            </details>
          </section>
        </div>

        <aside id="officer" className="card officer" aria-labelledby="officer-title">
          <OfficerDecisionForm result={result} decision={decision} onDecision={onDecision} />
        </aside>
      </div>

      {panelFact && <SourcePanel fact={panelFact} onClose={() => setPanelFact(null)} />}
    </>
  );
}

function OriginTag({ entry }) {
  const r = entry.result;
  if (entry.origin === "live") {
    return <span className="tag origin-tag live">Live result · {r.seconds} s · {r.tokens.toLocaleString("en-IN")} AI tokens</span>;
  }
  const when = display(entry.savedAt.slice(0, 10)) + entry.savedAt.slice(10);
  const about = `Real AI result of the version frozen before the final test: ${entry.version}. Opening it used no AI quota.`;
  return <span className="tag origin-tag" title={about} tabIndex={0} aria-label={`Saved result from ${when}. ${about}`}>
    Saved result · {when}</span>;
}

function Stat({ result, prefix, label, sub, onOpen }) {
  const fact = findFact(result, prefix);
  if (!fact) return null;
  const subText = typeof sub === "function" ? sub(fact) : sub;
  return (
    <button className="card stat" onClick={() => onOpen(fact)} disabled={fact.value === null}
            aria-label={`${label}: ${fact.value ? rupee(fact.value) : "not available"}. Show source.`}>
      <span className="label">{label}</span>
      <span className="value">{fact.value ? rupee(fact.value) : "Not available"}</span>
      <span className="sub">{subText}</span>
      {fact.value && <span className="open">Source and working</span>}
    </button>
  );
}

// FOIR against the limit in config.py (read from the R2 rule title). With hidden EMIs, the bar shows the part they add in red.
function FoirBar({ result, onOpen }) {
  const split = foirSplit(result);
  if (!split) return null;
  const limit = limits(result.rules).maxFoir;
  const scale = Math.max(80, Math.ceil((split.foir + 10) / 10) * 10);   // % shown at the right end
  const at = (value) => `${Math.min(value, scale) / scale * 100}%`;
  const over = split.foir > limit;
  const base = split.without ?? split.foir;
  return (
    <section className="card" aria-labelledby="foir-title">
      <div className="foir-head">
        <h2 id="foir-title">FOIR: <button className="fig" onClick={onOpen}>{split.foir.toFixed(2)}%</button></h2>
        <span className={over ? "outdated" : "muted"}>
          {over ? `Over the ${limit}% limit` : `Within the ${limit}% limit`}
        </span>
      </div>
      <p className="muted small">All EMIs, including the new one, as a share of monthly income.</p>
      <div className="foir-track" role="img"
           aria-label={`FOIR ${split.foir.toFixed(2)}%${split.without != null ? `, ${split.without.toFixed(2)}% without the hidden EMI` : ""}; limit ${limit}%`}>
        {split.without != null && <div className="foir-fill over" style={{ width: at(split.foir) }} />}
        <div className={`foir-fill ${split.without == null && over ? "over" : "base"}`} style={{ width: at(base) }} />
        <div className="foir-limit" style={{ left: at(limit) }}><span>{limit}% limit</span></div>
      </div>
      <div className="foir-scale tabular"><span>0%</span><span>{scale}%</span></div>
      {split.without != null && (
        <div className="foir-legend tabular">
          <span><i className="key base" />Without the hidden EMI: {split.without.toFixed(2)}%</span>
          <span><i className="key over" />With it: {split.foir.toFixed(2)}%</span>
        </div>
      )}
    </section>
  );
}

function RuleItem({ rule, linked }) {
  return (
    <li>
      <span className={`status ${rule.status.toLowerCase()}`}>{rule.status}</span>
      <div>
        <div className="rule-title">{rule.rule_id} · {rupee(rule.title)}</div>
        <div className="rule-detail">{linked(rule.detail)}</div>
        {rule.status !== "PASS" && <div className="leads-to">If this check fails: {rule.if_failed}</div>}
      </div>
    </li>
  );
}

function Notice({ title, items }) {
  return (
    <section className="notice" aria-label={title}>
      <h2>{title}</h2>
      <ul>{items.map((item, i) => <li key={i}>{display(item)}</li>)}</ul>
    </section>
  );
}

function Linked({ text, facts, onPick }) {
  return linkParts(text, facts).map((part, i) => (part.fact
    ? <button key={i} className="fig" onClick={() => onPick(part.fact)} title="Show source">{display(part.text)}</button>
    : <span key={i}>{display(part.text)}</span>));
}

const SHOWN_SOURCES = 3;   // longer lists stay closed until clicked

// Side panel: how a figure was worked out and the exact lines it was read from.
function SourcePanel({ fact, onClose }) {
  const closeRef = useRef(null);
  useEffect(() => {
    const opener = document.activeElement;
    closeRef.current?.focus();
    const onKey = (e) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("keydown", onKey); opener?.focus?.(); };
  }, [fact]);
  const sources = fact.sources;
  return (
    <>
      <div className="backdrop" onClick={onClose} />
      <aside className="source-panel" role="dialog" aria-modal="true" aria-labelledby="panel-title">
        <header>
          <div>
            <h2 id="panel-title">{fact.name}</h2>
            <div className="big">{fact.value ? display(fact.value) : fact.status}</div>
          </div>
          <button ref={closeRef} onClick={onClose}>Close</button>
        </header>
        <div className="body">
          {fact.note && <p className="small">{display(fact.note)}</p>}
          {fact.working && <div className="working"><b>Working</b><br />{display(fact.working)}</div>}
          {sources.length > 0 ? (
            <div>
              <h3>Read from</h3>
              {sources.slice(0, SHOWN_SOURCES).map((s, i) => <SourceLine key={i} source={s} />)}
              {sources.length > SHOWN_SOURCES && (
                <details style={{ marginTop: 8 }}>
                  <summary>Show all {sources.length} lines</summary>
                  {sources.slice(SHOWN_SOURCES).map((s, i) => <SourceLine key={i} source={s} />)}
                </details>
              )}
            </div>
          ) : <p className="muted small">Calculated from the figures above; no single document line.</p>}
        </div>
      </aside>
    </>
  );
}

function SourceLine({ source }) {
  const name = { application: "Application form", salary_slip: "Salary slip", bank_statement: "Bank statement" }[source.document]
    ?? source.document;
  return (
    <div className="source" style={{ marginTop: 8 }}>
      <span className="muted">{name}{source.page ? `, page ${source.page}` : ""}</span>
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
      <h2 id="officer-title">Officer decision</h2>
      <p className="muted small" style={{ marginTop: 4 }}>The copilot only drafts. Saved in this browser only.</p>
      <div style={{ marginTop: 16, display: "flex", flexDirection: "column", gap: 12 }}>
        {decision && (
          <div className="recorded" role="status">
            Recorded: <Badge value={decision.final_decision} />{" "}
            {decision.action === "accept" ? "draft accepted" : <>draft overridden: “{decision.reason}”</>}
            <div className="muted small">{decision.decided_at}</div>
          </div>
        )}
        {isOutdated(decision, result) && (
          <p className="outdated small">Outdated: this decision was for an earlier draft ({decision.draft_decision}).
            The file was analysed again and the draft changed. Please decide again.</p>
        )}
        {mode !== "override" ? (
          <div className="decision-actions">
            <button className="primary" onClick={() => send("accept")}>Accept draft ({result.decision})</button>
            <button onClick={() => { setMode("override"); setError(""); }}>Override</button>
          </div>
        ) : (
          <form onSubmit={(e) => { e.preventDefault(); send("override"); }}>
            <label>New decision
              <select value={finalDecision} onChange={(e) => setFinalDecision(e.target.value)}>
                <option value="">Choose...</option>
                {others.map((d) => <option key={d}>{d}</option>)}
              </select>
            </label>
            <label>Reason (at least {MIN_REASON} characters)
              <textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)}
                        placeholder="Why the draft is not right for this file" />
            </label>
            <div className="decision-actions">
              <button type="submit" className="primary">Save override</button>
              <button type="button" onClick={() => { setMode(null); setError(""); }}>Cancel</button>
            </div>
          </form>
        )}
        {error && <p className="form-error" role="alert">{error}</p>}
      </div>
    </>
  );
}
