import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { axisTicks, balanceChart, eventsOn, eventText, shortInr } from "../src/chart.js";

const saved = (id) => JSON.parse(readFileSync(new URL(`../../backend/saved_results/${id}.json`, import.meta.url), "utf8")).result;

test("end-of-day balance is the last statement line of each date, dates in order", () => {
  const chart = balanceChart(saved("D07"));
  const dates = chart.days.map((d) => d.date);
  assert.deepEqual(dates, [...dates].sort());
  assert.equal(new Set(dates).size, dates.length);
  assert.equal(chart.first, "2026-06-01");
  assert.equal(chart.last, "2026-11-30");
  const r = saved("D07");
  const lastOfJune1 = r.transactions.filter((t) => t.date === "2026-06-01").sort((a, b) => a.index - b.index).at(-1);
  assert.equal(chart.days[0].balance, Number(lastOfJune1.balance));
  assert.equal(chart.days[0].source.line_text, lastOfJune1.source.line_text);
});

test("D01: six salary credits, nothing flagged", () => {
  const chart = balanceChart(saved("D01"));
  assert.equal(chart.salary.length, 6);
  assert.ok(chart.salary.every((s) => s.amount === 58400));
  assert.equal(chart.hiddenEmis.length, 0);
  assert.equal(chart.bounces.length, 0);
  assert.equal(chart.tamper, null);
  assert.equal(chart.months, 6);
});

test("D06: only the undeclared lender's payments are marked, with lender and amount", () => {
  const chart = balanceChart(saved("D06"));
  assert.equal(chart.hiddenEmis.length, 6);
  assert.ok(chart.hiddenEmis.every((e) => e.lender === "QUICKRUPEE FINTECH PVT" && e.amount === 9500));
  assert.match(eventText(chart.hiddenEmis[0]), /^Undeclared loan payment: QUICKRUPEE FINTECH PVT, ₹9,500$/);
  assert.match(chart.summary, /6 undeclared loan payments to QUICKRUPEE FINTECH PVT \(₹9,500\)/);
});

test("D05: one marker per bounce (returns only, not their GST or penalty lines), matching the backend count", () => {
  const r = saved("D05");
  const chart = balanceChart(r);
  assert.equal(chart.bounces.length, r.key_facts.bounce_count);
  assert.equal(chart.bounces.length, 3);
  assert.match(chart.summary, /3 bounced payments: 5 Jul 2026/);
});

test("D07: tampering period from the first to the last balance break, each labelled", () => {
  const chart = balanceChart(saved("D07"));
  assert.deepEqual(chart.tamper.breaks, [
    { date: "2026-09-01", label: "+₹35,000, no transaction" },
    { date: "2026-10-01", label: "−₹35,000, no transaction" },
  ]);
  assert.equal(chart.tamper.from, "2026-09-01");
  assert.equal(chart.tamper.to, "2026-10-01");
  assert.deepEqual(eventsOn(chart, "2026-09-01").breaks.map((b) => b.label), ["+₹35,000, no transaction"]);
  assert.match(chart.summary, /Possible tampering between 1 Sep 2026 and 1 Oct 2026/);
});

test("D08: a 5-month statement says 5 months", () => {
  const chart = balanceChart(saved("D08"));
  assert.equal(chart.months, 5);
  assert.match(chart.summary, /over 5 months/);
});

test("no chart when the statement was not read", () => {
  assert.equal(balanceChart({ transactions: [], alerts: [], key_facts: {} }), null);
  assert.equal(balanceChart({ alerts: [], key_facts: {} }), null);
  const oneDay = [{ index: 0, date: "2026-06-01", balance: "100.00", narration: "X", label: "other" },
    { index: 1, date: "2026-06-01", balance: "90.00", narration: "Y", label: "other" }];
  assert.equal(balanceChart({ transactions: oneDay, alerts: [], key_facts: {} }), null);
});

test("the chart never changes the numbers: every balance comes from a statement line", () => {
  for (const id of ["D01", "D02", "D03", "D04", "D05", "D06", "D07", "D08", "D09", "D10"]) {
    const r = saved(id);
    const chart = balanceChart(r);
    const balances = new Set(r.transactions.map((t) => Number(t.balance)));
    assert.ok(chart.days.every((d) => balances.has(d.balance)), id);
  }
});

test("axis labels and ticks", () => {
  assert.equal(shortInr(0), "₹0");
  assert.equal(shortInr(50000), "₹50k");
  assert.equal(shortInr(150000), "₹1.5L");
  assert.equal(shortInr(-2500), "−₹2.5k");
  const ticks = axisTicks(3379, 141000);
  assert.equal(ticks[0], 0);
  assert.ok(ticks.at(-1) >= 141000);
  assert.ok(ticks.length >= 4 && ticks.length <= 7);
});
