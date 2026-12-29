// Rodokmen, 2. část: souřadnice karet a spojnic pro výběr ze sestavRodokmen(). Nezná genealogii ani DOM.
//
// Tvar = kus stromu s vlastní vodorovnou osou: karty, uzly svazků, čáry a obsazená místa po řádcích. Sudý řádek 2g jsou karty
// generace g, lichý 2g+1 vodorovné spojnice pod nimi. Tvary se k sobě přisouvají tak, aby se v žádném řádku nepřekryly.
import { urovneSkupin } from './rozrod-rozlozeni.js';

const VYCHOZI = { w: 264, h: 92, mezera: 24, svazek: 40, popisek: 24, krok: 12 };
const prazdny = () => ({ mista: new Map(), karty: [], uzly: [], cary: [], popisky: [] });
const zabrat = (t, r, a, b) => { if (!t.mista.has(r)) t.mista.set(r, []); t.mista.get(r).push([a, b]); };
const posun = (t, d) => ({ mista: new Map([...t.mista].map(([r, m]) => [r, m.map(([a, b]) => [a + d, b + d])])),
  karty: t.karty.map((k) => ({ ...k, x: k.x + d })), uzly: t.uzly.map((u) => ({ ...u, x: u.x + d })), popisky: t.popisky.map((p) => ({ ...p, x: p.x + d })),
  cary: t.cary.map((c) => ({ ...c, body: c.body.map(([x, y]) => [x + d, y]) })) });
const zrcadlo = (t, w) => ({ mista: new Map([...t.mista].map(([r, m]) => [r, m.map(([a, b]) => [-b, -a])])),
  karty: t.karty.map((k) => ({ ...k, x: -k.x - w })), uzly: t.uzly.map((u) => ({ ...u, x: -u.x })), popisky: t.popisky.map((p) => ({ ...p, x: -p.x - w })),
  cary: t.cary.map((c) => ({ ...c, body: c.body.map(([x, y]) => [-x, y]) })) });
const pridej = (a, b) => { for (const [r, m] of b.mista) a.mista.set(r, [...(a.mista.get(r) ?? []), ...m]); for (const q of ['karty', 'uzly', 'cary', 'popisky']) a[q] = a[q].concat(b[q]); return a; };
const kraj = (m) => [Math.min(...m.map((x) => x[0])), Math.max(...m.map((x) => x[1]))];
/** O kolik posunout b, aby byl celý vpravo od a. */
const vpravo = (a, b, mezera) => { let d = -Infinity; for (const [r, m] of b.mista) if (a.mista.has(r)) d = Math.max(d, kraj(a.mista.get(r))[1] + mezera - kraj(m)[0]); return d; };
/** Nejbližší posun b ke kýžené poloze, při kterém nic nepřekryje. */
function volne(a, b, mezera) {
  const zakaz = [];
  for (const [r, m] of b.mista) for (const [c, d] of a.mista.get(r) ?? []) for (const [e, f] of m) zakaz.push([c - mezera - f, d + mezera - e]);
  const lze = (x) => zakaz.every(([p, q]) => x <= p + 1e-6 || x >= q - 1e-6);
  return [0, ...zakaz.flat()].filter(lze).sort((x, y) => Math.abs(x) - Math.abs(y))[0];
}

/** Pro zrcadlený kus: rodiče se prohodí předem, aby po zrcadlení zůstal otec vlevo. */
const preklop = (k, vnitrni = false) => k && { ...k, zrc: !k.zrc, ...(vnitrni ? { strana: -k.strana, pred: k.po, po: k.pred } : {}),
  rodice: k.rodice && { ...k.rodice, otec: preklop(k.rodice.matka, true), matka: preklop(k.rodice.otec, true) } };

export function rozlozRodokmen({ kmen }, rozmery = {}) {
  const M = { ...VYCHOZI, ...rozmery };
  const patra = [];   // skupiny vodorovných spojnic: 0 = k dětem osoby, 1 = k rodičům v kmeni, 2 = ve stromu partnera

  /** Osoba, její partneři vpravo a pod nimi děti. x = 0 je levý okraj osoby. */
  function blok(u, g, role = '', zrc = false) {
    const t = prazdny(), skupiny = [], deti = prazdny(), uzly = [];
    t.karty.push({ id: u.id, x: 0, g, uzel: u, odkaz: u.odkaz, role });
    let x = M.w;
    const vic = u.svazky.length > 1;
    u.svazky.forEach((z, i) => {
      const ux = x + M.svazek / 2, px = x + M.svazek;
      uzly.push(ux); x = px + (z.partner ? M.w : 0);
      t.uzly.push({ svazek: z.id, x: ux, g, poradi: vic ? i + 1 : 0, typ: z.svazek.typ, nejiste: z.svazek.nejiste });
      if (z.partner) {
        t.karty.push({ id: z.partner.id, x: px, g, uzel: z.partner, odkaz: z.partner.odkaz, role: 'partner' });
        t.popisky.push({ svazek: z.svazek, x: px, g, poradi: vic ? i + 1 : 0 });
      }
      const rx = M.w - Math.min(14, M.w / 2 / u.svazky.length) * i;
      const body = i ? [[rx, [g, 'karta']], [rx, [g, 'oblouk', i]], [ux, [g, 'oblouk', i]], [ux, [g, 'pul']]] : [[M.w, [g, 'pul']], [ux, [g, 'pul']]];
      if (z.partner) body.push([px, [g, 'pul']]);
      if (z.partner || z.deti.length) t.cary.push({ druh: 'svazek', svazek: z.id, typ: z.svazek.typ, nejiste: z.svazek.nejiste, body });
      if (!z.deti.length) return;
      const s = { x: ux, z, deti: [] };
      z.deti.forEach((d, j) => {
        const b = blok(d, g + 1, '', zrc), p = deti.karty.length ? vpravo(deti, b, j ? M.mezera : Math.max(M.mezera, M.svazek)) : 0;
        pridej(deti, posun(b, p));
        s.deti.push({ d, x: p + M.w / 2 });
      });
      s.min = Math.min(...s.deti.map((d) => d.x)); s.max = Math.max(...s.deti.map((d) => d.x));
      skupiny.push(s);
    });
    zabrat(t, 2 * g, 0, x);
    if (skupiny.length) {
      let p = skupiny.reduce((a, s) => a + s.x - (s.min + s.max) / 2, 0) / skupiny.length;
      p += volne(t, posun(deti, p), M.mezera);   // předci partnerů dětí stojí ve stejné řadě jako tahle osoba
      pridej(t, posun(deti, p));
      for (const s of skupiny) { s.min += p; s.max += p; for (const d of s.deti) d.x += p; }
      const ur = urovneSkupin(skupiny);
      skupiny.forEach((s, i) => {
        zabrat(t, 2 * g + 1, Math.min(s.min, s.x), Math.max(s.max, s.x));
        const patro = patra.push(0);
        for (const d of s.deti) t.cary.push({ druh: 'dite', patro, svazek: s.z.id, dite: d.d.id, nejiste: d.d.nejiste, body: [[s.x, [g, 'pul']], [s.x, [g, 'pod', ur[i]]], [d.x, [g, 'pod', ur[i]]], [d.x, [g + 1, 'karta']]] });
      });
    }
    // Předci partnerů: každý strom stojí nad svým partnerem a má vlastní patro spojnic.
    let v = t;
    for (const { partner } of u.svazky) if (partner?.strom) {
      v = nadOsobou(v, zrc ? preklop(partner.strom) : partner.strom, g, prazdny(), v.karty.find((q) => q.uzel === partner).x, true);
      v = posun(v, -v.karty.find((q) => q.uzel === u).x);
    }
    return v;
  }

  /** Osoba kmene, její sourozenci a všichni předci nad ní. `prekazka` = co už je nakreslené níž (jen kvůli místu). x = 0 je levý okraj osoby. */
  function vetev(k, g, prekazka) {
    let t = blok(k.uzel, g, k === kmen ? 'vychozi' : 'predek', !!k.zrc !== k.strana < 0);
    if (k.strana < 0) t = posun(zrcadlo(t, M.w), M.w);   // u otce další partneři vlevo, ať vpravo zůstane matka
    t = nadOsobou(t, k, g, prekazka, t.karty.find((q) => q.uzel === (k.kotva === k.uzel.id ? k.uzel : k.uzel.svazky.find((s) => s.partner?.id === k.kotva).partner)).x);
    return posun(t, -t.karty.find((q) => q.uzel === k.uzel).x);   // zase vztaženo k osobě
  }

  /** K hotovému kusu t přidá sourozence a předky osoby, jejíž karta začíná na kx. `partnera` = strom partnera příbuzného. */
  function nadOsobou(t, k, g, prekazka, kx, partnera = false) {
    const deti = [{ id: k.kotva, x: kx + M.w / 2, nejiste: k.nejiste }];
    const kolem = () => pridej(pridej(prazdny(), prekazka), t);
    for (const s of [...k.pred].reverse()) { const b = blok(s, g, '', k.zrc), p = -vpravo(zrcadlo(kolem(), 0), zrcadlo(b, 0), M.mezera); pridej(t, posun(b, p)); deti.push({ id: s.id, x: p + M.w / 2, nejiste: s.nejiste }); }
    for (const s of k.po) { const b = blok(s, g, '', k.zrc), p = vpravo(kolem(), b, M.mezera); pridej(t, posun(b, p)); deti.push({ id: s.id, x: p + M.w / 2, nejiste: s.nejiste }); }
    if (!k.rodice) return t;

    const xs = deti.map((d) => d.x), stred = (Math.min(...xs) + Math.max(...xs)) / 2, { svazek } = k.rodice;
    zabrat(t, 2 * g - 1, Math.min(...xs), Math.max(...xs));
    const pod = pridej(pridej(prazdny(), prekazka), t);
    const lx = stred - M.svazek / 2 - M.w, px = stred + M.svazek / 2;
    const nikdo = (role) => { const q = prazdny(); q.karty.push({ id: null, x: 0, g: g - 1, role }); zabrat(q, 2 * g - 2, 0, M.w); return q; };
    const L = posun(k.rodice.otec ? vetev(k.rodice.otec, g - 1, posun(pod, -lx)) : nikdo(k.zrc ? 'matka' : 'otec'), lx);
    let P = posun(k.rodice.matka ? vetev(k.rodice.matka, g - 1, posun(pod, -px)) : nikdo(k.zrc ? 'otec' : 'matka'), px);
    P = posun(P, Math.max(0, vpravo(L, P, M.mezera)));
    const vlevoX = L.karty.find((q) => (k.rodice.otec ? q.uzel === k.rodice.otec.uzel : !q.id && q.g === g - 1)).x + M.w, vpravoX = P.karty.find((q) => (k.rodice.matka ? q.uzel === k.rodice.matka.uzel : !q.id && q.g === g - 1)).x;
    const uzel = (vlevoX + vpravoX) / 2;
    const nad = pridej(pridej(prazdny(), L), P);
    // Mezi rodiči může stát rodina sourozence prarodičů: pak spojnice vede pod kartami, ne skrz ně.
    const patro = patra.push(partnera ? 2 : 1);
    if (partnera) zabrat(nad, 2 * g - 2, vlevoX, vpravoX);
    const d = uzel - stred + volne(nad, posun(pod, uzel - stred), M.mezera);
    t = posun(t, d);
    const mezi = [...nad.karty, ...t.karty].some((q) => q.g === g - 1 && q.x + M.w > vlevoX && q.x < vpravoX);
    for (const q of deti) q.x += d;
    const y = mezi ? [g - 1, 'pod', 0] : [g - 1, 'pul'], bar = [g - 1, 'pod', mezi ? 1 : 0];
    pridej(t, nad);
    zabrat(t, 2 * g - 1, Math.min(uzel, ...deti.map((q) => q.x)), Math.max(uzel, ...deti.map((q) => q.x)));
    t.cary.push({ druh: 'svazek', patro, svazek: svazek.id, typ: svazek.typ, nejiste: svazek.nejiste, body: mezi
      ? [[vlevoX, [g - 1, 'pul']], [vlevoX + M.mezera / 2, [g - 1, 'pul']], [vlevoX + M.mezera / 2, y], [vpravoX - M.mezera / 2, y], [vpravoX - M.mezera / 2, [g - 1, 'pul']], [vpravoX, [g - 1, 'pul']]]
      : [[vlevoX, y], [vpravoX, y]] });
    t.uzly.push({ svazek: svazek.id, x: uzel, g: g - 1, pod: mezi, patro, poradi: 0, typ: svazek.typ, nejiste: svazek.nejiste });
    if (k.rodice.matka && k.rodice.otec) t.popisky.push({ svazek, x: vpravoX, g: g - 1, poradi: 0 });
    for (const q of deti) t.cary.push({ druh: 'dite', patro, svazek: svazek.id, dite: q.id, nejiste: q.nejiste, body: [[uzel, y], [uzel, bar], [q.x, bar], [q.x, [g, 'karta']]] });
    return t;
  }

  const t = vetev(kmen, 0, prazdny());
  // ---------- patra spojnic: skupina, která by ležela na jiné čáře, jde o patro níž; stromy partnerů ustupují ostatním ----------
  const obsazeno = {}, posunPatra = {};
  for (const n of patra.map((_, i) => i + 1).sort((x, y) => patra[x - 1] - patra[y - 1])) {
    const b = t.cary.filter((c) => c.patro === n).flatMap((c) => c.body.filter(([, [, co]]) => co === 'pod'));
    if (!b.length) continue;
    const g = b[0][1][0], xs = b.map(([x]) => x), is = b.map(([, [, , i]]) => i);
    const u = { a: Math.min(...xs), z: Math.max(...xs), od: Math.min(...is), po: Math.max(...is) };
    let i = 0;
    const kryje = () => (obsazeno[g] ?? []).find((o) => o.a <= u.z + 1 && o.z >= u.a - 1 && o.od <= u.po + i && o.po >= u.od + i);
    for (let o; (o = kryje());) i = o.po + 1 - u.od;
    (obsazeno[g] ??= []).push({ ...u, od: u.od + i, po: u.po + i }); posunPatra[n] = i;
  }
  for (const c of t.cary) if (c.patro) c.body = c.body.map(([x, [g, co, i]]) => [x, co === 'pod' ? [g, co, i + posunPatra[c.patro]] : [g, co, i]]);
  // ---------- výšky řádků ----------
  const radky = [...new Set(t.karty.map((k) => k.g))].sort((a, b) => a - b), R = {};
  for (const g of radky) R[g] = { oblouku: 0, urovni: 0 };
  for (const c of t.cary) for (const [, [g, co, i]] of c.body) { if (co === 'oblouk') R[g].oblouku = Math.max(R[g].oblouku, i); if (co === 'pod') R[g].urovni = Math.max(R[g].urovni, i + 1); }
  let y = 0;
  for (const g of radky) { const r = R[g]; r.y = y + (r.oblouku ? (r.oblouku + 1) * M.krok : 0); y = r.y + M.h + M.popisek + (r.urovni ? (r.urovni + 1) * M.krok : 0); }
  const vyskaBodu = ([g, co, i = 0]) => ({ karta: R[g].y, pul: R[g].y + M.h / 2, oblouk: R[g].y - M.krok * i, pod: R[g].y + M.h + M.popisek + M.krok * (i + .5) })[co];
  const [min, max] = [Math.min(...t.karty.map((k) => k.x)), Math.max(...t.karty.map((k) => k.x + M.w))];
  return {
    karty: t.karty.map((k) => ({ ...k, x: k.x - min, y: R[k.g].y })),
    uzly: t.uzly.map((u) => ({ ...u, x: u.x - min, y: vyskaBodu(u.pod ? [u.g, 'pod', posunPatra[u.patro] ?? 0] : [u.g, 'pul']) })),
    popisky: t.popisky.map((p) => ({ ...p, x: p.x - min, y: R[p.g].y + M.h })),
    spojnice: t.cary.map((c) => ({ ...c, body: c.body.map(([x, q]) => [x - min, vyskaBodu(q)]) })),
    generace: radky.map((g) => ({ g, y: R[g].y, h: M.h })), sirka: max - min, vyska: R[radky.at(-1)].y + M.h + M.popisek, rozmery: M,
  };
}
