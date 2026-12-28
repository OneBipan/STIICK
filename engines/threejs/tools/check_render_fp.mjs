#!/usr/bin/env node
// Compares the fingerprints the browser renderer reported for each shot (timing.json -> info.fingerprints) with
// world/fingerprints.lock.json: every character and every location item in a rendered shot must be byte-identical to
// the locked model (same id => same model, in every shot and every run).  node tools/check_render_fp.mjs <out/timing.json>
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const t = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const lock = JSON.parse(fs.readFileSync(path.join(ROOT, 'world', 'fingerprints.lock.json'), 'utf8'));
let bad = 0, ok = 0; const rows = [];
for (const s of t.shots) {
  const f = s.info?.fingerprints; if (!f) { console.log(`${s.id}: no fingerprints (setup failed?)`); bad++; continue; }
  for (const [id, h] of Object.entries(f.characters)) { const l = lock.characters[id]?.build; if (l === h) ok++; else { bad++; rows.push(`${s.id}: character ${id} rendered ${h}, lock ${l}`); } }
  const items = lock.locations[s.location]?.items || {};
  let n = 0, m = 0; for (const [id, h] of Object.entries(f.items)) { n++; if (items[id] === h) ok++; else { m++; bad++; rows.push(`${s.id}: item ${s.location}/${id} rendered ${h}, lock ${items[id]}`); } }
  console.log(`${s.id}: ${Object.keys(f.characters).length} characters + ${n} location items checked, ${m} item mismatches`);
}
for (const r of rows.slice(0, 60)) console.log('  MISMATCH ' + r);
console.log(bad ? `render fingerprints: ${bad} mismatches (${ok} identical)` : `render fingerprints: all ${ok} identical to the lock`);
fs.writeFileSync(path.join(path.dirname(process.argv[2]), 'render_fingerprints_check.txt'), rows.join('\n') + `\n${ok} identical, ${bad} mismatches\n`);
process.exit(bad ? 1 : 0);
