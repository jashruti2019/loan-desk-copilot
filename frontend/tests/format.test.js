import { test } from "node:test";
import assert from "node:assert/strict";
import { counts, display, foirSplit, interestRate, limits, loanTerms, mainReason, readableDates, rupee, splitRules } from "../src/format.js";

test("rupee sign, Indian grouping kept, zero paise dropped", () => {
  assert.equal(rupee("Income Rs 58,400.00, average Rs 1,33,097.51"), "Income ₹58,400, average ₹1,33,097.51");
  assert.equal(rupee("difference +Rs 35,000.00 and -Rs 35,000.00"), "difference +₹35,000 and −₹35,000");
});

test("months and dates are readable", () => {
  assert.equal(readableDates("Needed 2026-06, 2026-07, 2026-08, 2026-09, 2026-10, 2026-11. Missing: 2026-06."),
    "Needed Jun to Nov 2026. Missing: Jun 2026.");
  assert.equal(readableDates("2026-11, 2026-12, 2027-01"), "Nov 2026 to Jan 2027");
  assert.equal(readableDates("2026-06, 2026-08"), "Jun 2026, Aug 2026");      // not consecutive: no range
  assert.equal(readableDates("2026-09-01: expected"), "1 Sep 2026: expected");
  assert.equal(display("Rs 5,000.00 since 2026-09"), "₹5,000 since Sep 2026");
});

const rule = (rule_id, status, detail = "") => ({ rule_id, status, detail });
const pass = (ids) => ids.map((id) => rule(id, "PASS"));

test("main reason: hidden EMI and FOIR (D06)", () => {
  const s = { decision: "REJECT", key_facts: { foir_percent: "53.83" },
    rules: [...pass(["R1", "R3", "R4", "R5", "R6", "R7"]), rule("R2", "FAIL", "FOIR 53.83% > 50%."),
      rule("R8", "FAIL", "Not declared: QUICKRUPEE FINTECH PVT (Rs 9,500.00 a month).")] };
  assert.equal(mainReason(s), "Hidden EMI of ₹9,500, FOIR 53.83% (limit 50%)");
});

test("main reason for each kind of failure", () => {
  const one = (r, kf = {}) => mainReason({ decision: "REFER", key_facts: kf, rules: [r] });
  assert.equal(one(rule("R7", "FAIL"), { balance_breaks: 2 }), "Possible tampering: 2 balance breaks");
  assert.equal(one(rule("R1", "FAIL"), { monthly_income: "21500.00" }), "Income ₹21,500 (minimum ₹25,000)");
  assert.equal(one(rule("R3", "FAIL"), { bounce_count: 3 }), "3 bounces (limit 2)");
  assert.equal(one(rule("R4", "FAIL"), { average_balance: "2319.57", new_emi: "4896" }),
    "Average balance ₹2,319.57 below new EMI ₹4,896");
  assert.equal(one(rule("R5", "FAIL", "Slip net pay Rs 62,000.00 vs bank salary Rs 51,200.00: 17.42% apart.")),
    "Salary slip and bank salary 17.42% apart");
  assert.equal(one(rule("R6", "FAIL", "Needed 2026-06, 2026-07. Missing: 2026-06.")), "Statement missing Jun 2026");
  assert.equal(mainReason({ decision: "REFER", key_facts: {}, rules: [rule("R1", "UNKNOWN"), rule("R2", "UNKNOWN")] }),
    "Could not check R1, R2");
});

test("main reason: more than two problems are counted, approvals say all passed", () => {
  const s = { decision: "REJECT", key_facts: { monthly_income: "20000", bounce_count: 4, foir_percent: "60" },
    rules: [rule("R1", "FAIL"), rule("R2", "FAIL"), rule("R3", "FAIL")] };
  assert.equal(mainReason(s), "Income ₹20,000 (minimum ₹25,000), FOIR 60% (limit 50%), +1 more");
  assert.equal(mainReason({ decision: "APPROVE", key_facts: { foir_percent: "23.54" }, rules: pass(["R1", "R2"]) }),
    "All checks passed, FOIR 23.54%");
});

test("loan terms come from the new EMI fact", () => {
  const result = { facts: [{ name: "New EMI (16% a year)", sources: [{ line_text: "Loan Rs 2,00,000.00 over 36 months" }] }] };
  assert.deepEqual(loanTerms(result), { amount: "₹2,00,000", months: 36 });
  assert.equal(loanTerms({ facts: [] }), null);
});

test("FOIR with and without the hidden loan", () => {
  const result = { key_facts: { foir_percent: "53.83" },
    alerts: [{ kind: "hidden_emi", lines: ["X", "FOIR with it: 53.83%; without it: 30.08%"] }] };
  assert.deepEqual(foirSplit(result), { foir: 53.83, without: 30.08 });
  assert.deepEqual(foirSplit({ key_facts: { foir_percent: "23.54" }, alerts: [] }), { foir: 23.54, without: null });
  assert.equal(foirSplit({ key_facts: { foir_percent: null }, alerts: [] }), null);
});

test("failed and unknown rules first, passed ones apart", () => {
  const { open, passed } = splitRules([rule("R1", "PASS"), rule("R2", "FAIL"), rule("R3", "UNKNOWN")]);
  assert.deepEqual(open.map((r) => r.rule_id), ["R2", "R3"]);
  assert.deepEqual(passed.map((r) => r.rule_id), ["R1"]);
});

test("counts of drafts and files waiting for the officer", () => {
  const drafts = [{ id: "D01", decision: "APPROVE", draft_id: "a" }, { id: "D02", decision: "REJECT", draft_id: "b" },
    { id: "D03", decision: "REFER", draft_id: "c" }, { id: "D04", decision: "REJECT", draft_id: "d" }];
  const decisions = { D01: { draft_id: "a" }, D02: { draft_id: "old" } };   // D02's decision is outdated
  assert.deepEqual(counts(drafts, decisions), { total: 4, APPROVE: 1, REJECT: 2, REFER: 1, waiting: 3 });
});

test("reasons keep the backend's FOIR text and read as one sentence", () => {
  assert.equal(mainReason({ decision: "APPROVE", key_facts: { foir_percent: "50.00" }, rules: pass(["R2"]) }),
    "All checks passed, FOIR 50.00%");
  const d02 = { decision: "REJECT", key_facts: { monthly_income: "21500.00", average_balance: "2319.57", new_emi: "4896" },
    rules: [rule("R1", "FAIL"), rule("R4", "FAIL")] };
  assert.equal(mainReason(d02), "Income ₹21,500 (minimum ₹25,000), average balance ₹2,319.57 below new EMI ₹4,896");
});

test("policy limits are read from the rule titles, so a change in config.py reaches the screen", () => {
  const titled = (titles) => Object.entries(titles).map(([rule_id, title]) => ({ rule_id, status: "PASS", title }));
  assert.deepEqual(limits(titled({ R1: "Net income at least Rs 25,000", R2: "FOIR at most 50%", R3: "At most 2 bounces in 6 months" })),
    { minIncome: "₹25,000", maxFoir: 50, maxBounces: 2 });
  const changed = titled({ R1: "Net income at least Rs 30,000", R2: "FOIR at most 45%", R3: "At most 1 bounces in 6 months" });
  assert.deepEqual(limits(changed), { minIncome: "₹30,000", maxFoir: 45, maxBounces: 1 });
  const result = { decision: "REJECT", rules: changed.map((r) => (r.rule_id === "R2" ? { ...r, status: "FAIL" } : r)),
    key_facts: { foir_percent: "47.10" } };
  assert.equal(mainReason(result), "FOIR 47.10% (limit 45%)");
});

test("interest rate is read from the new EMI fact name", () => {
  assert.equal(interestRate({ facts: [{ name: "New EMI (16% a year)" }] }), "16%");
  assert.equal(interestRate({ facts: [{ name: "New EMI (18.5% a year)" }] }), "18.5%");
  assert.equal(interestRate({ facts: [] }), null);
});
