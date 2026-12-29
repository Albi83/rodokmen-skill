// Rodokmen, 1. část: který výřez grafu (rozrod-graf.js) je právě vidět. Bez DOM a bez rozměrů – testy tests/web/rodokmen.test.mjs.
//
// Pohled = { osoba, otevrene }. Otevřené větve jsou klíče „r:id“ (rodiče), „s:id“ (sourozenci) a „d:id“ (partneři a děti).
// Nad výchozím párem se jde vždy jen po jedné straně: buď od výchozí osoby, nebo od jejího partnera. Předci partnerů
// ostatních příbuzných se kreslí přímo nad nimi. Rozbalení nikdy nemění výchozí osobu.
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
const partneri = ({ svazky, vlastni }, id) => (vlastni[id] ?? []).map((s) => (svazky[s].a === id ? svazky[s].b : svazky[s].a)).filter(Boolean);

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
    const par = [pohled.osoba, ...partneri(graf, pohled.osoba)];
    if (druh !== 'd' && par.includes(id)) for (const x of par) if (x !== id) { o.delete(`r:${x}`); o.delete(`s:${x}`); }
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
 *   kmen  = { uzel, kotva, rodice: { svazek, otec, matka } | null, pred: [uzel], po: [uzel], bezRodicu }; otec a matka jsou zase kmen nebo null
 *   uzel  = { id, vztah, nejiste, odkaz, svazky: [{ id, svazek, partner: uzel | null, odkaz, deti: [uzel] }], znacky, strom }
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
      const z = { id, svazek: s, partner, deti: s.deti.map((d) => uz(d.id, vztahDitete(d.id, 1), d.nejiste)) };
      u.svazky.push(z);
      if (partner && !partner.odkaz) {
        const r = rodice(graf, p);
        if (u.id !== pohled.osoba) fronta.push(() => {
          const k = { uzel: partner, strana: 1, kotva: p, rodice: null, pred: [], po: [] };
          nahoru(k, p, 0, ` · ${osoby[p].n.split(' ')[0]}`);
          if (k.rodice) partner.strom = k;
        });
        else if (r) znacka(partner, 'nahoru', `r:${p}`, [r.otec, r.matka].filter(Boolean), kotva === p);
        else partner.bezRodicu = true;
      }
      for (const d of z.deti) fronta.push(() => dolu(d, (x, g) => vztahDitete(x, g + 1), null, osoby[d.id].sx && d.vztah.match(/^(pra)*(syn|dcera|vnuk|vnučka)$/) ? d.vztah : ''));
    }
  }
  function nahoru(k, id, stupen, kdo) {
    const r = rodice(graf, id), u = k.uzel.id === id ? k.uzel : k.uzel.svazky.find((s) => s.partner?.id === id).partner;
    if (!r) { k.bezRodicu = true; return; }
    const klicR = `r:${id}`, klicS = `s:${id}`, dva = [r.otec, r.matka].filter(Boolean);
    const sour = r.svazek.deti.filter((d) => d.id !== id);
    if (!pouzij(klicR)) {
      if (u === k.uzel) znacka(u, 'nahoru', klicR, dva);
      if (sour.length) znacka(u, 'strany', klicS, sour.map((d) => d.id));
      return;
    }
    svazekJe.add(r.svazek.id);
    if (u === k.uzel) znacka(u, 'nahoru', klicR, dva, true);
    k.nejiste = !!r.svazek.deti.find((d) => d.id === id)?.nejiste;
    const rodic = (x, strana) => {
      if (!x) return null;
      const m = { uzel: uz(x, vztahPribuzneho(graf, x, stupen + 1) + kdo), strana, kotva: x, rodice: null, pred: [], po: [] };
      if (!m.uzel.odkaz) fronta.push(() => { dolu(m.uzel, (y, g) => (stupen === 0 && g === 1 ? 'nevlastní ' + sx(graf, y, 'bratr', 'sestra', 'sourozenec') : ''), r.svazek.id); nahoru(m, x, stupen + 1, kdo); });
      return m;
    };
    k.rodice = { svazek: r.svazek, otec: rodic(r.otec, -1), matka: rodic(r.matka, 1) };
    if (!sour.length) return;
    if (!pouzij(klicS)) { znacka(u, 'strany', klicS, sour.map((d) => d.id)); return; }
    znacka(u, 'strany', klicS, sour.map((d) => d.id), true);
    const kde = r.svazek.deti.findIndex((d) => d.id === id);
    r.svazek.deti.forEach((d, i) => {
      if (d.id === id) return;
      const s = uz(d.id, vztahPribuzneho(graf, d.id, stupen, 0) + kdo, d.nejiste);
      (k.strana < 0 || (!k.strana && i < kde) ? k.pred : k.po).push(s);
      fronta.push(() => dolu(s, (x, g) => { const v = vztahPribuzneho(graf, x, stupen, g); return v && v + kdo; }));
    });
  }

  const kotva = chci.has(`r:${pohled.osoba}`) ? pohled.osoba : partneri(graf, pohled.osoba).find((p) => chci.has(`r:${p}`) && chci.has(`d:${pohled.osoba}`)) ?? pohled.osoba;
  const kmen = { uzel: uz(pohled.osoba), strana: kotva === pohled.osoba ? 0 : 1, kotva, rodice: null, pred: [], po: [] };
  dolu(kmen.uzel, (x, g) => vztahPotomka(g + 1, osoby[x].sx));
  if (kotva !== pohled.osoba) nahoru({ uzel: kmen.uzel, strana: 0, pred: [], po: [] }, pohled.osoba, 0, '');   // jen značky „moji rodiče“ a „moji sourozenci“
  nahoru(kmen, kotva, 0, kotva === pohled.osoba ? '' : ` · ${osoby[kotva].n.split(' ')[0]}`);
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
