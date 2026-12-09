// Doby a události: období českých dějin (doby.json, texty z webu Matrika – lunashirley/rodokmen-matrika, MIT;
// uprav nebo doplň vlastní obce, kroniky a zdroje) a k nim předci, kteří tehdy žili, s věkem v roce „d“,
// a rodinné události (narození, sňatky, úmrtí) v rozmezí doby. Roky se berou z faktů (*, ×, †); nic se nedomýšlí,
// jen chybí-li úmrtí, počítá se člověk nejvýš do 75 let (věk se pak ukáže s „asi“). Žijící se neukazují.
import doby from './doby.json';
import { people, lineByK } from './data.js';
import { parseFact, living } from './zivoty.js';

const ROOT_COLOR = '#8a6d52';

/** Rok narození a úmrtí osoby z faktů: { b, d, bApprox, dKnown }. */
export function lifeOf(p) {
  let b = null, d = null, bApprox = false;
  for (const f of p.facts) {
    const r = parseFact(f);
    if (!r) continue;
    if (r.t === 'b' && b === null) { b = r.y; bApprox = r.approx || r.before || r.uncertain; }
    if (r.t === 'd' && d === null) d = r.y;
  }
  if (b === null) { const m = (p.y || '').match(/(\d{4})/); if (m) { b = +m[1]; bApprox = true; } }
  return { b, d, bApprox, dKnown: d !== null };
}

const LIVES = Object.values(people)
  .filter((p) => !living.has(p.slug) && p.gen > 0)
  .map((p) => ({ p, ...lifeOf(p) }))
  .filter((x) => x.b !== null);

const span = (roky) => { const m = String(roky).match(/(\d{4})\D+(\d{4})/); return m ? [+m[1], +m[2]] : [0, 0]; };

export const intro = doby.uvod ?? [];
export const howTo = doby.jak_cist ?? '';
export const title = doby.nadpis ?? 'Doby, které prožili';
export const sources = doby.zdroje ?? [];

export const ERAS = doby.epochy.map((e) => {
  const [a, b] = span(e.roky);
  const y = Number(String(e.d).slice(0, 4)) || Math.round((a + b) / 2);
  const alive = LIVES
    .filter((x) => x.b <= y && (x.dKnown ? x.d >= y : y - x.b <= 75))
    .map((x) => ({ slug: x.p.slug, name: x.p.name, years: x.p.years, line: x.p.line ?? 0, gen: x.p.gen, age: y - x.b,
      approx: x.bApprox || !x.dKnown }))
    .sort((m, n) => (m.line - n.line) || (n.age - m.age));
  const events = [];
  for (const x of LIVES) {
    for (const f of x.p.facts) {
      const r = parseFact(f);
      if (r && r.y >= a && r.y <= b) events.push({ slug: x.p.slug, name: x.p.name, line: x.p.line ?? 0, t: r.t, y: r.y, text: f });
    }
  }
  events.sort((m, n) => m.y - n.y);
  return { id: e.id, name: e.nazev, roky: e.roky, a, b, y, color: e.barva || ROOT_COLOR, perex: e.perex, text: e.text ?? [],
    sources: e.zdroje ?? [], alive, events };
});

export const FIRST = Math.min(...ERAS.map((e) => e.a));
export const LAST = Math.max(...ERAS.map((e) => e.b));

export const lineColor = (k) => lineByK[k]?.color ?? ROOT_COLOR;
export const lineName = (k) => lineByK[k]?.name ?? 'rodiče a prarodiče';

/** Předci podle rodů: [{ k, name, color, people }] v pořadí rodů. */
export function byLine(list) {
  const m = new Map();
  for (const x of list) { if (!m.has(x.line)) m.set(x.line, []); m.get(x.line).push(x); }
  return [...m.entries()].sort((a, b) => a[0] - b[0]).map(([k, ps]) => ({ k, name: lineName(k), color: lineColor(k), people: ps }));
}

export const EVENT_WORD = { b: 'narození', m: 'sňatek', d: 'úmrtí' };
export const EVENT_SIGN = { b: '*', m: '×', d: '†' };
