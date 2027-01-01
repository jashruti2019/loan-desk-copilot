import { useState } from "react";
import { counts, inr, mainReason } from "./format.js";
import { UPLOAD_FILES, uploadProblem } from "./upload.js";

const FILTERS = [["ALL", "All"], ["APPROVE", "Approve"], ["REJECT", "Reject"], ["REFER", "Refer"]];

// Screen 1: every applicant with the draft decision, its main reason and the officer's
// status. The whole row opens the file. Upload a new file below.
export default function ApplicantList({ samples, uploads, results, decisions, busyId, loading, onOpen, onUpload, onError }) {
  const [filter, setFilter] = useState("ALL");

  // A live result replaces the saved summary for that applicant.
  const rows = [
    ...samples.map((s) => {
      const live = results[s.id]?.origin === "live" ? results[s.id].result : null;
      const draft = live ?? s.summary;
      return { id: s.id, name: s.name, loan: s.loan_amount ? `${inr(s.loan_amount)} · ${s.tenure_months} mo` : "",
        draft, draftId: draft?.draft_id };
    }),
    ...uploads.map((u) => ({ id: u.applicant_id, name: u.applicant_name, loan: "Uploaded", draft: u, draftId: u.draft_id })),
  ];
  const drafted = rows.filter((r) => r.draft);
  const totals = counts(drafted.map((r) => ({ id: r.id, decision: r.draft.decision, draft_id: r.draftId })), decisions);
  const shown = rows.filter((r) => filter === "ALL" || r.draft?.decision === filter);

  return (
    <>
      <section className="intro">
        <h1>Applicants</h1>
        <p className="muted">The copilot reads each loan file, checks it against the lending policy and drafts a
          recommendation. The credit officer reviews the draft and makes the final decision.</p>
      </section>

      <div className="filters" role="group" aria-label="Show applicants">
        {FILTERS.map(([key, label]) => (
          <button key={key} aria-pressed={filter === key} onClick={() => setFilter(key)}>
            {label} <span className="count">{key === "ALL" ? totals.total : totals[key]}</span>
          </button>
        ))}
        <span className="waiting muted small tabular">Waiting for the officer: <b>{totals.waiting}</b></span>
      </div>

      <ul className="applicants card" aria-label="Applicants">
        <li className="head" aria-hidden="true">
          <span>Applicant</span><span className="loan">Loan</span><span>Draft</span><span>Main reason</span>
          <span>Officer</span>
        </li>
        {loading && <li className="empty muted">Loading applicants...</li>}
        {!loading && shown.length === 0 && <li className="empty muted">No applicants with this draft decision.</li>}
        {shown.map((r) => {
          const decision = decisions[r.id];
          const outdated = decision && r.draft && decision.draft_id !== r.draftId;
          return (
            <li key={r.id} className="row" onClick={() => onOpen(r.id)}>
              <span className="name">
                <a href={`#${r.id}`} onClick={(e) => { e.preventDefault(); e.stopPropagation(); onOpen(r.id); }}>
                  {r.name}
                </a>
                <span className="id">{r.id}</span>
              </span>
              <span className="loan tabular">{r.loan}</span>
              <span className="draft-cell">
                {busyId === r.id ? <span className="muted small"><span className="spinner" /> Opening</span>
                  : r.draft ? <Badge value={r.draft.decision} /> : <span className="muted small">Not analysed</span>}
              </span>
              <span className="reason">{r.draft ? mainReason(r.draft) : ""}</span>
              <span className="officer-cell small">
                {decision ? <OfficerStatus decision={decision} outdated={outdated} /> : <span className="muted">Waiting</span>}
              </span>
            </li>
          );
        })}
      </ul>

      <UploadCard busy={busyId === "upload"} disabled={busyId !== null} onUpload={onUpload} onError={onError} />
    </>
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
    <section className="card" aria-labelledby="upload-title">
      <h2 id="upload-title">Analyse a new file</h2>
      <p className="muted small">An application form (.json), a salary slip and a 6-month bank statement (PDF),
        4 MB in total at most. Analysed live with the AI. Synthetic documents only.</p>
      <div className="upload-boxes">
        {UPLOAD_FILES.map((f) => (
          <label key={f.name} className={`file-box ${files[f.name] ? "chosen" : ""}`}>
            <span className="title">{f.label}</span>
            <span className="file-name">{files[f.name]?.name ?? `Choose a ${f.accept} file`}</span>
            <input type="file" accept={f.accept}
                   onChange={(e) => setFiles({ ...files, [f.name]: e.target.files[0] })} />
          </label>
        ))}
      </div>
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
