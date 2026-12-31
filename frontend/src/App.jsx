import { useEffect, useState } from "react";
import ApplicantList from "./ApplicantList.jsx";
import ApplicantDetail from "./ApplicantDetail.jsx";
import { loadDecisions } from "./decisions.js";

// Two screens: the applicant list, and one applicant's detail (address #D01 or #U-...,
// so the browser's back button returns to the list).
// Opening a sample shows its SAVED result (real AI result of the frozen version; no AI
// quota used). "Run live" analyses it again with the AI. Uploads are always live.
export default function App() {
  const [samples, setSamples] = useState([]);
  const [results, setResults] = useState({});       // applicant id -> {result, origin: "saved"|"live", savedAt}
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
    setError("");
  }

  // Opening #D03 directly (a link or a refresh) opens that sample's saved result.
  useEffect(() => {
    if (openId && !results[openId] && !busyId && samples.some((s) => s.id === openId)) openSample(openId);
  }, [openId, samples]);

  async function request(id, call, toEntry) {
    setBusyId(id); setError("");
    try {
      const response = await call();
      const body = await response.json().catch(() => ({}));
      if (!response.ok) {
        const detail = typeof body.detail === "string" ? body.detail : `Server error ${response.status}`;
        throw new Error(response.status === 413 && !body.detail ? "The files are too large (limit 4 MB in total)." : detail);
      }
      const entry = toEntry(body);
      setResults((old) => ({ ...old, [entry.result.applicant_id]: entry }));
      setOpenId(entry.result.applicant_id);
    } catch (e) {
      setError(e.message === "Failed to fetch" ? "Cannot reach the server." : e.message);
    } finally {
      setBusyId(null);
    }
  }

  const openSample = (id) => (results[id] ? setOpenId(id)
    : request(id, () => fetch(`/api/saved/${id}`),
      (body) => ({ result: body.result, origin: "saved", savedAt: body.saved_at, version: body.version })));
  const runLive = (id) => request(id, () => fetch(`/api/analyze/sample/${id}`, { method: "POST" }),
    (body) => ({ result: body, origin: "live" }));
  const analyseUpload = (form) => request("upload", () => fetch("/api/analyze", { method: "POST", body: form }),
    (body) => ({ result: body, origin: "live" }));
  const saveDecision = (saved) => setDecisions((old) => ({ ...old, [saved.applicant_id]: saved }));
  const uploads = Object.values(results).map((e) => e.result).filter((r) => r.applicant_id.startsWith("U-"));
  const isSample = (id) => samples.some((s) => s.id === id && s.live);   // live needs the sample files

  return (
    <div className="page">
      <header>
        <h1>Loan Desk Copilot</h1>
        <p>Drafts a decision note for a personal-loan file. The credit officer makes the final decision.
          {" "}<b>Use synthetic documents only.</b></p>
      </header>
      {error && <p className="error"><b>Error:</b> {error}</p>}

      {openId && results[openId] ? (
        <ApplicantDetail entry={results[openId]} decision={decisions[openId]} busy={busyId === openId}
                         onBack={() => setOpenId(null)} onDecision={saveDecision}
                         onRunLive={isSample(openId) ? () => runLive(openId) : null} />
      ) : (
        <ApplicantList samples={samples} uploads={uploads} results={results} decisions={decisions} busyId={busyId}
                       onOpen={openSample} onUpload={analyseUpload} onError={setError} />
      )}
    </div>
  );
}
