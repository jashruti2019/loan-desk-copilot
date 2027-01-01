// How results are shown on screen: rupee sign, readable months, short reasons.
// These only change how text looks; every number comes from the backend unchanged.

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// "Rs 58,400.00" -> "₹58,400"; "Rs 1,33,097.51" keeps its paise; "-Rs 5.00" -> "−₹5".
export function rupee(text) {
  return text.replace(/([+-]?)Rs\s?([\d,]+)(\.\d{1,2})?/g, (_, sign, digits, paise) =>
    `${sign === "-" ? "−" : sign}₹${digits}${paise && !/^\.0+$/.test(paise) ? paise : ""}`);
}

const monthName = (ym) => `${MONTHS[Number(ym.slice(5, 7)) - 1]} ${ym.slice(0, 4)}`;
const monthIndex = (ym) => Number(ym.slice(0, 4)) * 12 + Number(ym.slice(5, 7));

// "2026-09-01" -> "1 Sep 2026"; "2026-06, 2026-07, ..., 2026-11" -> "Jun to Nov 2026".
export function readableDates(text) {
  const withDays = text.replace(/\b(\d{4})-(\d{2})-(\d{2})\b/g,
    (_, y, m, d) => `${Number(d)} ${MONTHS[Number(m) - 1]} ${y}`);
  return withDays.replace(/\b\d{4}-\d{2}(?:, \d{4}-\d{2})*\b/g, (list) => {
    const months = list.split(", ");
    if (months.length === 1) return monthName(months[0]);
    const consecutive = months.every((m, i) => i === 0 || monthIndex(m) === monthIndex(months[i - 1]) + 1);
    if (!consecutive) return months.map(monthName).join(", ");
    const [first, last] = [months[0], months[months.length - 1]];
    return first.slice(0, 4) === last.slice(0, 4)
      ? `${MONTHS[Number(first.slice(5, 7)) - 1]} to ${monthName(last)}`
      : `${monthName(first)} to ${monthName(last)}`;
  });
}

export const display = (text) => readableDates(rupee(text));

// Policy limits, read from the rule titles the backend builds from config.py.
// Defaults are the current policy, for results without titles.
export function limits(rules = []) {
  const title = (id) => rules.find((r) => r.rule_id === id)?.title ?? "";
  const income = title("R1").match(/Rs ([\d,]+)/);
  const foir = title("R2").match(/at most ([\d.]+)%/);
  const bounces = title("R3").match(/At most (\d+) bounces/);
  return {
    minIncome: income ? `₹${income[1]}` : "₹25,000",
    maxFoir: foir ? Number(foir[1]) : 50,
    maxBounces: bounces ? Number(bounces[1]) : 2,
  };
}

// A plain number from the backend ("21500.00") in Indian format with the rupee sign.
export const inr = (value) => `₹${Number(value).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
const pct = (value) => `${value}%`;   // as the backend wrote it, e.g. "50.00%"

// The main reason for the draft decision in a few words, for the applicant list.
// Input: {decision, rules: [{rule_id, status, detail}], key_facts}; a full result also works.
export function mainReason({ decision, rules, key_facts: kf }) {
  const limit = limits(rules);
  const failed = (id) => rules.some((r) => r.rule_id === id && r.status === "FAIL");
  const detail = (id) => rules.find((r) => r.rule_id === id)?.detail ?? "";
  const reasons = [];
  if (failed("R7")) {
    reasons.push(kf.balance_breaks ? `Possible tampering: ${kf.balance_breaks} balance breaks`
      : "Possible tampering: balance does not add up");
  }
  if (failed("R8")) {
    const amounts = [...detail("R8").matchAll(/\(Rs ([\d,.]+) a month\)/g)].map((m) => rupee(`Rs ${m[1]}`));
    reasons.push(amounts.length === 1 ? `Hidden EMI of ${amounts[0]}`
      : `${amounts.length} hidden EMIs (${amounts.join(" + ")} a month)`);
  }
  if (failed("R5")) {
    const gap = detail("R5").match(/([\d.]+)% apart/);
    reasons.push(gap ? `Salary slip and bank salary ${gap[1]}% apart` : "Salary slip does not match bank salary");
  }
  if (failed("R6")) {
    const missing = detail("R6").match(/Missing: (.*?)\.?$/);
    reasons.push(missing ? `Statement missing ${readableDates(missing[1])}` : "Statement months missing");
  }
  if (failed("R1")) reasons.push(`Income ${inr(kf.monthly_income)} (minimum ${limit.minIncome})`);
  if (failed("R2")) reasons.push(`FOIR ${pct(kf.foir_percent)} (limit ${limit.maxFoir}%)`);
  if (failed("R3")) reasons.push(`${kf.bounce_count} bounces (limit ${limit.maxBounces})`);
  if (failed("R4")) reasons.push(`Average balance ${inr(kf.average_balance)} below new EMI ${inr(kf.new_emi)}`);
  const unknown = rules.filter((r) => r.status === "UNKNOWN").map((r) => r.rule_id);
  if (unknown.length) {
    reasons.push(unknown.length <= 3 ? `Could not check ${unknown.join(", ")}` : `${unknown.length} checks could not be made`);
  }
  if (!reasons.length) return decision === "APPROVE" ? `All checks passed, FOIR ${pct(kf.foir_percent)}` : "";
  const lower = (r) => (/^[A-Z][a-z]/.test(r) ? r[0].toLowerCase() + r.slice(1) : r);   // "FOIR" stays
  const shown = reasons.slice(0, 2).map((r, i) => (i ? lower(r) : r));
  return shown.join(", ") + (reasons.length > 2 ? `, +${reasons.length - 2} more` : "");
}

// "16%" from the new EMI fact name ("New EMI (16% a year)"), which the backend builds from config.py.
export function interestRate(result) {
  const match = result.facts.find((f) => f.name.startsWith("New EMI"))?.name.match(/\(([\d.]+%) a year\)/);
  return match ? match[1] : null;
}

// {amount: "₹2,00,000", months: 36} from the new EMI fact's source line, or null.
export function loanTerms(result) {
  const fact = result.facts.find((f) => f.name.startsWith("New EMI"));
  const match = fact?.sources?.[0]?.line_text.match(/Loan Rs ([\d,]+)(?:\.\d+)? over (\d+) months/);
  return match ? { amount: `₹${match[1]}`, months: Number(match[2]) } : null;
}

// FOIR, and FOIR without the hidden loans when the statement has undeclared EMIs.
export function foirSplit(result) {
  if (result.key_facts.foir_percent == null) return null;
  const line = result.alerts.find((a) => a.kind === "hidden_emi")?.lines.join(" ") ?? "";
  const without = line.match(/without (?:it|them): ([\d.]+)%/);
  return { foir: Number(result.key_facts.foir_percent), without: without ? Number(without[1]) : null };
}

export function splitRules(rules) {
  return { open: rules.filter((r) => r.status !== "PASS"), passed: rules.filter((r) => r.status === "PASS") };
}

// drafts: [{id, decision, draft_id}]; waiting = no officer decision yet, or one for an older draft.
export function counts(drafts, decisions) {
  const result = { total: drafts.length, APPROVE: 0, REJECT: 0, REFER: 0, waiting: 0 };
  for (const d of drafts) {
    result[d.decision] += 1;
    if (!decisions[d.id] || decisions[d.id].draft_id !== d.draft_id) result.waiting += 1;
  }
  return result;
}
