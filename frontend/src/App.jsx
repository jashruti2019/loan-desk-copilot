import { useEffect, useState } from "react";
import ApplicantList from "./ApplicantList.jsx";
import ApplicantDetail from "./ApplicantDetail.jsx";

// Two screens, no router: the applicant list, and one applicant's detail.
// Results are kept here, so going back to the list does not lose them.
export default function App() {
  const [samples, setSamples] = useState([]);
  const [results, setResults] = useState({});       // applicant id -> analysis result
  const [decisions, setDecisions] = useState({});   // applicant id -> officer's latest decision
  const [openId, setOpenId] = useState(null);       // null = list screen
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/samples")
      .then((r) => r.json())
      .then(setSamples)
      .catch(() => setError("Cannot reach the server. Is the backend running on port 8000?"));
    fetch("/api/decisions").then((r) => r.json()).then(setDecisions).catch(() => {});
  }, []);

  async function analyse(id, request) {
    setBusyId(id); setError("");
    try {
      const response = await request();
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || `Server error ${response.status}`);
      const key = body.applicant_id || "upload";
      setResults((old) => ({ ...old, [key]: body }));
      setOpenId(key);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  }

  const analyseSample = (id) => analyse(id, () => fetch(`/api/analyze/sample/${id}`, { method: "POST" }));
  const analyseUpload = (form) => analyse("upload", () => fetch("/api/analyze", { method: "POST", body: form }));
  const saveDecision = (saved) => setDecisions((old) => ({ ...old, [saved.applicant_id]: saved }));

  return (
    <div className="page">
      <header>
        <h1>Loan Desk Copilot</h1>
        <p>Drafts a decision note for a personal-loan file. The credit officer makes the final decision.
          {" "}<b>Use synthetic documents only.</b></p>
      </header>
      {error && <p className="error"><b>Error:</b> {error}</p>}

      {openId && results[openId] ? (
        <ApplicantDetail result={results[openId]} decision={decisions[openId]}
                         onBack={() => setOpenId(null)} onDecision={saveDecision} />
      ) : (
        <ApplicantList samples={samples} results={results} decisions={decisions} busyId={busyId}
                       onAnalyse={analyseSample} onOpen={setOpenId} onUpload={analyseUpload}
                       onError={setError} />
      )}
    </div>
  );
}
