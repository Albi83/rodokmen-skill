// Data stránky Místa ze site.json (tools/export_web.py): places[] (obce s polohou a rody) a events[] (kdo byl kdy
// v které obci: narození, sňatek, úmrtí, bydliště s rokem). Nic se nedomýšlí; žijící lidé se na mapě neukazují.
// Podle webu Matrika (lunashirley/rodokmen-matrika, MIT), upraveno pro data tohoto skillu.
import site from '../data/site.json';
import { decadeOf, DECADES, setup, type Cluster, type MapData, type MapPlace, type MapRoute } from './map-core';

interface RawPlace { name: string; slug?: string; lat: number; lon: number; years?: [number, number] | null; hypothesis?: boolean;
  lines: { k: number; people: string[] }[] }
interface RawEvent { p: string; pl: string; y: number; t: 'birth' | 'marriage' | 'death' | 'residence' }
interface RawPerson { slug: string; name: string; years?: string; line?: number | null; living?: boolean; note?: string }

const S = site as unknown as {
  places: RawPlace[]; events?: RawEvent[]; people: Record<string, RawPerson>;
  lines: Record<string, { k: number; name: string; color: string }>;
  config: { mapa?: { kraje?: { B?: string; D?: string }; obce?: Record<string, { kraj?: Cluster; popisek?: [number, number]; kratce?: string }> } };
};

export const slugOf = (p: RawPlace) => p.slug || p.name.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const RAW = S.places;
export interface House { id: string; place: string; obec: string; cp: number; doba?: string; stav?: string; stav_text?: string;
  lidi: { slug: string | null; text: string }[]; kontext?: string;
  mapa?: { obrazek?: string; popis?: string; zdroj?: string; odkaz?: string } | null;
  majitele?: { zdroj?: string; rada: { rok?: number; kdo: string; jak?: string; sken?: string }[] } | null;
  dnes?: { img: string; w: number; h: number; dum: [number, number] | null } | null }
export const HOUSES_META = ((site as unknown as { houses?: { nadpis?: string; uvod?: string[]; jak_cist?: string; zdroj_dnes?: string } }).houses) ?? {};
export const HOUSES: House[] = ((site as unknown as { houses?: { domy?: House[] } }).houses?.domy) ?? [];
export const personName = (slug: string) => S.people[slug]?.name ?? slug;
const EVENTS = S.events ?? [];
const SHOW_LIVING = !!(site as unknown as { config?: { zijici?: boolean } }).config?.zijici;   // místní náhled se žijícími
const living = (slug: string) => { const p = S.people[slug]; return !p || (!SHOW_LIVING && (!!p.living || /Žijící/.test(p.note ?? ''))); };

const cz = (n: number, one: string, few: string, many: string) => `${n} ${n === 1 ? one : n >= 2 && n <= 4 ? few : many}`;
const nPeople = (n: number) => cz(n, 'člověk', 'lidé', 'lidí');
const nAnc = (n: number) => cz(n, 'předek', 'předci', 'předků');
const inPlaces = (n: number) => `${n === 2 || n === 3 || n === 4 ? 've' : 'v'} ${n} ${n === 1 ? 'obci' : 'obcích'}`;
const nLines = (n: number) => cz(n, 'rod', 'rody', 'rodů');
export const nPlaces = (n: number) => cz(n, 'místo', 'místa', 'míst');

let cache: MapData | null = null;

export function mapData(): MapData {
  if (cache) return cache;
  const geo = S.config.mapa?.obce ?? {};
  const placeIx = new Map(RAW.map((p, i) => [slugOf(p), i]));
  const presence = EVENTS.filter((e) => placeIx.has(e.pl) && !living(e.p));

  const peopleIx = new Map<string, number>();
  const people: MapData['people'] = [];
  const pIx = (slug: string) => {
    if (!peopleIx.has(slug)) {
      const w = S.people[slug];
      peopleIx.set(slug, people.length);
      people.push({ slug, name: w?.name ?? slug, yrs: w?.years ?? '', k: w?.line ?? 0, places: [] });
    }
    return peopleIx.get(slug)!;
  };

  const places: MapPlace[] = RAW.map((p) => {
    const slug = slugOf(p), g = geo[slug];
    const pres = presence.filter((x) => x.pl === slug);
    // rody v obci: lidé doložení událostí v obci; obec bez událostí ukáže, koho export k obci přiřadil (čárkovaně)
    const who = pres.length ? [...new Set(pres.map((x) => x.p))] : p.lines.flatMap((l) => l.people).filter((s) => !living(s));
    const byLine = new Map<number, number[]>();
    for (const s of who) {
      const k = S.people[s]?.line ?? 0;
      if (!byLine.has(k)) byLine.set(k, []);
      byLine.get(k)!.push(pIx(s));
    }
    const segs = [...byLine.entries()].sort((a, b) => a[0] - b[0]).map(([k, w]) => ({ k, who: w }));
    const ys = pres.map((x) => x.y).sort((a, b) => a - b);
    const years: [number, number] | null = ys.length ? [ys[0], ys[ys.length - 1]] : null;
    return {
      slug, name: p.name, short: g?.kratce ?? p.name, cluster: g?.kraj ?? 'X', lat: p.lat, lon: p.lon, lab: g?.popisek ?? [13, 4],
      hyp: p.hypothesis || !years ? 1 : 0, n: segs.reduce((a, s) => a + s.who.length, 0), segs, years,
      decs: [...new Set(ys.map(decadeOf))].sort((a, b) => a - b),
      evs: pres.map((x) => [pIx(x.p), x.y, x.t] as [number, number, string]),
    };
  });
  for (const x of presence) {
    const i = pIx(x.p), pl = placeIx.get(x.pl)!;
    if (!people[i].places.includes(pl)) people[i].places.push(pl);
  }

  // Stěhování: z místa narození do místa sňatku, jeden oblouk na cestu a rod, silnější s každým dalším člověkem.
  const routes: MapRoute[] = [];
  const byKey = new Map<string, MapRoute>();
  const evOf = new Map<string, typeof presence>();
  for (const e of presence) { if (!evOf.has(e.p)) evOf.set(e.p, []); evOf.get(e.p)!.push(e); }
  for (const [slug, evs] of evOf) {
    const birth = evs.find((e) => e.t === 'birth');
    if (!birth) continue;
    for (const m of evs.filter((e) => e.t === 'marriage' && e.pl !== birth.pl)) {
      const k = S.people[slug]?.line ?? 0;
      const key = `${birth.pl}>${m.pl}>${k}`;
      let r = byKey.get(key);
      if (!r) { r = { from: placeIx.get(birth.pl)!, to: placeIx.get(m.pl)!, k, ys: [], who: [], idx: 0, sign: 1 }; byKey.set(key, r); routes.push(r); }
      r.ys.push(m.y);
      r.who.push(pIx(slug));
    }
  }
  const seen = new Map<string, number>();   // cesty mezi stejnou dvojicí obcí se rozestoupí
  for (const r of routes) {
    const pair = [r.from, r.to].sort((a, b) => a - b).join('|');
    r.idx = (seen.get(pair) ?? -1) + 1;
    seen.set(pair, r.idx);
    r.sign = places[r.from].slug < places[r.to].slug ? 1 : -1;
  }

  const first = presence.length ? Math.min(...presence.map((x) => x.y)) : 1750;
  setup({ places, colors: {}, first });   // desetiletí podle dat dřív, než se podle nich počítá
  for (const p of places) p.decs = [...new Set(presence.filter((x) => x.pl === p.slug).map((x) => decadeOf(x.y)))].sort((a, b) => a - b);
  const perDec = DECADES.map((d) => {
    const xs = presence.filter((x) => decadeOf(x.y) === d);
    return { p: new Set(xs.map((x) => x.p)).size, v: new Set(xs.map((x) => x.pl)).size };
  });
  const cap = (head: string, p: number, v: number) => (p ? `${head}: ${nAnc(p)} ${inPlaces(v)}` : `${head}: nikdo doložen`);

  const colors: Record<string, string> = { 0: '#8a6d52' };
  for (const l of Object.values(S.lines)) colors[String(l.k)] = l.color;
  const s: Record<string, string> = {
    all: 'Celá mapa', B: S.config.mapa?.kraje?.B ?? 'Hlavní kraj', D: S.config.mapa?.kraje?.D ?? 'Druhý kraj', X: 'Další místa',
    play: 'Přehrát', pause: 'Zastavit', whole: 'Celé období', decade: 'Desetiletí', map: 'Mapa míst', view: 'Výřez mapy',
    list: 'Obce a města', people: 'Lidé podle rodů', houses: 'Domy', close: 'Zavřít', hl: 'Zvýrazněno na mapě', clear: 'Zrušit',
    hyp: 'zatím bez doloženého roku', offpanel: 'Mimo výřez', line0: 'Rodiče a prarodiče', nobody: 'nikdo doložen',
    open: 'Otevřít stránku', show: 'Ukázat místa a cesty: {name}', house_no: 'dům č. {cp}', map_link: 'Domy na mapě',
  };
  for (const p of places) {
    const nl = p.segs.filter((x) => x.k).length;
    s[`aria_${p.slug}`] = `${p.name}: ${p.n ? nPeople(p.n) : s.nobody}${p.hyp ? `, ${s.hyp}` : ''}`;
    s[`sub_${p.slug}`] = [p.years ? `Doloženo ${p.years[0]} až ${p.years[1]}` : s.hyp, nPeople(p.n), nl ? nLines(nl) : ''].filter(Boolean).join(' · ');
  }
  for (const l of Object.values(S.lines)) s[`line_${l.k}`] = l.name;

  const data: MapData = {
    lang: 'cs', places, routes, people,
    houses: places.map((p) => HOUSES.filter((h) => h.place === p.slug).map((h) => ({ cp: h.cp, id: h.id, text: h.stav_text, map: !!h.mapa }))),
    caps: DECADES.map((d, i) => cap(`${d}–${d + 9}`, perDec[i].p, perDec[i].v)),
    capAll: cap('Celé období', new Set(presence.map((x) => x.p)).size, new Set(presence.map((x) => x.pl)).size),
    hist: perDec.map((x) => x.p),
    note: null,
    urls: { person: '/osoba/', place: '/misto/' },
    colors,
    first,
    s,
  };
  setup(data);
  cache = data;
  return data;
}
