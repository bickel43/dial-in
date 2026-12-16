// Minimal line diff (LCS) for showing config edits before they're saved.
export function lineDiff(a, b, max = 80) {
  const A = a.split('\n'), B = b.split('\n');
  // trim common head/tail so the table stays small
  let s = 0; while (s < A.length && s < B.length && A[s] === B[s]) s++;
  let ea = A.length, eb = B.length; while (ea > s && eb > s && A[ea - 1] === B[eb - 1]) { ea--; eb--; }
  const a2 = A.slice(s, ea), b2 = B.slice(s, eb);
  const n = a2.length, m = b2.length;
  if (n * m > 4e6) return { added: m, removed: n, lines: [`(${n} lines replaced by ${m})`] };
  const L = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) L[i][j] = a2[i] === b2[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const out = []; let i = 0, j = 0, added = 0, removed = 0;
  while (i < n || j < m) {
    if (i < n && j < m && a2[i] === b2[j]) { i++; j++; }
    else if (j < m && (i >= n || L[i][j + 1] >= L[i + 1][j])) { out.push(`+ ${b2[j]}`); j++; added++; }
    else { out.push(`- ${a2[i]}`); i++; removed++; }
  }
  return { added, removed, lines: out.length > max ? [...out.slice(0, max), `… ${out.length - max} more`] : out, start: s + 1 };
}
