import { useEffect, useState } from "react";
import ApplicantList from "./ApplicantList.jsx";
import ApplicantDetail from "./ApplicantDetail.jsx";
import { loadDecisions } from "./decisions.js";

// Two screens: the applicant list, and one applicant's detail (address #D01 or #U-...,
// so the browser's back button returns to the list).
// Results are kept here, so going back to the list does not lose them.
export default function App() {
  const [samples, setSamples] = useState([]);
  const [results, setResults] = useState({});       // applicant id -> analysis result
  const [decisions, setDecisions] = useState(() => loadDecisions(window.localStorage));  // this browser only
  const [openId, setOpenIdState] = useState(window.location.hash.slice(1) || null);   // null = list screen
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/samples")
      .then((r) => r.json())
      .then(setSamples)
      .catch(() => setError("Cannot reach the server. Is the backend running on port 8000?"));
    const onHash = () => setOpenIdState(window.location.hash.slice(1) || null);
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  function setOpenId(id) {
    window.location.hash = id || "";
    setOpenIdState(id);
  }

  // Opening #D03 directly (a link or a refresh) analyses that sample.
  useEffect(() => {
    if (openId && !results[openId] && !busyId && samples.some((s) => s.id === openId)) analyseSample(openId);
  }, [openId, samples]);

  async function analyse(id, request) {
    setBusyId(id); setError("");
    try {
      const response = await request();
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || `Server error ${response.status}`);
      const key = body.applicant_id;   // samples: D01...; uploads: a new U-... id from the server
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
  const uploads = Object.values(results).filter((r) => r.applicant_id.startsWith("U-"));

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
        <ApplicantList samples={samples} uploads={uploads} results={results} decisions={decisions} busyId={busyId}
                       onAnalyse={analyseSample} onOpen={setOpenId} onUpload={analyseUpload}
                       onError={setError} />
      )}
    </div>
  );
}
