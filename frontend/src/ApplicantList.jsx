import { useState } from "react";
import { isOutdated } from "./decisions.js";

const FILES = [
  { name: "application", label: "Application form", accept: ".json" },
  { name: "salary_slip", label: "Salary slip", accept: ".pdf" },
  { name: "bank_statement", label: "Bank statement (6 months)", accept: ".pdf" },
];

// Screen 1: every applicant with where their file stands, plus an upload form.
export default function ApplicantList({ samples, uploads, results, decisions, busyId, onAnalyse, onOpen, onUpload, onError }) {
  const [files, setFiles] = useState({});

  function upload() {
    const form = new FormData();
    for (const f of FILES) {
      if (!files[f.name]) { onError(`Please choose the ${f.label.toLowerCase()} file.`); return; }
      form.append(f.name, files[f.name]);
    }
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
            const result = results[s.id];
            const decision = decisions[s.id];
            return (
              <tr key={s.id}>
                <td>{s.id}</td>
                <td>{s.name}</td>
                <td>{s.upload ? <span className="muted">uploaded</span> : <>{rupees(s.loan_amount)} / {s.tenure_months} months</>}</td>
                <td>{result ? <Badge value={result.decision} /> : <span className="muted">Not analysed</span>}</td>
                <td>{decision ? <OfficerStatus decision={decision} outdated={isOutdated(decision, result)} />
                              : <span className="muted">Pending</span>}</td>
                <td>
                  {result
                    ? <button onClick={() => onOpen(s.id)}>Open</button>
                    : <button onClick={() => onAnalyse(s.id)} disabled={busyId !== null}>
                        {busyId === s.id ? "Analysing..." : "Analyse"}
                      </button>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {busyId && <p className="muted">Reading the documents and asking the AI. This usually takes under 15 seconds.</p>}

      <h2>New applicant (upload)</h2>
      <div className="upload">
        {FILES.map((f) => (
          <label key={f.name}>{f.label} ({f.accept})
            <input type="file" accept={f.accept}
                   onChange={(e) => setFiles({ ...files, [f.name]: e.target.files[0] })} />
          </label>
        ))}
        <button onClick={upload} disabled={busyId !== null}>
          {busyId === "upload" ? "Analysing..." : "Analyse uploaded files"}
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
