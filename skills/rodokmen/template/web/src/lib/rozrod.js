// Rozrod, 2. část: z grafu (rozrod-graf.js) vybere potomky zvolené osoby, spočítá generace a pojmenuje vztahy. Bez DOM a bez rozměrů.

export const GENERACI = 5;   // včetně vybrané osoby
const POTOMEK = [
  { M: 'syn', F: 'dcera', '': 'dítě' },
  { M: 'vnuk', F: 'vnučka', '': 'vnouče' },
];
const DRUHY_PAD = { syn: 'syna', dcera: 'dcery', dítě: 'dítěte', vnuk: 'vnuka', vnučka: 'vnučky', vnouče: 'vnoučete' };

/** Vztah potomka k vybrané osobě; gen 1 = vybraná osoba. */
export function vztahPotomka(gen, sx = '') {
  if (gen < 2) return '';
  const [zaklad, pra] = gen === 2 ? [POTOMEK[0], 0] : [POTOMEK[1], gen - 3];
  return 'pra'.repeat(pra) + (zaklad[sx] ?? zaklad['']);
}
const vDruhemPade = (v) => { const [, pra, z] = v.match(/^((?:pra)*)(.*)$/); return pra + (DRUHY_PAD[z] ?? z); };

/** Název řádku generace; gen 1 = vybraná osoba. */
export const nazevGenerace = (gen) => (gen === 1 ? 'výchozí osoba' : gen === 2 ? 'děti' : 'pra'.repeat(gen - 3) + 'vnoučata');

/** Vztah partnera: „manželka syna“, „bývalá partnerka“. Bez známého druhu svazku nic netvrdí, nejvýš že jde o rodiče dětí. */
export function vztahPartnera(s, sx, vztahOsoby) {
  const z = sx === 'F', q = vztahOsoby ? ' ' + vDruhemPade(vztahOsoby) : '';
  const byvaly = s.stav === 'rozvod' || s.stav === 'ukonceny' ? (z ? 'bývalá ' : sx === 'M' ? 'bývalý ' : 'bývalý/á ') : '';
  if (s.typ === 'manzelstvi') return byvaly + (z ? 'manželka' : sx === 'M' ? 'manžel' : 'manžel/ka') + q;
  if (s.typ === 'partnerstvi') return byvaly + (z ? 'partnerka' : sx === 'M' ? 'partner' : 'partner/ka') + q;
  if (s.deti.length) return z ? 'matka dětí' : sx === 'M' ? 'otec dětí' : 'druhý rodič';
  return 'druh svazku neznáme';
}

/** Popisek svazku. Druh a stav jsou nezávislé; co v datech není, se neuvádí. */
export function popisSvazku(s) {
  const druh = { manzelstvi: 'manželství', partnerstvi: 'partnerství bez sňatku' }[s.typ] ?? 'druh svazku neuveden';
  const stav = { soucasny: 'současné', ukonceny: 'ukončené', rozvod: 'rozvedené', ovdoveni: 'ukončené úmrtím' }[s.stav] ?? '';
  const doba = s.od && s.do ? `${s.od} – ${s.do}` : s.od ? (s.stav === 'soucasny' ? `od ${s.od}` : s.od) : s.do ? `do ${s.do}` : '';
  return [druh, stav, doba, s.bezdetny ? 'bezdětné' : '', s.nejiste ? 'nejistý svazek' : ''].filter(Boolean).join(' · ');
}

/**
 * Strom potomků. Uzel: { id, gen, vztah, nejiste, svazky, dal, odkaz }
 *   svazky: [{ id, svazek, partner, vztah, odkaz, deti: [uzel] }] v pořadí vztahů
 *   dal   = počet dětí, které se do zobrazených generací nevešly
 *   odkaz = osoba (nebo děti svazku) už je ve stromu jinde (sňatek příbuzných) – podruhé se nerozvětvuje
 */
export function sestavRozrod(graf, vychozi, generaci = GENERACI) {
  const { osoby, svazky, vlastni } = graf;
  if (!osoby[vychozi]) return null;
  // Po generacích (do šířky), aby první výskyt osoby byl vždy ten nejblíž vybrané osobě.
  const osobaJe = new Set([vychozi]), svazekJe = new Set();
  const koren = { id: vychozi, gen: 1, vztah: '', nejiste: false, svazky: [], dal: 0, odkaz: false };
  let rada = [koren];
  while (rada.length) {
    const dalsi = [];
    for (const u of rada) {
      if (u.odkaz) continue;
      for (const sid of vlastni[u.id] ?? []) {
        const s = svazky[sid], partner = s.a === u.id ? s.b : s.a;
        const uz = { id: sid, svazek: s, partner, vztah: partner ? vztahPartnera(s, osoby[partner].sx, u.vztah) : '', odkaz: svazekJe.has(sid), deti: [] };
        u.svazky.push(uz);
        if (uz.odkaz) continue;
        svazekJe.add(sid);
        if (u.gen >= generaci) { u.dal += s.deti.length; continue; }
        for (const d of s.deti) {
          const n = { id: d.id, gen: u.gen + 1, vztah: vztahPotomka(u.gen + 1, osoby[d.id].sx), nejiste: d.nejiste, svazky: [], dal: 0, odkaz: osobaJe.has(d.id) };
          osobaJe.add(d.id);
          uz.deti.push(n);
          dalsi.push(n);
        }
      }
    }
    rada = dalsi;
  }
  return koren;
}

/** Známí rodiče osoby pro navigaci mimo strom: [{ id, vztah, nejiste }], otec první. Do rozrodu samotného nepatří. */
export function rodiceOsoby({ osoby, svazky, puvod }, id) {
  const s = svazky[puvod[id]];
  if (!s) return [];
  const nejiste = !!s.deti.find((d) => d.id === id)?.nejiste;
  const poradi = { M: 0, '': 1, F: 2 };
  return [s.a, s.b].filter((x) => x && osoby[x])
    .map((x) => ({ id: x, vztah: { M: 'otec', F: 'matka' }[osoby[x].sx] ?? 'rodič', nejiste: nejiste || osoby[x].nejista }))
    .sort((a, b) => poradi[osoby[a.id].sx ?? ''] - poradi[osoby[b.id].sx ?? '']);
}

/** Projde všechny uzly potomků. */
export function projdi(uzel, fn) {
  fn(uzel);
  for (const s of uzel.svazky) for (const d of s.deti) projdi(d, fn);
}

/** Cesta od osoby přes rodiče k nejbližšímu přímému předkovi (má vlastní stránku a Vývod); bez něj přes partnera. */
export function kotva(graf, id) {
  const { osoby, svazky, puvod, vlastni } = graf;
  const videno = new Set([id]);
  let rada = [id];
  while (rada.length) {
    const dalsi = [];
    for (const x of rada) {
      const s = svazky[puvod[x]];
      const okoli = [...(s ? [s.a, s.b] : []), ...(vlastni[x] ?? []).flatMap((i) => [svazky[i].a, svazky[i].b, ...svazky[i].deti.map((d) => d.id)])];
      for (const o of okoli) if (o && !videno.has(o)) { if (osoby[o].stranka) return o; videno.add(o); dalsi.push(o); }
    }
    rada = dalsi;
  }
  return null;
}
