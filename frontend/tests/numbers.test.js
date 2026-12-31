import { test } from "node:test";
import assert from "node:assert/strict";
import { linkParts } from "../src/numbers.js";

const facts = [
  { name: "Net monthly income", value: "Rs 58,400.00" },
  { name: "FOIR", value: "23.54%" },
  { name: "Bounces", value: "0" },                       // plain counts are not linked: "0" is everywhere
  { name: "Months covered", value: "2026-06, 2026-07" },
  { name: "Average daily balance", value: null },
];

test("money and percentages from the facts become links to that fact", () => {
  assert.deepEqual(linkParts("Income Rs 58,400.00, FOIR 23.54%, bounces 0.", facts), [
    { text: "Income " }, { text: "Rs 58,400.00", fact: "Net monthly income" }, { text: ", FOIR " },
    { text: "23.54%", fact: "FOIR" }, { text: ", bounces 0." },
  ]);
});

test("a longer number that only starts with a fact value is not linked", () => {
  assert.deepEqual(linkParts("Rs 58,400.001 and 123.54%", facts), [{ text: "Rs 58,400.001 and 123.54%" }]);
});

test("text without fact values is one plain part", () => {
  assert.deepEqual(linkParts("All policy checks passed.", facts), [{ text: "All policy checks passed." }]);
});

test("suggested FOIR shows its real value, not rounded up to the limit", async () => {
  const { exactPercent } = await import("../src/numbers.js");
  assert.equal(exactPercent("0.4999777777777777777777777778"), "49.998%");
  assert.equal(exactPercent("0.45"), "45%");
  assert.equal(exactPercent("0.4999999"), "49.999%");     // never shown as 50% while it is below 50%
});
