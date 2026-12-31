import { test } from "node:test";
import assert from "node:assert/strict";
import { MAX_UPLOAD_TOTAL, uploadProblem } from "../src/upload.js";

const file = (size) => ({ size });

test("all three files are needed", () => {
  assert.match(uploadProblem({ application: file(10), salary_slip: file(10) }), /bank statement/i);
});

test("files over 4 MB in total are refused before sending", () => {
  assert.equal(MAX_UPLOAD_TOTAL, 4 * 1024 * 1024);
  const big = { application: file(1000), salary_slip: file(2 * 1024 * 1024), bank_statement: file(2 * 1024 * 1024) };
  assert.match(uploadProblem(big), /4 MB/);
});

test("small complete uploads pass", () => {
  assert.equal(uploadProblem({ application: file(500), salary_slip: file(80000), bank_statement: file(120000) }), null);
});
