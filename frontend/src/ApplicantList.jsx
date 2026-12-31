import { useState } from "react";
import { isOutdated } from "./decisions.js";
import { UPLOAD_FILES, uploadProblem } from "./upload.js";

// Screen 1: every applicant with where their file stands, plus an upload form.
export default function ApplicantList({ samples, uploads, results, decisions, busyId, onOpen, onUpload, onError }) {
  const [files, setFiles] = useState({});

  function upload() {
    const problem = uploadProblem(files);
    if (problem) { onError(problem); return; }
    const form = new FormData();
    for (const f of UPLOAD_FILES) form.append(f.name, files[f.name]);
    onUpload(form);
  }

  return (
    <>
      <h2>Applicants</h2>
      <table>
        <thead>
          <tr><th>ID</th><th>Name</th><th>Loan</th><th>Copilot draft</th><th>Officer decision</th><th></th></tr>
        </thead>
        <tbody>
          {[...samples, ...uploads.map((u) => ({ id: u.applicant_id, name: u.applicant_name, upload: true }))].map((s) => {
            const result = results[s.id]?.result;
            const decision = decisions[s.id];
            return (
              <tr key={s.id}>
                <td>{s.id}</td>
                <td>{s.name}</td>
                <td>{s.upload ? <span className="muted">uploaded</span>
                  : s.loan_amount ? <>{rupees(s.loan_amount)} / {s.tenure_months} months</> : <span className="muted">-</span>}</td>
                <td>{result ? <><Badge value={result.decision} /> <span className="muted small">{results[s.id].origin}</span></>
                  : s.saved_at ? <span className="muted">saved result ready</span>
                    : <span className="muted">not analysed</span>}</td>
                <td>{decision ? <OfficerStatus decision={decision} outdated={isOutdated(decision, result)} />
                              : <span className="muted">Pending</span>}</td>
                <td>
                  <button onClick={() => onOpen(s.id)} disabled={busyId !== null}>
                    {busyId === s.id ? "Opening..." : "Open"}
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="muted small">Open shows the saved result of the frozen version (no AI quota used).
        Inside, "Run live" analyses the documents again with the AI.</p>

      <h2>New applicant (upload, analysed live)</h2>
      <p className="muted small">An application form (.json) and two PDFs, 4 MB in total at most. Synthetic documents only.</p>
      <div className="upload">
        {UPLOAD_FILES.map((f) => (
          <label key={f.name}>{f.label} ({f.accept})
            <input type="file" accept={f.accept}
                   onChange={(e) => setFiles({ ...files, [f.name]: e.target.files[0] })} />
          </label>
        ))}
        <button onClick={upload} disabled={busyId !== null}>
          {busyId === "upload" ? "Analysing... (usually under 15 seconds)" : "Analyse uploaded files"}
        </button>
      </div>
    </>
  );
}

export function Badge({ value }) {
  return <span className={`badge ${value.toLowerCase()}`}>{value}</span>;
}

function OfficerStatus({ decision, outdated }) {
  return (
    <>
      <Badge value={decision.final_decision} />{" "}
      <span className="muted">{decision.action === "accept" ? "accepted draft" : "overrode draft"}</span>
      {outdated && <span className="outdated"> outdated: draft changed</span>}
    </>
  );
}

// Indian grouping: 500000 -> Rs 5,00,000
export function rupees(amount) {
  return `Rs ${Number(amount).toLocaleString("en-IN")}`;
}
