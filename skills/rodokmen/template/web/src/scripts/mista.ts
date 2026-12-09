// Převzato z webu Matrika (lunashirley/rodokmen-matrika, MIT): bez reliéfu, bez stránek obcí a domů.
// Místa island: takes over the build-time map (src/views/MistaView.astro) and moves the same SVG elements.
// Zoom between the whole strip and one landscape, the decade scrubber with play, the village panel (side panel on
// desktop, bottom sheet on phones), "show this person's places and moves". Geometry comes from map-core.ts, the
// code the build used, so nothing jumps when the island starts. Motion follows the tokens.
import { tileSvg, setup, BOUNDS, DECADES, FIT, KX, KY, fit, geometry, lineColor, placeState, placesOf, radii, routeState, type Cluster, type Geom, type MapData, type MapPlace, type View } from '../lib/map-core';

const root = document.getElementById('mista');
const dataEl = document.getElementById('map-data');
if (root && dataEl) start(root, JSON.parse(dataEl.textContent || '{}') as MapData);

function start(root: HTMLElement, d: MapData) {
  setup(d);   // barvy rodů, hranice mapy a desetiletí – stejně jako při stavbě stránky
  const s = d.s;
  const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const phone = matchMedia('(max-width: 767.98px)');
  const sheetMode = matchMedia('(max-width: 1099.98px)');   // bottom sheet; from 1100 px the drawer inside the map
  const tokMs = (name: string, dflt: number) => {
    if (reduced()) return 0;
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    const n = parseFloat(v);
    return Number.isFinite(n) ? (v.endsWith('ms') ? n : v.endsWith('s') ? n * 1000 : n) : dflt;
  };
  const ease = (x: number) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
  const esc = (v: unknown) => String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  /* ---------- one map view over a build-time <svg> ---------- */
  interface MapView { svg: SVGSVGElement; setState(st: State): void; goTo(pl: MapPlace[], pad: readonly number[], animate: boolean): void;
    interactive(manual: () => void): void; zoomBy(f: number): void }
  interface State { dec: number | null; place: number | null; person: number | null }

  function mapView(svg: SVGSVGElement, rMin: number, rMax: number, full = false): MapView {
    const r = radii(d, rMin, rMax);
    let W = 0, H = 0, view: View | null = null, target: [MapPlace[], readonly number[]] | null = null, anim = 0;
    const q = <T extends Element>(sel: string) => [...svg.querySelectorAll<T>(sel)];
    const marks = q<SVGGElement>('.mk'), labels = q<SVGTextElement>('.m-lab'), arcs = q<SVGGElement>('.ar');
    const noteEl = svg.querySelector('.m-note');
    const byI = <T extends Element>(els: T[]) => { const m: T[] = []; els.forEach((e) => (m[+e.getAttribute('data-i')!] = e)); return m; };
    const markBy = byI(marks), labBy = byI(labels), arcBy = byI(arcs);

    const tileG = svg.querySelector('.m-tiles');
    function apply(g: Geom) {
      if (tileG) {   // podkladové dlaždice: stejné se jen posunou, nové přibudou, staré zmizí (žádné problikávání)
        const have = new Map([...tileG.children].map((e) => [e.getAttribute('data-k')!, e]));
        const keep = new Set<string>();
        for (const t of g.tiles) {
          keep.add(t.k);
          const e = have.get(t.k);
          if (e) { e.setAttribute('x', t.x.toFixed(1)); e.setAttribute('y', t.y.toFixed(1)); e.setAttribute('width', t.w.toFixed(1)); e.setAttribute('height', t.h.toFixed(1)); }
          else tileG.insertAdjacentHTML('beforeend', tileSvg(t));
        }
        if (g.tiles.length) have.forEach((e, k) => { if (!keep.has(k)) e.remove(); });
      }
      g.marks.forEach(([mx, my], i) => markBy[i]?.setAttribute('transform', `translate(${mx.toFixed(1)},${my.toFixed(1)})`));
      g.labels.forEach((l, i) => { const e = labBy[i]; if (!e) return; e.setAttribute('x', l.x.toFixed(1)); e.setAttribute('y', l.y.toFixed(1)); e.setAttribute('text-anchor', l.anchor); });
      g.arcs.forEach((a, i) => { const e = arcBy[i]; if (!e) return; e.querySelector('.ar-line')!.setAttribute('d', a.d); e.querySelector('.ar-head')!.setAttribute('transform', a.head); });
      if (noteEl && g.note) {
        const { x: nx, y: ny, line: [x1, y1, x2, y2] } = g.note, ln = noteEl.querySelector('.nt-line');
        noteEl.setAttribute('transform', `translate(${nx.toFixed(1)},${ny.toFixed(1)})`);
        ln?.setAttribute('x1', x1.toFixed(1)); ln?.setAttribute('y1', y1.toFixed(1)); ln?.setAttribute('x2', x2.toFixed(1)); ln?.setAttribute('y2', y2.toFixed(1));
      }
    }
    const draw = () => { if (W && view) apply(geometry(d, view, W, H, r, full)); };
    const fitNow = () => (target ? fit(target[0], W, H, target[1][0], target[1][1], target[1][2]) : null);

    function measure() {
      const b = svg.getBoundingClientRect();
      const w = Math.round(b.width), h = Math.round(b.height);
      if (!w || !h || (w === W && h === H)) return;
      W = w; H = h;
      svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
      svg.setAttribute('width', String(W)); svg.setAttribute('height', String(H));
      view = fitNow() ?? view;
      draw();
    }
    new ResizeObserver(measure).observe(svg);

    function goTo(pl: MapPlace[], pad: readonly number[], animate: boolean) {
      target = [pl, pad];
      if (!W) return;
      const to = fitNow()!;
      const ms = tokMs('--dur-chart', 650);
      cancelAnimationFrame(anim);
      if (!animate || !ms || !view) { view = to; draw(); return; }
      const from = { ...view }, t0 = performance.now();
      const tick = (now: number) => {
        const u = Math.min(1, (now - t0) / ms), e = ease(u);
        view = { lon: from.lon + (to.lon - from.lon) * e, lat: from.lat + (to.lat - from.lat) * e, s: Math.exp(Math.log(from.s) + (Math.log(to.s) - Math.log(from.s)) * e) };
        draw();
        if (u < 1) anim = requestAnimationFrame(tick);
      };
      anim = requestAnimationFrame(tick);
    }

    const arcState: string[] = arcs.map(() => 'all');
    function setState(st: State) {
      const hlPlaces = st.person != null ? new Set(d.people[st.person].places) : null;
      marks.forEach((m) => {
        const i = +m.getAttribute('data-i')!, ps = placeState(d.places[i], st.dec);
        const was = m.getAttribute('data-s');
        m.setAttribute('data-s', ps);
        m.classList.toggle('is-sel', st.place === i);
        m.classList.toggle('is-hl', !!hlPlaces?.has(i));
        if (was !== 'now' && ps === 'now' && !reduced()) { m.classList.remove('lit'); void m.getBoundingClientRect(); m.classList.add('lit'); }
      });
      labels.forEach((l) => { const i = +l.getAttribute('data-i')!; l.setAttribute('data-s', markBy[i]?.getAttribute('data-s') ?? 'all'); l.classList.toggle('is-sel', st.place === i); });
      svg.toggleAttribute('data-hl', st.person != null);
      arcs.forEach((a) => {
        const i = +a.getAttribute('data-i')!, rs = routeState(d.routes[i], st.dec);
        a.classList.toggle('is-hl', st.person != null && d.routes[i].who.includes(st.person));
        if (arcState[i] !== rs) {
          const was = arcState[i];
          arcState[i] = rs; a.setAttribute('data-s', rs);
          const path = a.querySelector<SVGPathElement>('.ar-line');
          const ms = tokMs('--dur-draw', 560);
          if (rs === 'now' && was !== 'now' && ms && path) {
            const len = path.getTotalLength();
            if (len) path.animate([{ strokeDasharray: `${len} ${len}`, strokeDashoffset: len }, { strokeDasharray: `${len} ${len}`, strokeDashoffset: 0 }], { duration: ms, easing: 'cubic-bezier(.65,0,.35,1)' });
          }
        }
      });
      if (noteEl && d.note) noteEl.setAttribute('data-s', routeState(d.routes[d.note.route], st.dec));
    }
    /* ---------- drag to move, wheel / pinch / buttons / double-click to zoom ----------
       The view is a centre (lon, lat) and a scale in px per km; zooming keeps the point under the cursor in place.
       From the whole-strip view in to 12×; the relief always fills the view. A drag of more than 4 px
       swallows the click that follows, so a drag that ends on a village does not open it. */
    let onManual = () => {};
    const sAll = () => fit(d.places, W, H, FIT.desk.all[0], FIT.desk.all[1], FIT.desk.all[2]).s;
    function setView(v: View) {
      const base = sAll();
      const s2 = Math.min(base * 12, Math.max(base, v.s));
      // keep the relief under the whole view, as fit() does; centre it where the view is wider than the relief
      const hl = W / 2 / (KX * s2), ha = H / 2 / (KY * s2);
      const lon = hl * 2 < BOUNDS.east - BOUNDS.west ? Math.min(BOUNDS.east - hl, Math.max(BOUNDS.west + hl, v.lon)) : (BOUNDS.east + BOUNDS.west) / 2;
      const lat = ha * 2 < BOUNDS.north - BOUNDS.south ? Math.min(BOUNDS.north - ha, Math.max(BOUNDS.south + ha, v.lat)) : (BOUNDS.north + BOUNDS.south) / 2;
      view = { s: s2, lon, lat };
      target = null;
      draw();
    }
    function zoomAt(f: number, cx: number, cy: number, animate = false) {
      if (!view) return;
      cancelAnimationFrame(anim);
      const from = { ...view }, s2 = Math.min(sAll() * 12, Math.max(sAll(), from.s * f));
      const at = (s: number): View => ({ s, lon: from.lon + ((cx - W / 2) / KX) * (1 / from.s - 1 / s), lat: from.lat - ((cy - H / 2) / KY) * (1 / from.s - 1 / s) });
      onManual();
      const ms = animate ? tokMs('--dur-zoom', 280) : 0;
      if (!ms) { setView(at(s2)); return; }
      const t0 = performance.now();
      const tick = (now: number) => {
        const u = Math.min(1, (now - t0) / ms);
        setView(at(Math.exp(Math.log(from.s) + (Math.log(s2) - Math.log(from.s)) * ease(u))));
        if (u < 1) anim = requestAnimationFrame(tick);
      };
      anim = requestAnimationFrame(tick);
    }
    function interactive(manual: () => void) {
      onManual = manual;
      const local = (e: { clientX: number; clientY: number }) => { const b = svg.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top] as const; };
      const pts = new Map<number, { x: number; y: number }>();
      let moved = 0, pinch0 = 0;
      svg.addEventListener('pointerdown', (e) => {
        if (e.button) return;
        pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (pts.size === 1) moved = 0;
        if (pts.size === 2) { const [a, b] = [...pts.values()]; pinch0 = Math.hypot(a.x - b.x, a.y - b.y); }
      });
      svg.addEventListener('pointermove', (e) => {
        const p = pts.get(e.pointerId);
        if (!p || !view) return;
        if (pts.size === 1) {
          const dx = e.clientX - p.x, dy = e.clientY - p.y;
          moved += Math.abs(dx) + Math.abs(dy);
          if (moved > 4) {
            if (!svg.hasPointerCapture(e.pointerId)) { svg.setPointerCapture(e.pointerId); svg.classList.add('is-dragging'); cancelAnimationFrame(anim); onManual(); }
            setView({ ...view, lon: view.lon - dx / (KX * view.s), lat: view.lat + dy / (KY * view.s) });
          }
        } else if (pts.size === 2) {
          pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
          const [a, b] = [...pts.values()], dist = Math.hypot(a.x - b.x, a.y - b.y);
          if (pinch0) { const [cx, cy] = local({ clientX: (a.x + b.x) / 2, clientY: (a.y + b.y) / 2 }); zoomAt(dist / pinch0, cx, cy); }
          pinch0 = dist; moved = 99;
          return;
        }
        pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      });
      const up = (e: PointerEvent) => { pts.delete(e.pointerId); pinch0 = 0; svg.classList.remove('is-dragging'); };
      svg.addEventListener('pointerup', up); svg.addEventListener('pointercancel', up);
      svg.addEventListener('click', (e) => { if (moved > 4) { e.preventDefault(); e.stopPropagation(); moved = 0; } }, true);
      svg.addEventListener('dragstart', (e) => e.preventDefault());   // marks are links: no native link drag
      svg.addEventListener('wheel', (e) => { e.preventDefault(); const [cx, cy] = local(e); zoomAt(Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0015)), cx, cy); }, { passive: false });
      svg.addEventListener('dblclick', (e) => { if ((e.target as Element).closest('.mk')) return; const [cx, cy] = local(e); zoomAt(e.shiftKey ? 0.5 : 2, cx, cy, true); });
    }
    const zoomBy = (f: number) => zoomAt(f, W / 2, H / 2, true);

    measure();
    return { svg, setState, goTo, interactive, zoomBy };
  }

  const svgOf = (k: string) => root.querySelector<SVGSVGElement>(`svg[data-map="${k}"]`)!;
  const desk = mapView(svgOf('desk'), 6, 14);
  const port = mapView(svgOf('port'), 7, 14);
  const strip = mapView(svgOf('strip'), 2.4, 4.8);
  const maps = [desk, port, strip];

  /* ---------- clusters ---------- */
  // a region without villages (no web.json "mapa") shows all of them, never an empty view
  const regionPlaces = (c: 'all' | Cluster) => { const ps = placesOf(d, c); return ps.length ? ps : d.places; };
  let deskCl: 'all' | Cluster = 'all', phoneCl: Cluster = 'B';
  const deskBtns = [...root.querySelectorAll<HTMLButtonElement>('.m-desk .m-seg button')];
  const tabBtns = [...root.querySelectorAll<HTMLButtonElement>('.m-tabs button')];
  const chips = root.querySelector<HTMLElement>('.m-chips')!;
  function setDesk(c: 'all' | Cluster, animate = true) {
    deskCl = c;
    deskBtns.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.cl === c)));
    desk.goTo(regionPlaces(c), FIT.desk[c as 'all' | 'B' | 'D'] ?? FIT.desk.all, animate);
  }
  function setPhone(c: Cluster, animate = true) {
    phoneCl = c;
    tabBtns.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.cl === c)));
    port.goTo(regionPlaces(c), FIT.portrait, animate);
    const off = c === 'D' ? placesOf(d, 'X') : [];
    chips.innerHTML = off.length ? `<span class="m-chips-l">${esc(s.offpanel)}:</span>${off.map((p) => `<button type="button" data-open="${d.places.indexOf(p)}">${esc(p.name)}</button>`).join('')}` : '';
  }
  deskBtns.forEach((b) => b.addEventListener('click', () => setDesk(b.dataset.cl as 'all' | Cluster)));
  tabBtns.forEach((b) => b.addEventListener('click', () => setPhone(b.dataset.cl as Cluster)));
  // Moving or zooming by hand leaves the preset views (the buttons stop showing one as chosen; a click goes back).
  desk.interactive(() => deskBtns.forEach((b) => b.setAttribute('aria-pressed', 'false')));
  port.interactive(() => tabBtns.forEach((b) => b.setAttribute('aria-pressed', 'false')));
  root.querySelectorAll<HTMLButtonElement>('.m-zoom button').forEach((b) => b.addEventListener('click', () => {
    (b.closest('[data-zoom-for]')?.getAttribute('data-zoom-for') === 'port' ? port : desk).zoomBy(b.dataset.z === 'in' ? 2 : 0.5);
  }));
  setDesk('all', false);
  setPhone('B', false);
  strip.goTo(d.places, FIT.strip, false);

  /* ---------- state, scrubber ---------- */
  const st: State & { playing: boolean } = { dec: null, place: null, person: null, playing: false };
  const scrub = root.querySelector<HTMLElement>('.m-scrub')!;
  const range = scrub.querySelector<HTMLInputElement>('.m-range')!, cap = scrub.querySelector<HTMLElement>('.m-cap')!;
  const play = scrub.querySelector<HTMLButtonElement>('.m-play')!, whole = scrub.querySelector<HTMLButtonElement>('.m-whole')!;
  let timer = 0;
  function paint() {
    maps.forEach((m) => m.setState(st));
    const i = st.dec == null ? DECADES.length - 1 : DECADES.indexOf(st.dec);
    cap.textContent = st.dec == null ? d.capAll : d.caps[i];
    whole.setAttribute('aria-pressed', String(st.dec == null));
    scrub.dataset.all = st.dec == null ? '1' : '0';
    range.value = String(i);
    range.style.setProperty('--p', `${((i / (DECADES.length - 1)) * 100).toFixed(1)}%`);
    root.querySelectorAll<HTMLElement>('.m-vlist [data-open]').forEach((a) => a.classList.toggle('is-on', +a.dataset.open! === st.place));
    play.setAttribute('aria-label', st.playing ? s.pause : s.play);
    play.dataset.on = st.playing ? '1' : '0';
  }
  const stop = () => { st.playing = false; clearInterval(timer); };
  play.addEventListener('click', () => {
    if (st.playing) { stop(); paint(); return; }
    st.playing = true;
    if (st.dec == null || st.dec >= 2000) st.dec = DECADES[0];
    paint();
    timer = window.setInterval(() => {
      const i = DECADES.indexOf(st.dec!) + 1;
      if (i >= DECADES.length) { stop(); paint(); return; }
      st.dec = DECADES[i]; paint();
    }, 700);
  });
  range.addEventListener('input', () => { stop(); st.dec = DECADES[+range.value]; paint(); });
  whole.addEventListener('click', () => { stop(); st.dec = st.dec == null ? DECADES[0] : null; paint(); });
  if (reduced()) play.hidden = true;

  /* ---------- the village panel ---------- */
  const deskPanel = root.querySelector<HTMLElement>('.m-place')!;
  const sheet = root.querySelector<HTMLElement>('.m-sheet')!, sheetBody = sheet.querySelector<HTMLElement>('.m-sheet-body')!;
  const scrim = root.querySelector<HTMLElement>('.m-scrim')!;
  let lastFocus: HTMLElement | null = null;

  function panelHTML(i: number): string {
    const p = d.places[i];
    const strip = DECADES.map((x) => `<i class="${p.decs.includes(x) ? 'on' : ''}"></i>`).join('');
    const groups = p.segs.slice().sort((a, b) => b.who.length - a.who.length).map((g) => {
      const lis = g.who.map((w) => {
        const pe = d.people[w], on = st.person === w;
        return `<li><a class="m-person" href="${d.urls.person}${pe.slug}/">${esc(pe.name)}</a><span class="m-yrs">${esc(pe.yrs)}</span>`
          + `<button type="button" class="m-pin" data-person="${w}" aria-pressed="${on}" aria-label="${esc(s.show.replace('{name}', pe.name))}" title="${esc(s.show.replace('{name}', pe.name))}"><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="2.4"/><circle cx="8" cy="8" r="6" fill="none"/></svg></button></li>`;
      }).join('');
      return `<div class="m-group"><h4><span class="m-dot" style="background:${lineColor(g.k)}"></span>${esc(g.k ? s[`line_${g.k}`] : s.line0)}<span class="m-n">${g.who.length}</span></h4><ul>${lis}</ul></div>`;
    }).join('');
    const hl = st.person != null ? `<p class="m-hlbar">${esc(s.hl)}: <b>${esc(d.people[st.person].name)}</b> <button type="button" data-clearhl>${esc(s.clear)}</button></p>` : '';
    return `<header class="m-p-head">${p.cluster !== 'X' ? `<p class="m-eyebrow">${esc(s[p.cluster])}</p>` : ''}<h2 id="m-p-title">${esc(p.name)}</h2>`
      + `<p class="m-p-sub">${esc(s[`sub_${p.slug}`])}</p>`
      + (s[`lead_${p.slug}`] ? `<p class="m-p-lead"${s[`leadcs_${p.slug}`] ? ' lang="cs"' : ''}>${esc(s[`lead_${p.slug}`])}</p>` : '')
      + `<button type="button" class="m-x" data-close aria-label="${esc(s.close)}"><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M3 3l10 10M13 3L3 13" stroke="currentColor" stroke-width="1.6" fill="none"/></svg></button></header>`
      + hl
      + `<div class="m-decades" aria-hidden="true"><div class="m-dstrip">${strip}</div><div class="m-dlab"><span>${DECADES[0]}</span><span>${DECADES[Math.floor(DECADES.length / 2)]}</span><span>2000</span></div></div>`
      + `<section><h3>${esc(s.people)}</h3>${groups || `<p class="m-muted">${esc(s.hyp)}</p>`}</section>`
      + `<p class="m-open"><a href="${d.urls.place}${p.slug}/">Stránka obce →</a></p>`;
  }

  function wire(host: HTMLElement) {
    host.querySelectorAll<HTMLElement>('[data-close]').forEach((b) => (b.onclick = () => closePlace()));
    host.querySelectorAll<HTMLElement>('[data-clearhl]').forEach((b) => (b.onclick = () => { st.person = null; refresh(); }));
    host.querySelectorAll<HTMLElement>('.m-pin').forEach((b) => (b.onclick = () => { const w = +b.dataset.person!; st.person = st.person === w ? null : w; refresh(); }));
  }
  function render() {
    if (st.place == null) return;
    const host = sheetMode.matches ? sheetBody : deskPanel;
    const y = host.scrollTop;
    host.innerHTML = panelHTML(st.place);
    wire(host);
    host.scrollTop = y;
  }
  const refresh = () => { render(); paint(); };

  // The drawer sits on the side away from the village, so the chosen village stays in view. Where the view is about
  // to jump to a preset, the side comes from where the village will rest there; otherwise from its mark on screen.
  function dockDrawer(i: number, jumping: boolean) {
    const p = d.places[i], b = desk.svg.getBoundingClientRect();
    let x: number;
    if (jumping) {
      const v = fit(regionPlaces(deskCl), b.width, b.height, ...FIT.desk[deskCl as 'all' | 'B' | 'D']);
      x = b.width / 2 + (p.lon - v.lon) * KX * v.s;
    } else {
      const m = desk.svg.querySelector<SVGGElement>(`.mk[data-i="${i}"]`)!.getBoundingClientRect();
      x = m.left + m.width / 2 - b.left;
    }
    deskPanel.classList.toggle('is-left', x > b.width / 2);
  }

  function openPlace(i: number, fromList = false) {
    const first = st.place == null;
    st.place = i;
    const p = d.places[i];
    if (sheetMode.matches) {
      if (sheet.hidden) {
        lastFocus = document.activeElement as HTMLElement;
        sheet.hidden = false; scrim.hidden = false; void sheet.offsetWidth;
        sheet.classList.add('is-open'); scrim.classList.add('is-open');
        render(); sheetBody.scrollTop = 0;
        setTimeout(() => sheetBody.querySelector<HTMLElement>('.m-x')?.focus({ preventScroll: true }), 60);
      } else render();
      if (phone.matches) { if (p.cluster !== 'X' && p.cluster !== phoneCl) setPhone(p.cluster); }
      else if (deskCl !== 'all' && p.cluster !== deskCl) setDesk(p.cluster === 'X' ? 'all' : p.cluster);
    } else {
      if (first) lastFocus = document.activeElement as HTMLElement;
      deskPanel.hidden = false;
      deskPanel.classList.remove('is-in'); void deskPanel.offsetWidth; deskPanel.classList.add('is-in');
      render(); deskPanel.scrollTop = 0;
      const jump = deskCl !== 'all' && p.cluster !== deskCl;
      if (jump) setDesk(p.cluster === 'X' ? 'all' : p.cluster);
      dockDrawer(i, jump);
      if (first) deskPanel.querySelector<HTMLElement>('.m-x')?.focus({ preventScroll: true });
    }
    if (fromList && !sheetMode.matches) root!.querySelector('.m-desk')!.scrollIntoView({ block: 'start', behavior: reduced() ? 'auto' : 'smooth' });
    history.replaceState(history.state, '', `${location.pathname}?obec=${p.slug}`);
    paint();
  }
  function closePlace() {
    if (st.place == null) return;
    st.place = null;
    if (!sheet.hidden) {
      sheet.classList.remove('is-open'); scrim.classList.remove('is-open');
      const done = () => { if (st.place != null) return; sheet.hidden = true; scrim.hidden = true; sheetBody.replaceChildren(); };
      const ms = tokMs('--dur-fade', 200);
      ms ? setTimeout(done, ms) : done();
    }
    deskPanel.hidden = true; deskPanel.replaceChildren();
    history.replaceState(history.state, '', location.pathname);
    if (lastFocus && document.contains(lastFocus)) lastFocus.focus({ preventScroll: true });
    paint();
  }
  scrim.addEventListener('click', closePlace);
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && st.place != null) closePlace(); });

  // Marks and list items are links to the village pages (the no-JS path); with JS a plain click opens the panel.
  root.addEventListener('click', (e) => {
    const ev = e as MouseEvent;
    if (ev.button || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
    const t = e.target as Element;
    const mk = t.closest('.mk[data-i]');
    const op = t.closest<HTMLElement>('[data-open]');
    const i = mk ? +mk.getAttribute('data-i')! : op ? +op.dataset.open! : null;
    if (i == null || mk?.closest('.is-static')) return;
    e.preventDefault();
    openPlace(i, !!op && !mk);
  });

  // drag the sheet down to close
  const grab = sheet.querySelector<HTMLElement>('.m-grab')!;
  let y0: number | null = null;
  grab.addEventListener('pointerdown', (e) => { y0 = e.clientY; grab.setPointerCapture(e.pointerId); sheet.style.transition = 'none'; });
  grab.addEventListener('pointermove', (e) => { if (y0 != null) sheet.style.transform = `translateY(${Math.max(0, e.clientY - y0)}px)`; });
  const end = (e: PointerEvent) => { if (y0 == null) return; const dy = e.clientY - y0; y0 = null; sheet.style.transition = ''; sheet.style.transform = ''; if (dy > 80) closePlace(); };
  grab.addEventListener('pointerup', end); grab.addEventListener('pointercancel', end);

  // Crossing 1099/1100 px moves an open panel to the other host.
  sheetMode.addEventListener('change', () => {
    const i = st.place;
    if (i == null) return;
    sheet.hidden = true; scrim.hidden = true; sheet.classList.remove('is-open'); scrim.classList.remove('is-open');
    sheetBody.replaceChildren(); deskPanel.hidden = true; deskPanel.replaceChildren(); st.place = null;
    openPlace(i);
  });

  paint();
  const ask = new URLSearchParams(location.search).get('obec');
  const at = ask ? d.places.findIndex((p) => p.slug === ask) : -1;
  if (at >= 0) openPlace(at);
}
