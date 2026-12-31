// Run with: npm test (Node's built-in test runner, no extra packages)
import { test } from "node:test";
import assert from "node:assert/strict";
import { checkDecision, isOutdated, loadDecisions, saveDecision } from "../src/decisions.js";

function fakeStorage() {
  const data = {};
  return { getItem: (k) => data[k] ?? null, setItem: (k, v) => { data[k] = String(v); } };
}

const result = { applicant_id: "D01", applicant_name: "Meera Joshi", decision: "APPROVE", draft_id: "abc" };

test("accept keeps the draft decision", () => {
  assert.equal(checkDecision(result, "accept", "APPROVE", ""), null);
  assert.match(checkDecision(result, "accept", "REJECT", ""), /accept/i);
});

test("override needs a different decision and a reason of 10+ characters", () => {
  assert.match(checkDecision(result, "override", "APPROVE", "Long enough reason"), /different/);
  assert.match(checkDecision(result, "override", "REFER", "   ok    "), /reason/);
  assert.equal(checkDecision(result, "override", "REFER", "Employer letter needed"), null);
});

test("decisions are kept per applicant in this browser only", () => {
  const storage = fakeStorage();
  saveDecision(storage, result, "accept", "APPROVE", "");
  saveDecision(storage, { ...result, applicant_id: "U-1234" }, "override", "REFER", "Needs the March slip");
  const saved = loadDecisions(storage);
  assert.equal(saved.D01.final_decision, "APPROVE");
  assert.equal(saved["U-1234"].reason, "Needs the March slip");
  assert.equal(saved.D01.draft_id, "abc");
});

test("a decision is outdated when the file is analysed again and the draft changed", () => {
  const storage = fakeStorage();
  const saved = saveDecision(storage, result, "accept", "APPROVE", "");
  assert.equal(isOutdated(saved, result), false);
  assert.equal(isOutdated(saved, { ...result, draft_id: "changed" }), true);
  assert.equal(isOutdated(saved, null), false);   // not analysed in this visit: nothing to compare
});

test("broken storage gives no decisions instead of crashing", () => {
  const storage = fakeStorage();
  storage.setItem("loanDeskDecisions", "{not json");
  assert.deepEqual(loadDecisions(storage), {});
});

test("decision time is the officer's local time, not UTC", async () => {
  const { localTimestamp } = await import("../src/decisions.js");
  assert.equal(localTimestamp(new Date(2026, 11, 31, 18, 7, 5)), "2026-12-31 18:07:05");   // built in local time
  const saved = saveDecision(fakeStorage(), result, "accept", "APPROVE", "", new Date(2026, 0, 2, 9, 4, 0));
  assert.equal(saved.decided_at, "2026-01-02 09:04:00");
});
