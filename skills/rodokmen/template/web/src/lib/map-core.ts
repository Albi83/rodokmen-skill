// The map of places, shared by the build (MistaView, village locator maps) and the browser
// (src/scripts/mista.ts): projection, fitting, geometry and markup. Pure TypeScript, no DOM, so the first paint is
// the real map with no JS and the island moves the very same elements.
// Převzato z webu Matrika (lunashirley/rodokmen-matrika, MIT), bez podkladu s reliéfem: plocha papíru,
// projekce equirectangular, x zkrácené cos(střední šířky). Marks: one per village, a donut split by family line, radius by the square root of people, dashed for
// villages without an attested year. Arcs: birthplace to wedding place, bulging 25 % of their length.
export interface Bounds { west: number; east: number; south: number; north: number }
/** Hranice, ve kterých se mapa smí posouvat: obce s okrajem (bez reliéfu jen papír). */
export let BOUNDS: Bounds = { west: 12, east: 19, south: 48.5, north: 51.1 };
export let KX = Math.cos((49.8 * Math.PI) / 180) * 111.195;   // km per degree of longitude
/** Line colours from the site data (web.json / LINE_COLORS), k → CSS colour. */
let COLORS: Record<string, string> = {};
export function setup(d: { places: { lon: number; lat: number }[]; colors: Record<string, string>; first?: number }) {
  COLORS = d.colors;
  if (d.first) setDecades(d.first);
  if (!d.places.length) return;
  const lo = Math.min(...d.places.map((p) => p.lon)), hi = Math.max(...d.places.map((p) => p.lon));
  const la = Math.min(...d.places.map((p) => p.lat)), lb = Math.max(...d.places.map((p) => p.lat));
  const mx = Math.max((hi - lo) * 0.35, 0.15), my = Math.max((lb - la) * 0.35, 0.1);
  BOUNDS = { west: lo - mx, east: hi + mx, south: la - my, north: lb + my };
  KX = Math.cos((((la + lb) / 2) * Math.PI) / 180) * 111.195;
}
export const KY = 111.195;                                              // km per degree of latitude
/** Desetiletí časové osy: od prvního doloženého (zaokrouhleno dolů na 50 let) do 2000; nastaví setup(). */
export let DECADES = Array.from({ length: 26 }, (_, i) => 1750 + i * 10);
export const decadeOf = (y: number) => Math.min(2000, Math.max(DECADES[0], Math.floor(y / 10) * 10));
export function setDecades(first: number) {
  const start = Math.min(1750, Math.floor(first / 50) * 50);
  DECADES = Array.from({ length: (2000 - start) / 10 + 1 }, (_, i) => start + i * 10);
}

export type Cluster = 'B' | 'D' | 'X';
export interface MapPlace {
  slug: string; name: string; short: string; cluster: Cluster; lat: number; lon: number;
  lab: [number, number];          // label offset from the mark centre (hand-set; x < 0 = label on the left)
  hyp: 0 | 1;                     // no attested year yet
  n: number;                      // people (not living) attested there
  segs: { k: number; who: number[] }[];   // by family line (k 0 = parents and grandparents), indexes into people
  years: [number, number] | null;
  decs: number[];                 // decades with an attested ancestor there
  evs: [number, number, string][]; // [person index, year, type] – kdo tu kdy byl (stránka obce)
}
export interface MapRoute { from: number; to: number; k: number; ys: number[]; who: number[]; idx: number; sign: 1 | -1 }
export interface MapPerson { slug: string; name: string; yrs: string; k: number; places: number[] }
export interface MapHouse { cp: number; id?: string; text?: string; map?: boolean }   // map: on /misto/<slug>/mapa/
export interface MapData {
  lang: string;
  places: MapPlace[];
  routes: MapRoute[];
  people: MapPerson[];
  houses: MapHouse[][];          // per place
  caps: string[];                // caption per decade (same order as DECADES)
  capAll: string;
  hist: number[];                // people per decade, for the scrubber bars
  note: { route: number; lines: string[] } | null;
  urls: { person: string; place: string };
  colors: Record<string, string>;   // line k → colour
  first: number;                     // první doložený rok (začátek časové osy)
  s: Record<string, string>;
}

export interface View { lon: number; lat: number; s: number }   // s = pixels per km
export interface MarkOpts { rMin: number; rMax: number; labels?: boolean; arcs?: boolean; note?: boolean }

/** The view that fits these places into W x H with padding, at most maxS px per km. */
export function fit(pts: { lon: number; lat: number }[], W: number, H: number, padX: number, padY: number, maxS: number, minS = 1): View {
  const lo = Math.min(...pts.map((p) => p.lon)), hi = Math.max(...pts.map((p) => p.lon));
  const la = Math.min(...pts.map((p) => p.lat)), lb = Math.max(...pts.map((p) => p.lat));
  const dxk = Math.max((hi - lo) * KX, 0.5), dyk = Math.max((lb - la) * KY, 0.5);
  const s = Math.max(Math.min((W - 2 * padX) / dxk, (H - 2 * padY) / dyk, maxS), minS);
  let lon = (lo + hi) / 2, lat = (la + lb) / 2;
  const hl = W / 2 / (KX * s), ha = H / 2 / (KY * s);     // keep the relief under the whole view where it can
  lon = hl * 2 < BOUNDS.east - BOUNDS.west ? Math.min(BOUNDS.east - hl, Math.max(BOUNDS.west + hl, lon)) : (BOUNDS.east + BOUNDS.west) / 2;
  lat = ha * 2 < BOUNDS.north - BOUNDS.south ? Math.min(BOUNDS.north - ha, Math.max(BOUNDS.south + ha, lat)) : (BOUNDS.north + BOUNDS.south) / 2;
  return { lon, lat, s };
}

export const projector = (v: View, W: number, H: number) => (lon: number, lat: number): [number, number] =>
  [W / 2 + (lon - v.lon) * KX * v.s, H / 2 - (lat - v.lat) * KY * v.s];

export function radii(d: MapData, rMin: number, rMax: number): number[] {
  const rs = d.places.map((p) => Math.sqrt(p.n));
  const lo = Math.min(...rs), hi = Math.max(...rs);
  return rs.map((r) => rMin + (rMax - rMin) * (hi === lo ? 0 : (r - lo) / (hi - lo)));
}

/** Podkladová mapa: dlaždice OpenStreetMap. Každá se umístí rohy do projekce schématu (uvnitř jedné dlaždice je rozdíl
 *  mezi jejich projekcí a touto zanedbatelný); úroveň přiblížení podle měřítka, aby dlaždice měla na obrazovce ~300 px. */
export interface Tile { k: string; href: string; x: number; y: number; w: number; h: number }
export function tiles(v: View, W: number, H: number): Tile[] {
  let z = Math.round(Math.log2((40075.017 * Math.cos((v.lat * Math.PI) / 180) * v.s) / 300));
  z = Math.max(4, Math.min(16, z));
  const n = 2 ** z, px = projector(v, W, H);
  const lonAt = (x: number) => v.lon + (x - W / 2) / (KX * v.s), latAt = (y: number) => v.lat - (y - H / 2) / (KY * v.s);
  const tx = (lon: number) => Math.floor(((lon + 180) / 360) * n);
  const ty = (lat: number) => { const r = (lat * Math.PI) / 180; return Math.floor(((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * n); };
  const lonOf = (x: number) => (x / n) * 360 - 180, latOf = (y: number) => (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / n))) * 180) / Math.PI;
  const x0 = Math.max(0, tx(lonAt(0))), x1 = Math.min(n - 1, tx(lonAt(W))), y0 = Math.max(0, ty(latAt(0))), y1 = Math.min(n - 1, ty(latAt(H)));
  if ((x1 - x0 + 1) * (y1 - y0 + 1) > 120) return [];
  const out: Tile[] = [];
  for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) {
    const [ax, ay] = px(lonOf(x), latOf(y)), [bx, by] = px(lonOf(x + 1), latOf(y + 1));
    out.push({ k: `${z}/${x}/${y}`, href: `https://tile.openstreetmap.org/${z}/${x}/${y}.png`, x: ax, y: ay, w: bx - ax + 0.6, h: by - ay + 0.6 });
  }
  return out;
}
export const tileSvg = (t: Tile) => `<image data-k="${t.k}" href="${t.href}" x="${f1(t.x)}" y="${f1(t.y)}" width="${f1(t.w)}" height="${f1(t.h)}" preserveAspectRatio="none"/>`;

export interface Geom {
  tiles: Tile[];
  marks: [number, number][];
  labels: { x: number; y: number; anchor: 'start' | 'end'; crowd?: boolean }[];
  arcs: { d: string; head: string }[];
  note: { x: number; y: number; line: [number, number, number, number] } | null;   // text start, leader line (local to x, y)
}

const f1 = (n: number) => n.toFixed(1);
// Label widths are estimated (the build has no fonts): Source Sans 3 semibold at 14 px averages about 7.6 px.
const labelW = (s: string) => s.length * 7.6 + 4;

type Box = [number, number, number, number];   // x0, y0, x1, y1
const hit = (a: Box, b: Box) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];

/** The annotation for the end mark of the long move: the free spot nearest to the mark that stays inside the panel and
 *  covers no label and no other mark, with a leader line from the mark's rim to the box. Stateless like the label
 *  flip, so zooming can move it but never leaves it half outside or on top of a name. */
function placeNote(d: MapData, marks: [number, number][], labels: Geom['labels'], r: number[], W: number, H: number, full: boolean): Geom['note'] {
  const to = d.routes[d.note!.route].to, [mx, my] = marks[to], R = r[to] + 12;
  const lines = d.note!.lines, w = Math.max(...lines.map((s) => s.length)) * 6.5 + 6, h = lines.length * 16 + 4;
  const obstacles: Box[] = [];
  d.places.forEach((p, i) => {
    const lw = labelW(full ? p.name : p.short), l = labels[i];
    obstacles.push(l.anchor === 'start' ? [l.x, l.y - 13, l.x + lw, l.y + 5] : [l.x - lw, l.y - 13, l.x, l.y + 5]);
    if (i !== to) obstacles.push([marks[i][0] - r[i] - 9, marks[i][1] - r[i] - 9, marks[i][0] + r[i] + 9, marks[i][1] + r[i] + 9]);
  });
  let best: { box: Box; cost: number } | null = null;
  for (let bx = mx - w - R - 6; bx <= mx + R + 6; bx += 10) {
    for (let by = my - h - R - 6; by <= my + R + 130; by += 8) {
      const box: Box = [bx, by, bx + w, by + h];
      if (box[0] < 4 || box[2] > W - 4 || box[1] < 4 || box[3] > H - 4) continue;
      const nx = Math.min(Math.max(mx, box[0]), box[2]), ny = Math.min(Math.max(my, box[1]), box[3]);
      const dist = Math.hypot(nx - mx, ny - my);
      if (dist < R) continue;
      const cost = dist + 400 * obstacles.filter((o) => hit(box, o)).length;
      if (!best || cost < best.cost) best = { box, cost };
    }
  }
  const box: Box = best?.box ?? [mx + 30, my + 36, mx + 30 + w, my + 36 + h];
  const x = box[0], y = box[1] + 13;
  const nx = Math.min(Math.max(mx, box[0]), box[2]), ny = Math.min(Math.max(my, box[1] + 2), box[3] - 2);
  const len = Math.hypot(nx - mx, ny - my) || 1;
  const sx = mx + ((nx - mx) / len) * (R - 4), sy = my + ((ny - my) / len) * (R - 4);
  return { x, y, line: [sx - x, sy - y, nx - x - ((nx - mx) / len) * 3, ny - y - ((ny - my) / len) * 3] };
}

export function geometry(d: MapData, v: View, W: number, H: number, r: number[], full = false): Geom {
  const px = projector(v, W, H);
  const marks = d.places.map((p) => px(p.lon, p.lat));
  const tl = tiles(v, W, H);
  // Labels keep clear of each other and of the marks: the biggest villages place first on their hand-set side (GEO);
  // a label that would cover one already placed tries the other side, then a step up or down, and takes the clearest;
  // where none is clear (the whole region at once), the smaller village's label waits for a zoom or a selection.
  type Box = [number, number, number, number];
  const over = (a: Box, c: Box) => Math.max(0, Math.min(a[2], c[2]) - Math.max(a[0], c[0])) * Math.max(0, Math.min(a[3], c[3]) - Math.max(a[1], c[1]));
  const markBox = (j: number): Box => [marks[j][0] - r[j], marks[j][1] - r[j], marks[j][0] + r[j], marks[j][1] + r[j]];
  const labels: Geom['labels'] = new Array(d.places.length);
  const placed: Box[] = [];
  for (const i of d.places.map((_, k) => k).sort((a, c) => r[c] - r[a])) {
    const p = d.places[i], [x, y] = marks[i], w = labelW(full ? p.name : p.short), [hx, hy] = p.lab;
    let best: { x: number; y: number; anchor: 'start' | 'end'; box: Box } | null = null, bestHit = Infinity;
    for (const [dx0, dy] of [[hx, hy], [-hx, hy], [hx, hy - 12], [hx, hy + 12], [-hx, hy - 12], [-hx, hy + 12], [hx, hy - 22], [hx, hy + 22], [-hx, hy - 22], [-hx, hy + 22]]) {
      let dx = dx0;
      if (dx > 0 && x + dx + (r[i] - 6) + w > W - 4) dx = -dx;           // never leave the panel (narrow phone panels)
      else if (dx < 0 && x + dx - (r[i] - 6) - w < 4) dx = -dx;
      const lx = x + dx + (dx > 0 ? r[i] - 6 : -(r[i] - 6)), ly = y + dy;
      const box: Box = dx > 0 ? [lx - 2, ly - 14, lx + w + 4, ly + 6] : [lx - w - 4, ly - 14, lx + 2, ly + 6];
      const hit = placed.reduce((sum, c) => sum + over(box, c), 0) + d.places.reduce((sum, _, j) => sum + (j === i ? 0 : over(box, markBox(j)) * 0.5), 0);
      if (hit < bestHit) { bestHit = hit; best = { x: lx, y: ly, anchor: dx > 0 ? 'start' : 'end', box }; }
      if (hit === 0) break;
    }
    const crowd = bestHit > 40;
    if (!crowd) placed.push(best!.box);
    labels[i] = { x: best!.x, y: best!.y, anchor: best!.anchor, ...(crowd && { crowd }) };
  }
  const arcs = d.routes.map((rt) => {
    const [ax, ay] = marks[rt.from], [bx, by] = marks[rt.to];
    const dx = bx - ax, dy = by - ay, len = Math.hypot(dx, dy) || 1;
    const bulge = Math.max(18, len * 0.25) * (1 + rt.idx * 0.55) * rt.sign;
    const cx = (ax + bx) / 2 - (dy / len) * bulge, cy = (ay + by) / 2 + (dx / len) * bulge;
    // start and end sit on the mark rims, not their centres
    const ra = r[rt.from] * 0.8, rb = r[rt.to] * 0.8;
    const l0 = Math.hypot(cx - ax, cy - ay) || 1, l1 = Math.hypot(cx - bx, cy - by) || 1;
    const sx = ax + ((cx - ax) / l0) * ra, sy = ay + ((cy - ay) / l0) * ra, ex = bx + ((cx - bx) / l1) * rb, ey = by + ((cy - by) / l1) * rb;
    const t = 0.56, u = 1 - t;
    const mx = u * u * sx + 2 * u * t * cx + t * t * ex, my = u * u * sy + 2 * u * t * cy + t * t * ey;
    const tx = 2 * u * (cx - sx) + 2 * t * (ex - cx), ty = 2 * u * (cy - sy) + 2 * t * (ey - cy);
    return { d: `M${f1(sx)},${f1(sy)}Q${f1(cx)},${f1(cy)} ${f1(ex)},${f1(ey)}`, head: `translate(${f1(mx)},${f1(my)}) rotate(${f1((Math.atan2(ty, tx) * 180) / Math.PI)})` };
  });
  const note = d.note ? placeNote(d, marks, labels, r, W, H, full) : null;
  return { tiles: tl, marks, labels, arcs, note };
}

/** Fill colour of a family line (barva rodu z dat; 0 = rodiče a prarodiče). */
export const lineColor = (k: number) => COLORS[String(k)] ?? 'var(--line-0)';

function ring(r0: number, r1: number, a0: number, a1: number): string {
  if (a1 - a0 >= Math.PI * 2 - 1e-3) return ring(r0, r1, a0, a0 + Math.PI) + ring(r0, r1, a0 + Math.PI, a0 + Math.PI * 2);
  const p = (r: number, a: number) => `${f1(r * Math.cos(a))},${f1(r * Math.sin(a))}`;
  const big = a1 - a0 > Math.PI ? 1 : 0;
  return `M${p(r1, a0)}A${f1(r1)},${f1(r1)} 0 ${big} 1 ${p(r1, a1)}L${p(r0, a1)}A${f1(r0)},${f1(r0)} 0 ${big} 0 ${p(r0, a0)}Z`;
}

/** The donut of one village: line shares around a paper hole. Also used for the legend. */
export function donut(segs: { k: number; n: number }[], r: number): string {
  const total = segs.reduce((a, s) => a + s.n, 0) || 1;
  let a = -Math.PI / 2;
  const r0 = r * 0.52;
  return segs.slice().sort((x, y) => x.k - y.k).map((s) => {
    const da = (s.n / total) * Math.PI * 2;
    const path = `<path class="mk-seg" d="${ring(r0, r, a, a + da)}" style="fill:${lineColor(s.k)}"/>`;
    a += da;
    return path;
  }).join('') + `<circle class="mk-hole" r="${f1(r0)}"/>`;
}

const escA = (s: string) => s.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');

export interface SvgOpts extends MarkOpts { interactive: boolean; full?: boolean; sel?: number | null; onlySel?: boolean }

/** Everything inside the <svg>: relief, arcs, marks, labels, note. Elements carry data-i for the island. */
export function svgInner(d: MapData, g: Geom, r: number[], o: SvgOpts): string {
  let out = o.interactive ? `<g class="m-tiles" aria-hidden="true">${g.tiles.map(tileSvg).join('')}</g>` : '';
  if (o.arcs !== false) {
    out += '<g class="m-arcs">' + d.routes.map((rt, i) => {
      const w = Math.min(4.6, 1.5 + 1.1 * (rt.ys.length - 1)) * (rt.k === 0 ? 1.25 : 1);
      const c = rt.k === 0 ? 'var(--accent)' : lineColor(rt.k);
      return `<g class="ar" data-i="${i}" data-s="all" style="stroke:${c};fill:${c}"><path class="ar-line" stroke-width="${f1(w)}" d="${g.arcs[i].d}"/>`
        + `<path class="ar-head" transform="${g.arcs[i].head}" d="M${f1(-3 - w)},${f1(-2.5 - w / 2)}L${f1(3 + w)},0L${f1(-3 - w)},${f1(2.5 + w / 2)}Z"/></g>`;
    }).join('') + '</g>';
  }
  // north first, so southern marks sit on top where they touch
  const order = d.places.map((_, i) => i).sort((a, b) => d.places[b].lat - d.places[a].lat);
  out += '<g class="m-marks">' + order.map((i) => {
    const p = d.places[i], R = r[i], [x, y] = g.marks[i];
    const label = d.s[`aria_${p.slug}`] ?? p.name;
    const inner = `<circle class="mk-hit" r="${f1(Math.max(R + 4, o.interactive ? 22 : 0))}"/><g class="mk-in">`
      + `<circle class="mk-halo" r="${f1(R + 5)}"/><circle class="mk-sel" r="${f1(R + 7)}"/><circle class="mk-ring" r="${f1(R + 9)}"/>`
      + `<circle class="mk-base" r="${f1(R)}"/>${donut(p.segs.map((s) => ({ k: s.k, n: s.who.length })), R)}`
      + (p.hyp ? `<circle class="mk-dash" r="${f1(R + 2)}"/>` : '') + '</g>';
    const cls = `mk${o.sel === i ? ' is-sel' : ''}`;
    const attrs = `class="${cls}" data-i="${i}" data-s="all" transform="translate(${f1(x)},${f1(y)})"`;
    return o.interactive
      ? `<a ${attrs} href="${d.urls.place}${p.slug}/" aria-label="${escA(label)}">${inner}</a>`
      : `<g ${attrs} aria-hidden="true">${inner}</g>`;
  }).join('') + '</g>';
  if (o.labels) {
    out += '<g class="m-labels" aria-hidden="true">' + d.places.map((p, i) => {
      if (o.onlySel && o.sel !== i) return '';
      const l = g.labels[i];
      return `<text class="m-lab${o.sel === i ? ' is-sel' : ''}${l.crowd ? ' is-crowded' : ''}" data-i="${i}" data-s="all" x="${f1(l.x)}" y="${f1(l.y)}" text-anchor="${l.anchor}">${escA(o.full ? p.name : p.short)}</text>`;
    }).join('') + '</g>';
  }
  if (o.note && d.note && g.note) {
    const { x, y, line: [x1, y1, x2, y2] } = g.note;
    out += `<g class="m-note" data-s="all" transform="translate(${f1(x)},${f1(y)})" aria-hidden="true"><line class="nt-line" x1="${f1(x1)}" y1="${f1(y1)}" x2="${f1(x2)}" y2="${f1(y2)}"/>`
      + `<text class="nt-text">${d.note.lines.map((s, i) => `<tspan x="0" dy="${i ? 16 : 0}"${i ? '' : ' class="nt-head"'}>${escA(s)}</tspan>`).join('')}</text></g>`;
  }
  return out;
}

/** A village in a decade: lit now, seen earlier (ghost), or not yet. dec null = the whole period. */
export function placeState(p: MapPlace, dec: number | null): 'all' | 'now' | 'past' | 'none' {
  if (dec == null) return p.n ? 'all' : 'none';
  if (p.decs.includes(dec)) return 'now';
  return p.decs.some((x) => x < dec) ? 'past' : 'none';
}
export function routeState(r: MapRoute, dec: number | null): 'all' | 'now' | 'past' | 'none' {
  if (dec == null) return 'all';
  const ds = r.ys.map(decadeOf);
  return ds.includes(dec) ? 'now' : ds.some((x) => x < dec) ? 'past' : 'none';
}

/** Fit settings per screen part: [padX, padY, max px per km]. */
export const FIT = {
  desk: { all: [108, 44, 9], B: [96, 72, 15], D: [96, 72, 15] },
  portrait: [62, 40, 26],
  strip: [14, 12, 9],
  locator: [40, 30, 20],
} as const;
export const placesOf = (d: MapData, c: 'all' | Cluster) => d.places.filter((p) => c === 'all' || p.cluster === c);
