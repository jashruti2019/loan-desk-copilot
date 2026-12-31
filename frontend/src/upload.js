// Checked in the browser before sending: Vercel refuses requests over 4.5 MB, so the
// three files together must stay under 4 MB (the server checks the same limit).
export const MAX_UPLOAD_TOTAL = 4 * 1024 * 1024;

export const UPLOAD_FILES = [
  { name: "application", label: "Application form", accept: ".json" },
  { name: "salary_slip", label: "Salary slip", accept: ".pdf" },
  { name: "bank_statement", label: "Bank statement", accept: ".pdf" },
];

// Returns an error message, or null if the files can be sent.
export function uploadProblem(files) {
  const missing = UPLOAD_FILES.find((f) => !files[f.name]);
  if (missing) return `Please choose the ${missing.label.toLowerCase()} file.`;
  const total = UPLOAD_FILES.reduce((sum, f) => sum + files[f.name].size, 0);
  if (total > MAX_UPLOAD_TOTAL) {
    return `The three files are ${(total / 1024 / 1024).toFixed(1)} MB in total; the limit is 4 MB. Please upload smaller files.`;
  }
  return null;
}
