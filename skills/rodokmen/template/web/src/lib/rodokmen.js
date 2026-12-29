// Rodokmen, 1. část: který výřez grafu (rozrod-graf.js) je právě vidět. Bez DOM a bez rozměrů – testy tests/web/rodokmen.test.mjs.
//
// Pohled = { osoba, otevrene }. Otevřené větve jsou klíče „r:id“ (rodiče), „s:id“ (sourozenci) a „d:id“ (partneři a děti).
// Větví může být otevřených kolik chce, na obou stranách páru. Rozbalení nikdy nemění výchozí osobu.
// Každý člověk se nakreslí jednou, blíž k výchozí osobě; na dalším místě je jen odkaz.
import { vztahPotomka, vztahPartnera } from './rozrod.js';

const rodice = ({ osoby, svazky, puvod }, id) => {
  const s = svazky[puvod[id]];
  if (!s) return null;
  const p = [s.a, s.b].filter(Boolean);
  const matka = p.find((x) => osoby[x].sx === 'F') ?? p.find((x) => osoby[x].sx !== 'M' && p.some((y) => y !== x && osoby[y].sx === 'M')) ?? null;
  const otec = p.find((x) => x !== matka) ?? null;
  return { svazek: s, otec, matka: matka ?? (p.length > 1 ? p.find((x) => x !== otec) : null) };
};

/** Všichni známí přímí předci osoby, po otci i po matce (bez ní samé). */
export function primiPredci(graf, osoba) {
  const v = new Set(), cekaji = [osoba];
  while (cekaji.length) { const r = rodice(graf, cekaji.pop()); for (const x of [r?.otec, r?.matka]) if (x && x !== osoba && !v.has(x)) { v.add(x); cekaji.push(x); } }
  return v;
}

/** Po otevření: partneři, děti, rodiče, sourozenci a prarodiče. */
export function vychoziPohled(graf, osoba) {
  const r = rodice(graf, osoba);
  return { osoba, otevrene: [`d:${osoba}`, `r:${osoba}`, `s:${osoba}`, ...[r?.otec, r?.matka].filter(Boolean).map((x) => `r:${x}`)] };
}

/** Otevře nebo sbalí větev. Sbalením zmizí i všechno, co z ní vedlo. */
export function prepni(graf, pohled, klic) {
  const o = new Set(pohled.otevrene), [druh, id] = [klic[0], klic.slice(2)];
  if (o.has(klic)) o.delete(klic);
  else {
    o.add(klic);
    if (druh === 's') o.add(`r:${id}`);
  }
  return { osoba: pohled.osoba, otevrene: sestavRodokmen(graf, { osoba: pohled.osoba, otevrene: [...o] }).otevrene };
}

const sx = (graf, id, m, f, n) => ({ M: m, F: f }[graf.osoby[id].sx] ?? n);
/** Vztah k výchozí osobě: o `nahoru` generací výš a od tamního sourozence o `dolu` níž. */
export function vztahPribuzneho(graf, id, nahoru, dolu) {
  const s = (m, f, n) => sx(graf, id, m, f, n), pra = (n) => 'pra'.repeat(Math.max(0, n));
  if (dolu == null) return nahoru === 1 ? s('otec', 'matka', 'rodič') : pra(nahoru - 2) + s('dědeček', 'babička', 'prarodič');
  if (nahoru === 0) return dolu === 0 ? s('bratr', 'sestra', 'sourozenec') : pra(dolu - 1) + s('synovec', 'neteř', 'dítě sourozence');
  if (dolu === 0) return pra(nahoru - 1) + s('strýc', 'teta', 'strýc/teta');
  return nahoru === 1 && dolu === 1 ? s('bratranec', 'sestřenice', 'bratranec/sestřenice') : '';
}

/**
 * Vrací { kmen, otevrene, osob }.
 *   kmen  = { uzel, rodice: { svazek, otec, matka, poradiOtce, poradiMatky } | null, pred, po }; otec a matka jsou zase kmen nebo null,
 *           pred a po = starší a mladší sourozenci
 *   uzel  = { id, vztah, nejiste, odkaz, svazky: [{ id, svazek, partner: uzel | null, odkaz, deti: [uzel], poradi, drive }], znacky, strom }
 *   poradi = kolikátý svazek to je (0 = jediný), drive = byl před svazkem, který je nakreslený jako rodičovský pár
 *   strom = u partnera příbuzného jeho vlastní kmen (rodiče a sourozenci), když je otevřený
 *   znacky = { nahoru, strany, dolu }: { n: skrytých lidí, klic, otevreno }
 *   otevrene = jen klíče, které se opravdu použily
 */
export function sestavRodokmen(graf, pohled) {
  const { osoby, svazky, puvod, vlastni } = graf;
  if (!osoby[pohled.osoba]) return null;
  const chci = new Set(pohled.otevrene), pouzite = new Set(), videt = new Set(), svazekJe = new Set(), fronta = [], znacky = [];
  const uz = (id, vztah = '', nejiste = false) => {
    const odkaz = videt.has(id);
    videt.add(id);
    return { id, vztah, nejiste, odkaz, svazky: [], znacky: {} };
  };
  const znacka = (u, kam, klic, lide, otevreno = false) => znacky.push({ u, kam, klic, lide, otevreno });
  const pouzij = (klic) => chci.has(klic) && !!pouzite.add(klic);

  /** Partneři a děti; `mimo` = svazek, který už je nakreslený jako rodičovský pár. vztahDitete(id) pojmenuje dítě. */
  function dolu(u, vztahDitete, mimo = null, vztahOsoby = '') {
    if (u.odkaz) return;
    const sv = (vlastni[u.id] ?? []).filter((s) => s !== mimo && !svazekJe.has(s));
    const lide = sv.flatMap((s) => [svazky[s].a, svazky[s].b, ...svazky[s].deti.map((d) => d.id)]).filter((x) => x && x !== u.id);
    if (!lide.length) return;
    const klic = `d:${u.id}`;
    if (!pouzij(klic)) { znacka(u, 'dolu', klic, lide); return; }
    znacka(u, 'dolu', klic, lide, true);
    for (const id of sv) {
      const s = svazky[id], p = s.a === u.id ? s.b : s.a;
      svazekJe.add(id);
      const partner = p ? uz(p, vztahPartnera(s, osoby[p].sx, vztahOsoby)) : null;
      const vsechny = vlastni[u.id];
      const z = { id, svazek: s, partner, poradi: vsechny.length > 1 ? vsechny.indexOf(id) + 1 : 0, drive: !!mimo && vsechny.indexOf(id) < vsechny.indexOf(mimo), deti: s.deti.map((d) => uz(d.id, vztahDitete(d.id, 1), d.nejiste)) };
      u.svazky.push(z);
      if (partner && !partner.odkaz) {
        fronta.push(() => {
          const k = { uzel: partner, rodice: null, pred: [], po: [] };
          nahoru(k, p, 0, ` · ${osoby[p].n.split(' ')[0]}`);
          if (k.rodice) partner.strom = k;
        });
      }
      for (const d of z.deti) fronta.push(() => dolu(d, (x, g) => vztahDitete(x, g + 1), null, osoby[d.id].sx && d.vztah.match(/^(pra)*(syn|dcera|vnuk|vnučka)$/) ? d.vztah : ''));
    }
  }
  function nahoru(k, id, stupen, kdo) {
    const r = rodice(graf, id), u = k.uzel;
    if (!r) return;
    const klicR = `r:${id}`, klicS = `s:${id}`, dva = [r.otec, r.matka].filter(Boolean);
    const sour = r.svazek.deti.filter((d) => d.id !== id);
    if (!pouzij(klicR)) {
      znacka(u, 'nahoru', klicR, dva);
      if (sour.length) znacka(u, 'strany', klicS, sour.map((d) => d.id));
      return;
    }
    svazekJe.add(r.svazek.id);
    znacka(u, 'nahoru', klicR, dva, true);
    k.nejiste = !!r.svazek.deti.find((d) => d.id === id)?.nejiste;
    const rodic = (x) => {
      if (!x) return null;
      const m = { uzel: uz(x, vztahPribuzneho(graf, x, stupen + 1) + kdo), rodice: null, pred: [], po: [] };
      if (!m.uzel.odkaz) fronta.push(() => { dolu(m.uzel, (y, g) => (stupen === 0 && g === 1 ? 'nevlastní ' + sx(graf, y, 'bratr', 'sestra', 'sourozenec') : ''), r.svazek.id); nahoru(m, x, stupen + 1, kdo); });
      return m;
    };
    const kolikaty = (x) => (x && vlastni[x].length > 1 ? vlastni[x].indexOf(r.svazek.id) + 1 : 0);
    k.rodice = { svazek: r.svazek, otec: rodic(r.otec), matka: rodic(r.matka), poradiOtce: kolikaty(r.otec), poradiMatky: kolikaty(r.matka) };
    if (!sour.length) return;
    if (!pouzij(klicS)) { znacka(u, 'strany', klicS, sour.map((d) => d.id)); return; }
    znacka(u, 'strany', klicS, sour.map((d) => d.id), true);
    const kde = r.svazek.deti.findIndex((d) => d.id === id);
    r.svazek.deti.forEach((d, i) => {
      if (d.id === id) return;
      const s = uz(d.id, vztahPribuzneho(graf, d.id, stupen, 0) + kdo, d.nejiste);
      (i < kde ? k.pred : k.po).push(s);
      fronta.push(() => dolu(s, (x, g) => { const v = vztahPribuzneho(graf, x, stupen, g); return v && v + kdo; }));
    });
  }

  const kmen = { uzel: uz(pohled.osoba), rodice: null, pred: [], po: [] };
  nahoru(kmen, pohled.osoba, 0, '');   // předci výchozí osoby mají přednost: u sňatku příbuzných bude odkaz až na druhé straně
  dolu(kmen.uzel, (x, g) => vztahPotomka(g + 1, osoby[x].sx));
  while (fronta.length) fronta.shift()();
  for (const { u, kam, klic, lide, otevreno } of znacky) {
    const n = new Set(lide.filter((x) => !videt.has(x))).size;
    if (otevreno || n) u.znacky[kam] = { n, klic, otevreno };
  }
  return { kmen, otevrene: [...pouzite], osob: videt.size };
}

/** Projde všechny nakreslené uzly. */
export function projdiVse(k, fn) {
  const kolem = (q) => { q.pred.forEach(uzel); q.po.forEach(uzel); for (const r of [q.rodice?.otec, q.rodice?.matka]) if (r) projdiVse(r, fn); };
  const uzel = (u) => { fn(u); for (const s of u.svazky) { if (s.partner) { fn(s.partner); if (s.partner.strom) kolem(s.partner.strom); } s.deti.forEach(uzel); } };
  uzel(k.uzel); kolem(k);
}
