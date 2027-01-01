import { useEffect, useRef, useState } from "react";
import { Badge } from "./ApplicantList.jsx";
import { checkDecision, isOutdated, MIN_REASON, saveDecision } from "./decisions.js";
import { display, inr, interestRate, loanTerms, mainReason, rupee, splitRules } from "./format.js";
import { BalanceChart, FoirGauge } from "./Charts.jsx";
import { ArrowLeft, BalanceIcon, IncomeIcon, LoanIcon, RepeatIcon } from "./icons.jsx";
import { exactPercent, linkParts } from "./numbers.js";

const findFact = (result, prefix) => result.facts.find((f) => f.name.startsWith(prefix));

// Screen 2: one applicant. A header band with the draft and its main reason, then alerts,
// the FOIR gauge and key numbers, the balance chart, the draft note (the officer's decision
// stays beside it), the rules and all facts.
// Any figure can be clicked: a side panel shows its working, document, page and line.
export default function ApplicantDetail({ entry, decision, busy, onBack, onDecision, onRunLive }) {
  const result = entry.result;
  const [panelFact, setPanelFact] = useState(null);
  const openFact = (name) => setPanelFact(result.facts.find((f) => f.name === name) ?? null);
  const linked = (text) => <Linked text={text} facts={result.facts} onPick={openFact} />;
  const terms = loanTerms(result);
  const { open, passed } = splitRules(result.rules);
  const reason = mainReason(result);

  return (
    <>
      <section className="hero detail-hero">
        <div className="hero-inner">
          <a className="back" href="#" onClick={(e) => { e.preventDefault(); onBack(); }}><ArrowLeft /> All applicants</a>
          <div className="file-header">
            <div className="who">
              <span className="avatar large" aria-hidden="true">{initials(result.applicant_name)}</span>
              <div>
                <h1>{result.applicant_name}</h1>
                <p className="meta tabular">
                  {result.applicant_id}{terms && <> · Loan {terms.amount} · {terms.months} months</>}
                </p>
              </div>
            </div>
            <div className="draft">
              <span className="draft-label">Copilot draft</span>
              <Badge value={result.decision} large />
            </div>
          </div>
          {reason && <p className="hero-reason"><span className="draft-label">Main reason</span> {reason}</p>}
          <div className="origin-line">
            <OriginTag entry={entry} />
            {onRunLive && (
              <button className="on-dark" onClick={onRunLive} disabled={busy} aria-busy={busy}>
                {busy ? <><span className="spinner" /> Running live (usually under 15 seconds)</>
                  : entry.origin === "saved" ? "Run live" : "Run live again"}
              </button>
            )}
            <a className="jump" href="#officer" onClick={(e) => { e.preventDefault();
              document.getElementById("officer")?.scrollIntoView({
                behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); }}>
              Go to officer decision</a>
          </div>
        </div>
      </section>

      <main className="page">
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

            <div className="overview">
              <FoirGauge result={result} onOpen={() => openFact("FOIR")} />
              <div className="stats">
                <Stat result={result} prefix="Net monthly income" label="Monthly income" sub="Median salary credit"
                      icon={<IncomeIcon />} onOpen={setPanelFact} />
                <Stat result={result} prefix="Existing EMIs" label="Existing EMIs" icon={<RepeatIcon />} onOpen={setPanelFact}
                      sub={(f) => (f.note ? `${f.note.split("; ").length} loan${f.note.split("; ").length > 1 ? "s" : ""} a month` : "None found")} />
                <Stat result={result} prefix="New EMI" label="New EMI" icon={<LoanIcon />} onOpen={setPanelFact}
                      sub={interestRate(result) ? `${interestRate(result)} a year, reducing balance` : "Reducing balance"} />
                <Stat result={result} prefix="Average daily balance" label="Average balance" sub="Daily, over the statement"
                      icon={<BalanceIcon />} onOpen={setPanelFact} />
              </div>
            </div>

            <BalanceChart result={result} />

            <section className="card memo" aria-labelledby="note-title">
              <div className="memo-head">
                <h2 id="note-title">Draft note</h2>
                <dl className="memo-meta">
                  <div><dt>File</dt><dd>{result.applicant_id} · {result.applicant_name}</dd></div>
                  <div><dt>For</dt><dd>Credit officer</dd></div>
                  <div><dt>Draft</dt><dd><Badge value={result.decision} /></dd></div>
                </dl>
              </div>
              <p className="note-text">{linked(result.note.text)}</p>
              {result.suggestion && (
                <div className="suggestion">
                  <b>Suggestion, not an approval.</b> FOIR is the only failed check. The largest loan that fits at the
                  same tenure is <b className="tabular">{inr(result.suggestion.loan_amount)}</b> over {result.suggestion.tenure_months} months
                  (EMI {inr(result.suggestion.emi)}, FOIR {exactPercent(result.suggestion.foir)}), rounded down to ₹1,000
                  and rechecked against all eight rules. The officer decides whether to offer it.
                </div>
              )}
              <p className="provenance muted small">
                {result.note.written_by === "ai" ? "Worded by the AI; every number and rule in it was checked by code."
                  : "Fixed template (the AI wording did not pass the code checks)."}
                {" "}Click an underlined figure to see where it comes from.
              </p>
            </section>

            <section className="card" aria-labelledby="rules-title">
              <div className="card-head">
                <h2 id="rules-title">Policy checks</h2>
                <span className="muted small tabular">
                  {open.length ? `${open.length} of ${result.rules.length} need attention` : `All ${result.rules.length} passed`}
                </span>
              </div>
              <ul className="rule-tiles">
                {[...open, ...passed].map((r) => <RuleTile key={r.rule_id} rule={r} linked={linked} />)}
              </ul>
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
      </main>

      {panelFact && <SourcePanel fact={panelFact} onClose={() => setPanelFact(null)} />}
    </>
  );
}

const initials = (name = "") => name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");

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

function Stat({ result, prefix, label, sub, icon, onOpen }) {
  const fact = findFact(result, prefix);
  if (!fact) return null;
  const subText = typeof sub === "function" ? sub(fact) : sub;
  return (
    <button className="card stat" onClick={() => onOpen(fact)} disabled={fact.value === null}
            aria-label={`${label}: ${fact.value ? rupee(fact.value) : "not available"}. Show source.`}>
      <span className="label"><span className="stat-icon">{icon}</span>{label}</span>
      <span className="value">{fact.value ? rupee(fact.value) : "Not available"}</span>
      <span className="sub">{subText}</span>
      {fact.value && <span className="open">Source and working</span>}
    </button>
  );
}

// Failed and unknown checks come first, as larger tiles with what a failure leads to.
function RuleTile({ rule, linked }) {
  const open = rule.status !== "PASS";
  return (
    <li className={`rule-tile ${rule.status.toLowerCase()}${open ? " open" : ""}`}>
      <div className="rule-top">
        <span className={`status ${rule.status.toLowerCase()}`}>{rule.status}</span>
        <span className="rule-id">{rule.rule_id}</span>
      </div>
      <div className="rule-title">{rupee(rule.title)}</div>
      <div className="rule-detail">{linked(rule.detail)}</div>
      {open && <div className="leads-to">If this check fails: {rule.if_failed}</div>}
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
