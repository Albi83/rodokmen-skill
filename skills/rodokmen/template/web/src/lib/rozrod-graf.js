// Rozrod, 1. část: z dat webu (site.json) udělá graf osob a partnerských svazků. Čistá logika bez DOM – testy tests/web/rozrod.test.mjs.
//
// Osoba a svazek jsou samostatné uzly. Dítě patří ke svazku, nikdy přímo k osobě ani k „poslednímu partnerovi“.
// Zdroje: 1) přímí předci a jejich rodiny (people, families),
//         2) boční příbuzní z volného textu (side) – jen ti, které text jednoznačně označuje za sourozence dítěte v linii;
//            ostatní (nevlastní sourozenci, první manželky, hromadné zápisy…) se nedomýšlejí a vrací se v `nezarazeni`,
//         3) nepovinný soubor data/rodiny.json (rodiny) – další osoby a svazky, formát v reference/data.md.

export const TYPY = ['manzelstvi', 'partnerstvi'];
export const STAVY = ['soucasny', 'ukonceny', 'rozvod', 'ovdoveni'];

const bezDiakritiky = (t) => String(t ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const slug = (t) => bezDiakritiky(t).replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

/** Řaditelné datum RRRRMMDD (chybějící měsíc a den = 0), nebo null, když v textu není rok. */
export function datum(text) {
  const t = String(text ?? '');
  const d = t.match(/(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})/);
  if (d) return +d[3] * 10000 + +d[2] * 100 + +d[1];
  const m = t.match(/(?:^|\D)(\d{1,2})[/.]\s*(\d{4})/);
  if (m && +m[1] >= 1 && +m[1] <= 12) return +m[2] * 10000 + +m[1] * 100;
  const y = t.match(/\d{4}/);
  return y ? +y[0] * 10000 : null;
}

/** Narození pro řazení: přesné datum z údaje „* …“, jinak rok z pole let. Rok úmrtí se za narození nikdy nevydává. */
export function narozeni(y, fakty = []) {
  const f = fakty.find((x) => typeof x === 'string' && x.startsWith('*'));
  const zFaktu = f ? datum(f.split(/[,(;]/)[0]) : null;
  if (zFaktu) return zFaktu;
  const t = String(y ?? '').trim();
  if (/^([?†–]|žil\b|po\b)/.test(t)) return null;
  return datum(t.split(/[–†]/)[0]);
}

/** Seřadí podle klíče od nejmenšího; položky bez klíče zůstanou na svém místě v pořadí dat (nic se nedomýšlí). */
export function seradZname(pole, klic) {
  const zname = pole.filter((x) => klic(x) != null).map((x, i) => [x, i]).sort((a, b) => klic(a[0]) - klic(b[0]) || a[1] - b[1]);
  let i = 0;
  return pole.map((x) => (klic(x) == null ? x : zname[i++][0]));
}

/** Sourozenci od nejstaršího; kdo narození nemá, je až za nimi v pořadí dat. */
export const seradDeti = (deti, klic) => deti.map((d, i) => [d, i])
  .sort(([a, i], [b, j]) => (klic(a) ?? Infinity) === (klic(b) ?? Infinity) ? i - j : (klic(a) ?? Infinity) - (klic(b) ?? Infinity))
  .map(([d]) => d);

const VICE = /^(další|děti|dvě|dva|tři|čtyři|sourozenci|bratři|sestry|dvojčata)(?=\s)|\ba jeho rodina|\bsourozenci\b/i;
const NEVLASTNI = /nevlastní|polorod/i;
// jméno smí předcházet příbuzenské slovo („bratr děda Františka“); velké písmeno odliší jméno od dalšího textu („sestra provdaná“)
const KOHO = '(?:\\s+(?:(?:pra)*d[ěe]d\\p{L}*|(?:pra)*bab\\p{L}*|otce|matky|táty|mámy)?\\s*(\\p{Lu}\\p{L}+))?';
const SOUROZENEC = '([Bb]ratr|[Ss]estra|[Ss]ourozenec|[Dd]vojče)';
const POKREVNI = new RegExp(`(?:^|[\\s,–-])${SOUROZENEC}(?=$|[\\s,.;(])${KOHO}`, 'u');
const POKREVNI_T = new RegExp(`^\\s*(?:(?:[Nn]ej)?(?:[Ss]tarší|[Mm]ladší)\\s+|[Pp]ravděpodobně\\s+|[Nn]ejspíš\\s+|[Ss]nad\\s+)*${SOUROZENEC}(?=$|[\\s,])${KOHO}`, 'u');
const DITE = /^\s*(?:(?:nej)?(?:starší|mladší)\s+)?(syn|dcera)\s+(\p{L}+)/iu;
// jméno ve 2. pádě proti 1. pádu: stačí začátek („Karla“ × „Karel“, „Marie“ × „Marie“)
const totez = (vPadu, jmeno) => { const a = bezDiakritiky(vPadu), b = bezDiakritiky(jmeno); return a.slice(0, 3) === b.slice(0, 3); };
// nejistota se musí týkat příbuzenství („nejspíš bratr“, „bratr (?)“), ne třeba data křtu („nejspíš 11. 5.“)
const NEJISTE = /(?:pravděpodobn\p{L}*|nejspíš|snad|možná|zřejmě|asi)\s+(?:\p{L}+\s+){0,2}(?:bratr|sestra|sourozenec|dvojče)(?!\p{L})|(?:bratr|sestra|sourozenec) \(\?\)/iu;
const PODMINKA = /(?:sourozenectví|příbuznost|vazba)[^.;]*(?:platí|nedolož|neprok|nejist)/i;

/**
 * Boční příbuzný z volného textu: { osoba, nejiste, kde } u jednoznačného sourozence, jinak { duvod }.
 * `dite` = jméno předka, u kterého je zápis vedený; `potomek` = jméno jeho dítěte v linii. Zápis může být vedený u sourozence
 * (kde = 'sourozenec'), nebo u rodiče („Dcera Karla, sestra Josefa“ u Karla; kde = 'dite').
 */
export function zaradBocniho({ name = '', text = '' }, dite = '', potomek = '') {
  const zacatek = text.split(/[.;]/)[0];
  if (VICE.test(name)) return { duvod: 'zápis popisuje víc osob' };
  if (NEVLASTNI.test(name) || NEVLASTNI.test(zacatek)) return { duvod: 'nevlastní sourozenec – z textu nelze určit svazek' };
  const vJmenu = name.match(POKREVNI);
  const vTextu = zacatek.match(POKREVNI_T);
  // „Syn Karla, bratr Josefa“ u Karla: obě jména musí sedět, jinak se nic netvrdí
  const jakoDite = zacatek.match(DITE);
  const deti = jakoDite && dite && totez(jakoDite[2], dite) ? zacatek.match(POKREVNI) : null;
  const m = vJmenu ?? vTextu ?? (deti?.[2] ? deti : null);
  if (!m) return { duvod: 'z textu není jisté, že jde o sourozence' };
  // „bratr Jana“ u Josefa není Josefův sourozenec: jméno v 2. pádě musí sedět na dítě v linii
  // – ledaže je to dítě v linii toho, u koho je zápis vedený: pak jde o další dítě téhož předka
  const cizi = m[2] && dite && !totez(m[2], dite);
  const uRodice = !!(m[2] && potomek && totez(m[2], potomek) && (cizi || m === deti));
  if (cizi && !uRodice) return { duvod: `text mluví o sourozenci jiné osoby (${m[2]})` };
  const jmeno = name.split(/\s*[,×]|\s+–\s+|\s*\((?=[^)]*(?:\d{4}|[*†]))/)[0].replace(/\s+z\s+čp\..*$/, '').trim();
  const zavorka = (name.match(/\(((?:[^()]|\([^()]*\))*\d{4}(?:[^()]|\([^()]*\))*)\)/) ?? [])[1]?.trim() ?? '';
  const y = /^\d{4}$/.test(zavorka) ? `* ${zavorka}` : zavorka;
  // přesný den jen když jeho rok souhlasí s rokem u jména
  const den = (text.match(/(?:\*|narozen\p{L}*|pokřtěn\p{L}*|křest)[^.;]*?(\d{1,2}\.\s*\d{1,2}\.\s*\d{4})/iu) ?? [])[1];
  const rok = narozeni(y);
  const presne = den ? datum(den) : null;
  const slovo = m[1].toLowerCase();
  return {
    osoba: { n: jmeno, y, t: text, sx: slovo === 'bratr' ? 'M' : slovo === 'sestra' ? 'F' : '',
      nar: presne && rok && Math.floor(presne / 10000) === Math.floor(rok / 10000) ? presne : rok },
    kde: uRodice ? 'dite' : 'sourozenec',
    nejiste: NEJISTE.test(name) || NEJISTE.test(zacatek) || PODMINKA.test(text),
  };
}

const jeNejista = (st) => st === 'prob' || st === 'mh';
const zijici = (o, letos) => {
  if (typeof o.zije === 'boolean') return o.zije;
  if (/žijící/i.test(o.note ?? '')) return true;
  if (/†|\d{4}\s*–\s*\D*\d{4}/.test(o.y ?? '')) return false;
  const n = narozeni(o.y, o.f);
  return n == null || Math.floor(n / 10000) > letos - 110;   // neznámé narození = raději chránit
};

/**
 * @param site        data webu (people, families, root, rodiny, config)
 * @param doplnky     misto(p), barva(p), rod(p) – stejné údaje na kartě jako ve Vývodu
 * @returns { osoby, svazky, vlastni, puvod, nezarazeni, problemy }
 *   vlastni[id] = svazky osoby v pořadí, puvod[id] = svazek rodičů
 */
export function sestavGraf(site, { misto = () => '', barva = () => '', rod = () => '', letos = new Date().getFullYear() } = {}) {
  const osoby = {}, svazky = {}, nezarazeni = [], problemy = [];
  const P = site.people ?? {};
  const ukazatZijici = !!site.config?.zijici;
  const skryte = new Set();

  for (const p of Object.values(P)) {
    osoby[p.slug] = { id: p.slug, n: p.name, y: p.years || '', pl: misto(p), sx: p.sex || '', c: barva(p), ln: rod(p),
      t: '', nejista: jeNejista(p.st), stranka: true, nar: narozeni(p.y, p.facts) };
  }

  // ---------- rodiny přímých předků ----------
  const parDle = new Map();
  const klicParu = (a, b) => [a ?? '?', b ?? '?'].sort().join(' + ');
  const svazek = (id, a, b, dalsi = {}) => (svazky[id] = { id, a, b, typ: null, stav: null, od: '', do: '', nejiste: false, bezdetny: false,
    poradi: null, deti: [], ...dalsi });
  for (const f of Object.values(site.families ?? {})) {
    const [a, b] = f.father ? [f.father, f.mother ?? null] : [f.mother, null];
    // export může u rodiny vrátit i sňatek s jiným partnerem – počítá se jen ten, který jednoho z téhle dvojice jmenuje
    const kmen = (x) => P[x]?.name.replace(/\s*\(.*$/, '').trim().split(/\s+/).at(-1).slice(0, 5);
    const snatek = b ? (f.marriage ?? []).find((m) => [a, b].some((x) => kmen(x) && m.includes(kmen(x)))) : undefined;
    const s = svazek(f.id, a, b, snatek ? { typ: 'manzelstvi', od: (snatek.replace(/^×\s*/, '').match(/^(?:asi |kolem |před |po )?[\d.\s/]*\d{4}/) ?? [''])[0].trim() } : {});
    parDle.set(klicParu(a, b), s);
    const rodiceNejisti = [a, b].some((x) => x && osoby[x]?.nejista);
    for (const d of f.children ?? []) if (osoby[d]) s.deti.push({ id: d, nejiste: rodiceNejisti });
  }

  // ---------- data/rodiny.json ----------
  const R = site.rodiny ?? {};
  const naSlug = (x) => (typeof x === 'number' ? (site.aliases?.[x] ?? Object.values(P).find((p) => p.k === x)?.slug) : Object.hasOwn(R.osoby ?? {}, x) ? `r-${slug(x)}` : undefined);
  const nahrazeni = new Set();   // boční příbuzní, které rodiny.json vede jako osobu
  for (const [klic, o] of Object.entries(R.osoby ?? {})) {
    const id = `r-${slug(klic)}`;
    if (osoby[id]) { problemy.push(`osoba „${klic}“ má po převodu na adresu stejný klíč jako jiná`); continue; }
    if (o.bok) nahrazeni.add(`${o.bok.k}|${o.bok.n}`);
    const skryt = !ukazatZijici && zijici(o, letos);
    if (skryt) skryte.add(id);
    osoby[id] = { id, n: skryt ? 'Žijící osoba' : o.n || '(jméno neznáme)', y: skryt ? '' : o.y || '', pl: skryt ? '' : o.misto || '', sx: o.sex || '',
      c: '', ln: '', t: skryt ? '' : o.t || '', nejista: jeNejista(o.st), stranka: false, nar: narozeni(o.y, o.f) };
  }
  const maRodice = new Map();
  for (const s of Object.values(svazky)) for (const d of s.deti) maRodice.set(d.id, s.id);
  (R.svazky ?? []).forEach((z, i) => {
    const kde = `svazek č. ${i + 1}`;
    const partneri = (z.partneri ?? []).filter((x) => x != null);
    const ids = partneri.map(naSlug);
    if (!ids.length || ids.length > 2 || ids.some((x) => !x || !osoby[x]) || ids[0] === ids[1]) { problemy.push(`${kde}: partneři ${JSON.stringify(z.partneri)} neodpovídají žádným osobám`); return; }
    if (z.typ && !TYPY.includes(z.typ)) problemy.push(`${kde}: neznámý typ „${z.typ}“ (${TYPY.join(', ')})`);
    if (z.stav && !STAVY.includes(z.stav)) problemy.push(`${kde}: neznámý stav „${z.stav}“ (${STAVY.join(', ')})`);
    if (z.stav === 'rozvod' && z.typ !== 'manzelstvi') problemy.push(`${kde}: rozvod patří jen k manželství`);
    const [a, b = null] = ids;
    // Týž pár jako rodina přímých předků = tentýž svazek, jen doplněný. Dva svazky téhož páru (rozvod a nová svatba) rozliší `novy`.
    const s = (!z.novy && parDle.get(klicParu(a, b))) || svazek(z.id ? `z-${slug(z.id)}` : `z-${i + 1}`, a, b);
    if (!parDle.has(klicParu(a, b))) parDle.set(klicParu(a, b), s);
    const chranit = !ukazatZijici && ids.some((x) => skryte.has(x) || (P[x] && zijici({ note: P[x].note, y: P[x].y, f: P[x].facts }, letos)));
    if (!chranit) Object.assign(s, { typ: TYPY.includes(z.typ) ? z.typ : s.typ, stav: STAVY.includes(z.stav) && (z.stav !== 'rozvod' || z.typ === 'manzelstvi') ? z.stav : s.stav,
      od: z.od || s.od, do: z.do || s.do, bezdetny: !!z.bezdetny });
    if (z.nejiste) s.nejiste = true;
    s.poradi = z.poradi ?? s.poradi;
    s.odRazeni = datum(z.od);
    for (const x of z.deti ?? []) {
      const o = x !== null && typeof x === 'object' ? x : { o: x };
      const d = naSlug(o.o);
      if (!d || !osoby[d]) { problemy.push(`${kde}: dítě ${JSON.stringify(o.o)} neodpovídá žádné osobě`); continue; }
      const drive = maRodice.get(d);
      if (drive === s.id) { if (o.nejiste) s.deti.find((y) => y.id === d).nejiste = true; continue; }
      if (drive) { problemy.push(`${kde}: ${osoby[d].n} už má jiné rodiče (${drive}) – ponechávám původní`); continue; }
      if (d === a || d === b) { problemy.push(`${kde}: ${osoby[d].n} je zároveň rodič i dítě`); continue; }
      maRodice.set(d, s.id);
      s.deti.push({ id: d, nejiste: !!o.nejiste });
    }
    if (s.bezdetny && s.deti.length) { problemy.push(`${kde}: je označený jako bezdětný, ale má děti`); s.bezdetny = false; }
  });

  // ---------- boční příbuzní z volného textu ----------
  const pouzite = new Set(Object.keys(osoby));
  for (const p of Object.values(P)) {
    const vLinii = Object.values(site.families ?? {}).filter((f) => f.father === p.slug || f.mother === p.slug);
    const rodina = vLinii.length === 1 ? vLinii[0] : null;   // svazek, ze kterého pokračuje linie
    for (const b of p.side ?? []) {
      if (nahrazeni.has(`${p.k}|${b.name}`)) continue;
      let z = zaradBocniho(b, p.name, P[rodina?.children?.[0]]?.name);
      const sid = z.kde === 'dite' ? rodina.id : p.family, s = sid && svazky[sid];
      if (!z.duvod && !s) z = { duvod: 'rodiče neznáme' };
      // u rodiče musí sedět i věk: rok narození je známý a rodiči bylo 14–60 let
      if (z.kde === 'dite') {
        const vek = z.osoba.nar && osoby[p.slug].nar ? Math.floor(z.osoba.nar / 10000) - Math.floor(osoby[p.slug].nar / 10000) : null;
        if (vek == null || vek < 14 || vek > 60) z = { duvod: 'zápis je vedený u rodiče a věk vazbu nepotvrzuje' };
      }
      if (z.duvod) { nezarazeni.push({ svazek: sid ?? null, u: p.slug, n: b.name, t: b.text, duvod: z.duvod }); continue; }
      const rok = z.osoba.nar && Math.floor(z.osoba.nar / 10000);
      const tyz = s.deti.some(({ id }) => { const o = osoby[id]; return slug(o.n) === slug(z.osoba.n) && !!rok && !!o.nar && Math.floor(o.nar / 10000) === rok; });
      if (tyz) continue;   // táž osoba zapsaná u dvou sourozenců nebo už jako přímý předek
      const zaklad = `b-${slug(`${z.osoba.n} ${rok ?? ''}`)}`;
      let id = zaklad;
      for (let i = 2; pouzite.has(id); i++) id = `${zaklad}-${i}`;
      pouzite.add(id);
      // barvu rodu dědí sourozenec v linii od téhož otce, proto ji má mít i tady
      const v = z.kde === 'dite' ? rodina.children[0] : p.slug;
      osoby[id] = { id, pl: '', c: osoby[v].c, ln: osoby[v].ln, nejista: false, stranka: false, ...z.osoba };
      s.deti.push({ id, nejiste: z.nejiste || [s.a, s.b].some((x) => x && osoby[x]?.nejista) });
    }
  }

  // ---------- řazení ----------
  for (const s of Object.values(svazky)) s.deti = seradDeti(s.deti, (d) => osoby[d.id].nar);
  const vlastni = {}, puvod = {};
  for (const s of Object.values(svazky)) {
    for (const x of [s.a, s.b]) if (x) (vlastni[x] ??= []).push(s.id);
    for (const d of s.deti) puvod[d.id] = s.id;
  }
  // Svazky osoby: ruční pořadí, jinak začátek svazku nebo narození prvního dítěte; bez údaje zůstává pořadí z dat.
  for (const [x, ids] of Object.entries(vlastni)) {
    const rucni = ids.every((i) => svazky[i].poradi != null);
    const klic = (i) => (rucni ? svazky[i].poradi : svazky[i].odRazeni ?? datum(svazky[i].od) ?? osoby[svazky[i].deti[0]?.id]?.nar ?? null);
    vlastni[x] = seradZname(ids, klic);
  }
  // barva rodu: Vývod ji má až od pradědečků výš, tady ji potomci dědí po otci, jinak po matce
  const barvi = (id, videno = new Set()) => {
    const o = osoby[id]; if (o.c || videno.has(id)) return o; videno.add(id);
    const s = svazky[puvod[id]]; if (!s) return o;
    for (const r of [s.a, s.b].filter(Boolean).sort((q, w) => (osoby[q].sx === 'M' ? 0 : 1) - (osoby[w].sx === 'M' ? 0 : 1))) { const z = barvi(r, videno); if (z.c) { o.c = z.c; o.ln = z.ln; break; } }
    return o;
  };
  for (const id of Object.keys(osoby)) barvi(id);
  return { osoby, svazky, vlastni, puvod, nezarazeni, problemy };
}
