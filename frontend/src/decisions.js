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

// "2026-12-31 18:07:05" in the officer's own time zone (toISOString would give UTC).
export function localTimestamp(date) {
  const two = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())} `
    + `${two(date.getHours())}:${two(date.getMinutes())}:${two(date.getSeconds())}`;
}

export function saveDecision(storage, result, action, finalDecision, reason, now = new Date()) {
  const error = checkDecision(result, action, finalDecision, reason);
  if (error) throw new Error(error);
  const decision = {
    applicant_id: result.applicant_id, applicant_name: result.applicant_name,
    draft_decision: result.decision, draft_id: result.draft_id,   // which draft the officer saw
    action, final_decision: finalDecision, reason: reason.trim(),
    decided_at: localTimestamp(now),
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
