// Officer decisions are kept in this browser (localStorage), not on the server:
// visitors never see each other's decisions, and Vercel keeps no files.
const KEY = "loanDeskDecisions";
export const MIN_REASON = 10;   // "ok" is not a reason

// Returns an error message, or null if the decision is valid.
export function checkDecision(result, action, finalDecision, reason) {
  if (action === "accept" && finalDecision !== result.decision)
    return "To accept, the final decision must be the draft decision.";
  if (action === "override") {
    if (finalDecision === result.decision) return "An override must choose a different decision from the draft.";
    if (reason.trim().length < MIN_REASON) return `An override needs a reason of at least ${MIN_REASON} characters.`;
  }
  return null;
}

export function loadDecisions(storage) {
  try {
    return JSON.parse(storage.getItem(KEY) || "{}");
  } catch {
    return {};
  }
}

export function saveDecision(storage, result, action, finalDecision, reason) {
  const error = checkDecision(result, action, finalDecision, reason);
  if (error) throw new Error(error);
  const decision = {
    applicant_id: result.applicant_id, applicant_name: result.applicant_name,
    draft_decision: result.decision, draft_id: result.draft_id,   // which draft the officer saw
    action, final_decision: finalDecision, reason: reason.trim(),
    decided_at: new Date().toISOString().slice(0, 19).replace("T", " "),
  };
  const all = loadDecisions(storage);
  all[result.applicant_id] = decision;
  storage.setItem(KEY, JSON.stringify(all));
  return decision;
}

// Outdated: the file was analysed again and the draft (decision, rules or key numbers) changed.
export function isOutdated(decision, result) {
  return Boolean(decision && result && decision.draft_id !== result.draft_id);
}
