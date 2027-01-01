import { useState } from "react";
import { counts, inr, limits, mainReason } from "./format.js";
import { UPLOAD_FILES, uploadProblem } from "./upload.js";
import { CheckIcon, FileIcon } from "./icons.jsx";
import mascot from "./assets/logo-mascot.png";

const STEPS = ["Reads documents", "Checks policy", "Drafts a note", "You decide"];

const TILES = [["ALL", "Total"], ["APPROVE", "Approve"], ["REJECT", "Reject"], ["REFER", "Refer"]];

// Screen 1: every applicant with the draft decision, its main reason, FOIR and the officer's
// status. The whole row opens the file. The summary tiles filter the list. Upload below.
export default function ApplicantList({ samples, uploads, results, decisions, busyId, loading, onOpen, onUpload, onError }) {
  const [filter, setFilter] = useState("ALL");

  // A live result replaces the saved summary for that applicant.
  const rows = [
    ...samples.map((s) => {
      const live = results[s.id]?.origin === "live" ? results[s.id].result : null;
      const draft = live ?? s.summary;
      return { id: s.id, name: s.name, loan: s.loan_amount ? inr(s.loan_amount) : "", months: s.tenure_months,
        draft, draftId: draft?.draft_id };
    }),
    ...uploads.map((u) => ({ id: u.applicant_id, name: u.applicant_name, loan: "Uploaded", draft: u, draftId: u.draft_id })),
  ];
  const drafted = rows.filter((r) => r.draft);
  const totals = counts(drafted.map((r) => ({ id: r.id, decision: r.draft.decision, draft_id: r.draftId })), decisions);
  const shown = rows.filter((r) => filter === "ALL" || r.draft?.decision === filter);
  const share = (n) => (totals.total ? `${(n / totals.total) * 100}%` : "0%");

  return (
    <>
      <section className="hero">
        <div className="hero-inner">
          <div className="welcome">
            <div className="welcome-text">
              <h1>Every loan decision, backed by proof</h1>
              <p className="hero-lead">The copilot reads the documents, checks 8 policy rules and drafts a decision.
                You make the final call.</p>
              <ol className="how-steps">
                {STEPS.map((step, i) => <li key={step}><span className="how-no" aria-hidden="true">{i + 1}</span>{step}</li>)}
              </ol>
            </div>
            <img className="mascot" src={mascot} alt="" />
          </div>
          <div className="tiles" role="group" aria-label="Show applicants">
            {TILES.map(([key, label]) => (
              <button key={key} className={`tile ${key.toLowerCase()}`} aria-pressed={filter === key}
                      onClick={() => setFilter(key)}>
                <span className="tile-label">{key !== "ALL" && <i className="dot" aria-hidden="true" />}{label}</span>
                <span className="tile-value tabular">{key === "ALL" ? totals.total : totals[key]}</span>
                <span className="tile-sub">{filter === key ? "Showing" : key === "ALL" ? "Show all" : "Show only these"}</span>
              </button>
            ))}
          </div>
          {totals.total > 0 && (
            <div className="split" role="img"
                 aria-label={`${totals.APPROVE} approve, ${totals.REJECT} reject, ${totals.REFER} refer`}>
              <span className="approve" style={{ width: share(totals.APPROVE) }} />
              <span className="reject" style={{ width: share(totals.REJECT) }} />
              <span className="refer" style={{ width: share(totals.REFER) }} />
            </div>
          )}
          <p className="hero-meta tabular">Waiting for the officer: <b>{totals.waiting}</b> of {totals.total}</p>
        </div>
      </section>

      <main className="page">
        <section className="card list-card" aria-labelledby="list-title">
        <h2 id="list-title" className="list-title">Applicants</h2>
        <ul className="applicants" aria-labelledby="list-title">
          <li className="head" aria-hidden="true">
            <span /><span>Applicant</span><span>Loan</span><span>Draft</span><span>Main reason</span>
            <span>FOIR</span><span>Officer</span>
          </li>
          {loading && <li className="empty muted">Loading applicants...</li>}
          {!loading && shown.length === 0 && <li className="empty muted">No applicants with this draft decision.</li>}
          {shown.map((r) => {
            const decision = decisions[r.id];
            const outdated = decision && r.draft && decision.draft_id !== r.draftId;
            return (
              <li key={r.id} className="row" onClick={() => onOpen(r.id)}>
                <span className="avatar" aria-hidden="true">{initials(r.name)}</span>
                <span className="name">
                  <a href={`#${r.id}`} onClick={(e) => { e.preventDefault(); e.stopPropagation(); onOpen(r.id); }}>
                    {r.name}
                  </a>
                  <span className="id">{r.id}</span>
                </span>
                <span className="loan tabular">{r.loan}{r.months ? <span className="sub">{r.months} months</span> : null}</span>
                <span className="draft-cell">
                  {busyId === r.id ? <span className="muted small"><span className="spinner" /> Opening</span>
                    : r.draft ? <Badge value={r.draft.decision} /> : <span className="muted small">Not analysed</span>}
                </span>
                <span className="reason">{r.draft ? mainReason(r.draft) : ""}</span>
                <span className="foir-cell">{r.draft && <MiniFoir draft={r.draft} />}</span>
                <span className="officer-cell small">
                  {decision ? <OfficerStatus decision={decision} outdated={outdated} /> : <span className="waiting-tag">Waiting</span>}
                </span>
              </li>
            );
          })}
        </ul>
        </section>

        <UploadCard busy={busyId === "upload"} disabled={busyId !== null} onUpload={onUpload} onError={onError} />
      </main>
    </>
  );
}

const initials = (name = "") => name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");

// FOIR against the policy limit on a 0-80% scale, with the number written next to it.
function MiniFoir({ draft }) {
  const value = draft.key_facts?.foir_percent;
  if (value == null) return <span className="muted small">Not known</span>;
  const limit = limits(draft.rules).maxFoir;
  const scale = Math.max(80, Math.ceil((Number(value) + 10) / 10) * 10);
  const at = (v) => `${Math.min(Number(v), scale) / scale * 100}%`;
  const over = Number(value) > limit;
  return (
    <span className="mini-foir">
      <span className={`mini-value tabular ${over ? "over" : ""}`}>{value}%</span>
      <span className="visually-hidden">FOIR, limit {limit}%{over ? ", over the limit" : ""}</span>
      <span className="mini-track" aria-hidden="true">
        <span className={`mini-fill ${over ? "over" : ""}`} style={{ width: at(value) }} />
        <span className="mini-limit" style={{ left: at(limit) }} />
      </span>
    </span>
  );
}

function UploadCard({ busy, disabled, onUpload, onError }) {
  const [files, setFiles] = useState({});

  function upload() {
    const problem = uploadProblem(files);
    if (problem) { onError(problem); return; }
    const form = new FormData();
    for (const f of UPLOAD_FILES) form.append(f.name, files[f.name]);
    onUpload(form);
  }

  return (
    <section className="card upload-card" aria-labelledby="upload-title">
      <div className="card-head">
        <h2 id="upload-title">Analyse a new file</h2>
        <span className="muted small">Synthetic documents only</span>
      </div>
      <p className="muted small upload-help">An application form (.json), a salary slip and a 6-month bank statement (PDF),
        4 MB in total at most. Analysed live with the AI.</p>
      <ol className="upload-steps">
        {UPLOAD_FILES.map((f, i) => (
          <li key={f.name}>
            <label className={`file-box ${files[f.name] ? "chosen" : ""}`}>
              <span className="step-no" aria-hidden="true">{files[f.name] ? <CheckIcon /> : i + 1}</span>
              <FileIcon kind={f.accept === ".json" ? "json" : "pdf"} />
              <span className="file-text">
                <span className="title">{f.label}</span>
                <span className="file-name">{files[f.name]?.name ?? `Choose a ${f.accept} file`}</span>
              </span>
              <input type="file" accept={f.accept}
                     onChange={(e) => setFiles({ ...files, [f.name]: e.target.files[0] })} />
            </label>
          </li>
        ))}
      </ol>
      <div className="upload-actions">
        <button className="primary" onClick={upload} disabled={disabled}>
          {busy ? <><span className="spinner" /> Analysing (usually under 15 seconds)</> : "Analyse files"}
        </button>
        <span className="downloads">
          <span className="muted">Download sample files (D01):</span>
          <a href="/api/sample-file/D01/application.json" download>application.json</a>
          <a href="/api/sample-file/D01/salary_slip.pdf" download>salary_slip.pdf</a>
          <a href="/api/sample-file/D01/bank_statement.pdf" download>bank_statement.pdf</a>
        </span>
      </div>
    </section>
  );
}

export function Badge({ value, large = false }) {
  return <span className={`badge ${value.toLowerCase()}${large ? " large" : ""}`}>{value}</span>;
}

function OfficerStatus({ decision, outdated }) {
  return (
    <>
      <Badge value={decision.final_decision} />{" "}
      <span className="muted">{decision.action === "accept" ? "accepted" : "overridden"}</span>
      {outdated && <span className="outdated"> · outdated</span>}
    </>
  );
}
