import { useEffect, useState } from "react";

// One very plain screen: pick a sample or upload files, then see facts, rules and the draft note.
export default function App() {
  const [samples, setSamples] = useState([]);
  const [sampleId, setSampleId] = useState("");
  const [files, setFiles] = useState({ application: null, salary_slip: null, bank_statement: null });
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetch("/api/samples")
      .then((r) => r.json())
      .then((list) => { setSamples(list); if (list.length) setSampleId(list[0].id); })
      .catch(() => setError("Cannot reach the server. Is the backend running on port 8000?"));
  }, []);

  async function run(request) {
    setBusy(true); setError(""); setResult(null);
    try {
      const response = await request();
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || `Server error ${response.status}`);
      setResult(body);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const analyseSample = () => run(() => fetch(`/api/analyze/sample/${sampleId}`, { method: "POST" }));

  const analyseUpload = () => {
    const form = new FormData();
    for (const [name, file] of Object.entries(files)) {
      if (!file) { setError(`Please choose the ${name.replace("_", " ")} file.`); return; }
      form.append(name, file);
    }
    run(() => fetch("/api/analyze", { method: "POST", body: form }));
  };

  return (
    <div style={{ fontFamily: "sans-serif", maxWidth: 1000, margin: "20px auto", padding: "0 12px" }}>
      <h1>Loan Desk Copilot</h1>
      <p>Drafts a decision note for a personal-loan file. The credit officer makes the final decision.</p>
      <p><b>Use synthetic documents only.</b></p>

      <h2>1. Choose a sample applicant</h2>
      <select value={sampleId} onChange={(e) => setSampleId(e.target.value)}>
        {samples.map((s) => (
          <option key={s.id} value={s.id}>{s.id} - {s.name} - Rs {s.loan_amount} / {s.tenure_months} months</option>
        ))}
      </select>{" "}
      <button onClick={analyseSample} disabled={busy || !sampleId}>Analyse sample</button>

      <h2>or upload files</h2>
      {["application", "salary_slip", "bank_statement"].map((name) => (
        <div key={name}>
          {name.replace("_", " ")} ({name === "application" ? ".json" : ".pdf"}):{" "}
          <input type="file" accept={name === "application" ? ".json" : ".pdf"}
                 onChange={(e) => setFiles({ ...files, [name]: e.target.files[0] })} />
        </div>
      ))}
      <button onClick={analyseUpload} disabled={busy}>Analyse uploaded files</button>

      {busy && <p>Working... (reading documents and asking the AI, usually under a minute)</p>}
      {error && <p style={{ color: "darkred" }}><b>Error:</b> {error}</p>}
      {result && <Result result={result} />}
    </div>
  );
}

function Result({ result }) {
  return (
    <div>
      <h2>Draft recommendation for {result.applicant_name}: {result.decision}</h2>
      <p>Time: {result.seconds} s. AI tokens used: {result.tokens}.</p>

      {result.warnings.length > 0 && (
        <>
          <h3>Warnings</h3>
          <ul>{result.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>
        </>
      )}

      {result.checks.length > 0 && (
        <>
          <h3>Please check</h3>
          <ul>{result.checks.map((c, i) => <li key={i}>{c}</li>)}</ul>
        </>
      )}

      <h3>Draft note ({result.note.written_by === "ai" ? "worded by AI, checked by code" : "fixed template"})</h3>
      <p style={{ border: "1px solid #999", padding: 10 }}>{result.note.text}</p>
      {result.note.check_problems.length > 0 && (
        <p><small>AI note not used because: {result.note.check_problems.join("; ")}</small></p>
      )}

      <h3>Policy findings</h3>
      <table border="1" cellPadding="4" style={{ borderCollapse: "collapse" }}>
        <thead><tr><th>Rule</th><th>Result</th><th>If failed</th><th>Detail</th></tr></thead>
        <tbody>
          {result.rules.map((r) => (
            <tr key={r.rule_id}>
              <td>{r.rule_id} {r.title}</td><td><b>{r.status}</b></td><td>{r.if_failed}</td><td>{r.detail}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>Facts</h3>
      <table border="1" cellPadding="4" style={{ borderCollapse: "collapse" }}>
        <thead><tr><th>Fact</th><th>Value</th><th>Sources (document, page, line)</th></tr></thead>
        <tbody>
          {result.facts.map((f) => (
            <tr key={f.name}>
              <td>{f.name}</td>
              <td>{f.value ?? <i>{f.status}</i>}{f.note && <div><small>{f.note}</small></div>}</td>
              <td><small>{f.sources.map((s, i) => (
                <div key={i}>{s.document}{s.page ? ` p.${s.page}` : ""}: {s.line_text}</div>
              ))}</small></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
