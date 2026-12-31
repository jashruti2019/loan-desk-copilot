// Find the money and percentage values of the facts inside a sentence (the note, a rule
// detail, an alert), so each one can be clicked to show its source and working.
// Plain counts such as "0" or "2" are not linked: they appear everywhere.

const isNumberChar = (c) => c !== undefined && /[\d.,]/.test(c);

export function linkParts(text, facts) {
  const values = facts
    .filter((f) => f.value && /\d/.test(f.value) && (f.value.startsWith("Rs ") || f.value.endsWith("%")))
    .sort((a, b) => b.value.length - a.value.length);   // longest first
  const parts = [];
  let plain = "";
  let i = 0;
  while (i < text.length) {
    const hit = values.find((f) => text.startsWith(f.value, i)
      && !isNumberChar(text[i - 1]) && !/\d/.test(text[i + f.value.length] ?? "")
      && !(text[i + f.value.length] === "." && /\d/.test(text[i + f.value.length + 1] ?? "")));
    if (hit) {
      if (plain) parts.push({ text: plain });
      parts.push({ text: hit.value, fact: hit.name });
      plain = "";
      i += hit.value.length;
    } else {
      plain += text[i];
      i += 1;
    }
  }
  if (plain) parts.push({ text: plain });
  return parts;
}

// A ratio as a percentage with up to 3 decimals: "0.4999777..." -> "49.998%".
// Rounding never carries a value up to the next whole percent (49.9999 shows 49.999%, not 50%),
// so a figure just under a limit is never shown as the limit.
export function exactPercent(ratio) {
  const x = Number(ratio) * 100;
  let value = Math.round(x * 1000) / 1000;
  if (Math.floor(value) > Math.floor(x)) value = Math.floor(x * 1000) / 1000;
  return `${Number(value.toFixed(3))}%`;
}
