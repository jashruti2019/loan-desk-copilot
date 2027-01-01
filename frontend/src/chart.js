// Data for the "Bank balance" chart, built only from what the result already holds:
// the statement lines the backend read (result.transactions), the undeclared lenders it
// found (key_facts.undeclared_emis) and the tampering alert's balance breaks.
// Nothing here changes a number or a decision; it only arranges them for drawing.
import { inr, readableDates, rupee } from "./format.js";

// Same words the backend uses to tell a bounce charge from the returned payment itself
// (backend/app/calculations.py, CHARGE_WORDS). Only returns are marked, one per bounce.
const CHARGE_WORDS = /\b(GST|IGST|CGST|SGST|PENALTY|FEE|FEES)\b/;

const day = (date) => readableDates(date);          // "2026-09-01" -> "1 Sep 2026"

// Returns null when there is nothing to draw (statement not read, or fewer than 2 days).
export function balanceChart(result) {
  const lines = (result.transactions ?? []).filter((t) => t.date && t.balance != null && t.balance !== "");
  if (lines.length === 0) return null;

  // End-of-day balance: the last line of each date, in statement order.
  const byDate = new Map();
  for (const t of [...lines].sort((a, b) => a.index - b.index)) {
    if (!byDate.has(t.date)) byDate.set(t.date, []);
    byDate.get(t.date).push(t);
  }
  const days = [...byDate.entries()]
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
    .map(([date, txs]) => {
      const last = txs[txs.length - 1];
      return { date, balance: Number(last.balance), source: last.source ?? null, count: txs.length };
    });
  if (days.length < 2) return null;

  const undeclared = new Set(result.key_facts?.undeclared_emis ?? []);
  const salary = lines.filter((t) => t.label === "salary")
    .map((t) => ({ kind: "salary", date: t.date, amount: Number(t.credit), source: t.source ?? null }));
  const hiddenEmis = lines.filter((t) => t.label === "emi" && t.lender && undeclared.has(t.lender))
    .map((t) => ({ kind: "hidden_emi", date: t.date, amount: Number(t.debit), lender: t.lender, source: t.source ?? null }));
  const bounces = lines.filter((t) => t.label === "bounce" && !CHARGE_WORDS.test(t.narration.toUpperCase()))
    .map((t) => ({ kind: "bounce", date: t.date, amount: Number(t.debit), source: t.source ?? null }));

  const breaks = [];
  for (const alert of result.alerts ?? []) {
    if (alert.kind !== "tampering") continue;
    for (const text of alert.lines) {
      const m = text.match(/^(\d{4}-\d{2}-\d{2}):.*difference ([+-])Rs ([\d,]+(?:\.\d+)?)/);
      if (m) breaks.push({ date: m[1], label: `${rupee(`${m[2]}Rs ${m[3]}`)}, no transaction` });
    }
  }
  breaks.sort((a, b) => (a.date < b.date ? -1 : 1));
  const tamper = breaks.length ? { from: breaks[0].date, to: breaks[breaks.length - 1].date, breaks } : null;

  const balances = days.map((d) => d.balance);
  const months = result.key_facts?.months_covered?.length || new Set(days.map((d) => d.date.slice(0, 7))).size;
  const chart = {
    days, salary, hiddenEmis, bounces, tamper, months,
    min: Math.min(...balances), max: Math.max(...balances),
    first: days[0].date, last: days[days.length - 1].date,
  };
  chart.summary = chartSummary(chart);
  return chart;
}

// Everything that happened on one date, for the tooltip.
export function eventsOn(chart, date) {
  const events = [...chart.salary, ...chart.hiddenEmis, ...chart.bounces].filter((e) => e.date === date);
  const breaks = chart.tamper?.breaks.filter((b) => b.date === date) ?? [];
  return { events, breaks };
}

export function eventText(event) {
  if (event.kind === "salary") return `Salary credit ${inr(event.amount)}`;
  if (event.kind === "hidden_emi") return `Undeclared loan payment: ${event.lender}, ${inr(event.amount)}`;
  return `Bounced payment ${inr(event.amount)}`;
}

// One short paragraph for screen readers: the same facts the chart shows.
export function chartSummary(chart) {
  const at = (value) => chart.days.find((d) => d.balance === value).date;
  const parts = [
    `End-of-day balance over ${chart.months} month${chart.months === 1 ? "" : "s"}, from ${inr(chart.days[0].balance)} on ${day(chart.first)}`
      + ` to ${inr(chart.days[chart.days.length - 1].balance)} on ${day(chart.last)};`
      + ` lowest ${inr(chart.min)} on ${day(at(chart.min))}, highest ${inr(chart.max)} on ${day(at(chart.max))}.`,
  ];
  if (chart.salary.length) parts.push(`${chart.salary.length} salary credit${chart.salary.length > 1 ? "s" : ""}.`);
  const lenders = [...new Set(chart.hiddenEmis.map((e) => e.lender))];
  for (const lender of lenders) {
    const paid = chart.hiddenEmis.filter((e) => e.lender === lender);
    const amounts = [...new Set(paid.map((e) => inr(e.amount)))].join(" or ");
    parts.push(`${paid.length} undeclared loan payment${paid.length > 1 ? "s" : ""} to ${lender} (${amounts}).`);
  }
  if (chart.bounces.length) {
    parts.push(`${chart.bounces.length} bounced payment${chart.bounces.length > 1 ? "s" : ""}: `
      + chart.bounces.map((b) => day(b.date)).join(", ") + ".");
  }
  if (chart.tamper) {
    parts.push(`Possible tampering between ${day(chart.tamper.from)} and ${day(chart.tamper.to)}: `
      + chart.tamper.breaks.map((b) => `${b.label} on ${day(b.date)}`).join("; ") + ".");
  }
  return parts.join(" ");
}

// Short rupee labels for the axis: ₹0, ₹50k, ₹1L, ₹1.5L.
export function shortInr(value) {
  if (value === 0) return "₹0";
  const sign = value < 0 ? "−" : "";
  const v = Math.abs(value);
  if (v >= 100000) return `${sign}₹${Number((v / 100000).toFixed(2))}L`;
  if (v >= 1000) return `${sign}₹${Number((v / 1000).toFixed(1))}k`;
  return `${sign}₹${Math.round(v)}`;
}

// Round axis ticks from min to max (min is at most 0 so the line sits on a true zero).
export function axisTicks(min, max, count = 4) {
  const low = Math.min(0, min);
  const span = Math.max(max - low, 1);
  const raw = span / count;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((s) => s * power).find((s) => s >= raw);
  const start = Math.floor(low / step) * step;
  const ticks = [start];
  while (ticks[ticks.length - 1] < max) ticks.push(ticks[ticks.length - 1] + step);
  return ticks;
}
