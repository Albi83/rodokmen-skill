// Rodokmen, 3. část: vykreslení, rozbalovací značky a plocha (posun tažením, přiblížení kolečkem, prsty i tlačítky).
// Prototyp. Posun a přiblížení jsou zatím vlastní kopií z rozrod-platno.ts, aby se schválený Rozrod neměnil; až bude Rozrod
// přijatý, společná část se vyčlení do jednoho souboru. Vzhled karet, čar a legendy je z rozrod.css a strom.astro.
import { primiPredci, sestavRodokmen, vychoziPohled } from '../lib/rodokmen.js';
import { rozlozRodokmen } from '../lib/rodokmen-rozlozeni.js';
import { nazevGenerace, popisSvazku } from '../lib/rozrod.js';

type Karta = (id: string, opts: { cls?: string; label?: string }) => string;
type Pohled = { osoba: string; otevrene: string[] };
const MIN = 0.12, MAX = 2, OKRAJ = 24, CITELNE = 0.7;

export function rodokmenPlatno({ graf, view, card, esc }: { graf: any; view: HTMLElement; card: Karta; esc: (v: unknown) => string }) {
  let okno: HTMLElement | null = null, platno: HTMLElement, osa: HTMLElement, pohled: Pohled;
  let predci = new Set<string>(), svazkyPredku = new Set<string>();   // přímá linie výchozí osoby: lidé a svazky, ze kterých pochází
  let R: any = null, t = { x: 0, y: 0, k: 1 }, sirkaKarty = 0, rucne = false;
  const px = (jmeno: string) => {
    const v = getComputedStyle(view.parentElement!).getPropertyValue(jmeno).trim();
    return parseFloat(v) * (v.endsWith('rem') ? parseFloat(getComputedStyle(document.documentElement).fontSize) : 1);
  };
  const nazevRady = (g: number) => (g >= 0 ? nazevGenerace(g + 1) : g === -1 ? 'rodiče' : 'pra'.repeat(-g - 2) + 'prarodiče');
  const KAM: Record<string, [string, string]> = { nahoru: ['▲', 'rodiče'], strany: ['◀▶', 'sourozenci'], dolu: ['▼', 'partneři a děti'] };
  const lidi = (n: number) => `${n} ${n === 1 ? 'člověk' : n < 5 ? 'lidé' : 'lidí'}`;

  function znacky(u: any) {
    return Object.entries(u.znacky).map(([kam, z]: [string, any]) => {
      const [sipka, co] = KAM[kam], jmeno = graf.osoby[u.id].n;
      const popis = z.otevreno ? `Sbalit: ${co} (${jmeno})` : `Zobrazit: ${co} (${jmeno}), skryto ${lidi(z.n)}`;
      return `<button type="button" class="rk-zn je-${kam}${z.otevreno ? ' je-otevreno' : ''}" data-klic="${esc(z.klic)}" data-kdo="${esc(u.id)}" title="${esc(popis)}" aria-label="${esc(popis)}" aria-expanded="${z.otevreno}">${z.otevreno ? '−' : `${sipka} ${z.n}`}</button>`;
    }).join('');
  }
  const popisek = (typ: string, x: number, y: number, html: string) => `<div class="rr-pop ${typ}" style="left:${x}px;top:${y}px">${html}</div>`;
  function kartaNa(k: any) {
    const kde = `style="left:${k.x}px;top:${k.y}px"`;
    if (!k.id) return `<div class="rr-k" ${kde}><div class="st-card is-unknown"><span class="st-lab">${k.role}</span><span class="st-y">neevidován${k.role === 'matka' ? 'a' : ''}</span></div></div>`;
    const o = graf.osoby[k.id], label = [k.uzel.vztah, k.uzel.nejiste && 'nejistá vazba', o.nejista && 'pravděpodobná osoba'].filter(Boolean).join(' · ');
    return `<div class="rr-k${k.odkaz ? ' je-odkaz' : ''}" data-id="${esc(k.id)}" ${kde}>${card(k.id, { label, cls: [o.nejista && 'is-prob', predci.has(k.id) && 'je-predek'].filter(Boolean).join(' ') })}${k.odkaz ? '' : znacky(k.uzel)}</div>`
      + (k.odkaz && k.role !== 'partner' ? popisek('', k.x, k.y + R.rozmery.h, 'už je zobrazen/a jinde') : '');
  }
  const kPredkum = (s: any) => svazkyPredku.has(s.svazek) && (s.druh === 'svazek' || s.dite === pohled.osoba || predci.has(s.dite));
  const cara = (s: any) => {
    const d = s.body.map(([x, y]: number[], i: number) => `${i ? 'L' : 'M'}${x},${y}`).join('');
    const cls = s.nejiste ? 'je-nejista' : s.druh === 'svazek' ? `je-${s.typ ?? 'neuveden'}` : '';
    return `<path class="${s.druh === 'svazek' ? 'rr-svazek' : 'rr-dite'} ${cls}${kPredkum(s) ? ' je-linie' : ''}" d="${d}"/>`;
  };
  const LEGENDA: [string, string][] = [['je-manzelstvi', 'manželství'], ['je-partnerstvi', 'partnerství bez sňatku'], ['je-neuveden', 'druh svazku neuveden'], ['je-nejista', 'nejistá vazba']];

  /* ---------- pohled ---------- */
  function pouzij() {
    platno.style.transform = `translate(${t.x}px,${t.y}px) scale(${t.k})`;
    osa.classList.toggle('je-tesna', R.rozmery.h * t.k < 80);
    osa.querySelectorAll<HTMLElement>('span').forEach((s, i) => { s.style.top = `${t.y + R.generace[i].y * t.k}px`; s.style.height = `${R.generace[i].h * t.k}px`; });
  }
  function omez() {
    const w = okno!.clientWidth, h = okno!.clientHeight, rez = 60;
    t.x = Math.min(w - rez, Math.max(osa.offsetWidth + rez - R.sirka * t.k, t.x));
    t.y = Math.min(h - rez, Math.max(rez - R.vyska * t.k, t.y));
  }
  const naCele = () => Math.min(1, (okno!.clientWidth - osa.offsetWidth - 2 * OKRAJ) / R.sirka, (okno!.clientHeight - 2 * OKRAJ) / R.vyska);
  function zoom(k: number, x = okno!.clientWidth / 2, y = okno!.clientHeight / 2) {
    k = Math.min(MAX, Math.max(Math.min(MIN, naCele()), k));
    t = { x: x - (x - t.x) * (k / t.k), y: y - (y - t.y) * (k / t.k), k };
    omez(); pouzij();
  }
  function stred(k: number, cely: boolean) {
    const o = osa.offsetWidth, sirka = okno!.clientWidth - o, vyska = okno!.clientHeight;
    const f = R.karty.find((q: any) => q.id === pohled.osoba && !q.odkaz);
    const osaX = (delka: number, misto: number, bod: number) => (cely || delka * k <= misto - 2 * OKRAJ ? (misto - delka * k) / 2 : Math.min(OKRAJ, Math.max(misto - OKRAJ - delka * k, misto / 2 - bod * k)));
    t = { x: o + osaX(R.sirka, sirka, f.x + R.rozmery.w / 2), y: osaX(R.vyska, vyska, f.y + R.rozmery.h / 2), k };
    pouzij();
  }
  const vystred = () => { rucne = false; stred(Math.max(CITELNE, naCele()), false); };
  const cely = () => { rucne = true; stred(naCele(), true); };
  function vyska() {
    const top = okno!.getBoundingClientRect().top + scrollY, mobil = matchMedia('(max-width: 760px)').matches;
    okno!.style.height = `${mobil ? Math.round(innerHeight * .7) : Math.max(460, Math.floor(innerHeight - top - view.querySelector<HTMLElement>('.rr-leg')!.offsetHeight - 14))}px`;
  }

  /* ---------- ovládání ---------- */
  function ovladej(el: HTMLElement) {
    const prsty = new Map<number, { x: number; y: number }>();
    let tahne = false, start = { x: 0, y: 0 };
    const misto = (e: { clientX: number; clientY: number }) => { const r = el.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
    el.addEventListener('wheel', (e) => {
      e.preventDefault(); rucne = true;
      const m = misto(e);
      zoom(t.k * Math.exp(-(e.deltaMode === 1 ? e.deltaY * 16 : e.deltaY) * (e.ctrlKey ? .01 : .0012)), m.x, m.y);
    }, { passive: false });
    el.addEventListener('pointerdown', (e) => { if (e.button) return; if (!prsty.size) tahne = false; prsty.set(e.pointerId, misto(e)); start = misto(e); });
    el.addEventListener('pointermove', (e) => {
      const byl = prsty.get(e.pointerId); if (!byl) return;
      const je = misto(e);
      if (!tahne && prsty.size === 1 && Math.hypot(je.x - start.x, je.y - start.y) < 5) return;
      if (!tahne) { tahne = rucne = true; el.classList.add('je-tah'); }
      if (!el.hasPointerCapture(e.pointerId)) el.setPointerCapture(e.pointerId);
      if (prsty.size === 2) {
        const [druhy] = [...prsty].filter(([id]) => id !== e.pointerId).map(([, p]) => p);
        const pred = Math.hypot(byl.x - druhy.x, byl.y - druhy.y), po = Math.hypot(je.x - druhy.x, je.y - druhy.y);
        t.x += (je.x - byl.x) / 2; t.y += (je.y - byl.y) / 2; prsty.set(e.pointerId, je);
        zoom(t.k * (pred ? po / pred : 1), (je.x + druhy.x) / 2, (je.y + druhy.y) / 2);
      } else { t.x += je.x - byl.x; t.y += je.y - byl.y; prsty.set(e.pointerId, je); omez(); pouzij(); }
    });
    const konec = (e: PointerEvent) => { prsty.delete(e.pointerId); if (!prsty.size) el.classList.remove('je-tah'); };
    el.addEventListener('pointerup', konec); el.addEventListener('pointercancel', konec);
    el.addEventListener('pointerleave', (e) => { if (!tahne) konec(e); });
    view.querySelector('.rr-ovl')!.addEventListener('click', (e) => {
      const b = (e.target as HTMLElement).closest<HTMLElement>('button[data-co]');
      if (b) ({ plus: () => { rucne = true; zoom(t.k * 1.25); }, minus: () => { rucne = true; zoom(t.k / 1.25); }, stred: vystred, cely })[b.dataset.co as 'plus']!();
    });
    el.addEventListener('click', (e) => { if (tahne) { e.preventDefault(); e.stopPropagation(); tahne = false; } }, true);
    el.addEventListener('focusin', (e) => {   // klávesnicí vybraná karta se přisune do okna
      const k = (e.target as HTMLElement).closest<HTMLElement>('.rr-k');
      el.scrollLeft = el.scrollTop = 0;
      if (!k || !(e.target as HTMLElement).matches(':focus-visible')) return;
      const r = k.getBoundingClientRect(), o = el.getBoundingClientRect(), l = o.left + osa.offsetWidth;
      t.x += r.left < l ? l + 12 - r.left : r.right > o.right ? o.right - 12 - r.right : 0;
      t.y += r.top < o.top ? o.top + 12 - r.top : r.bottom > o.bottom ? o.bottom - 12 - r.bottom : 0;
      pouzij();
    });
  }

  /* ---------- vykreslení ---------- */
  /** drz = osoba, jejíž karta má zůstat na obrazovce na stejném místě (klik na kartu nebo značku). */
  function vykresli(p: Pohled, drz: string | null = null, zamerit: string | null = null) {
    const stara = drz && okno?.isConnected ? R.karty.find((k: any) => k.id === drz && !k.odkaz) ?? R.karty.find((k: any) => k.id === drz) : null;
    const misto = stara && { x: t.x + stara.x * t.k, y: t.y + stara.y * t.k };
    pohled = p;
    predci = primiPredci(graf, p.osoba);
    svazkyPredku = new Set([p.osoba, ...predci].map((x) => graf.puvod[x]).filter(Boolean));
    sirkaKarty = px('--st-card-width');
    const mobil = matchMedia('(max-width: 760px)').matches, v = sestavRodokmen(graf, p)!;
    const zakladni = [...v.otevrene].sort().join() === [...sestavRodokmen(graf, vychoziPohled(graf, p.osoba))!.otevrene].sort().join();
    R = rozlozRodokmen(v, { w: sirkaKarty, h: px('--rr-card-height'), mezera: mobil ? 18 : 28, svazek: mobil ? 32 : 40, popisek: px('--rr-popisek') + 6 });
    view.innerHTML = `<div class="rr rk">
      <div class="rr-lista"><span class="muted rk-pocet">Zobrazeno ${lidi(v.osob)}. Značky ▲ ◀▶ ▼ na kartách ukážou další.</span>
        <div class="rr-ovl"><button type="button" data-co="plus" aria-label="Přiblížit">+</button><button type="button" data-co="minus" aria-label="Oddálit">−</button>
          <button type="button" class="rk-sbalit" title="Zobrazit jen základní rodinné okolí vybrané osoby"${zakladni ? ' disabled' : ''}>Sbalit vše</button><button type="button" data-co="stred">Vystředit</button><button type="button" data-co="cely">Celý výřez</button></div></div>
      <div class="rr-okno" role="group" aria-label="Rodokmen – plátno se posouvá tažením a přibližuje kolečkem">
        <div class="rr-platno" style="width:${R.sirka}px;height:${R.vyska}px">
          <svg class="rr-cary" width="${R.sirka}" height="${R.vyska}" aria-hidden="true">${[...R.spojnice].sort((a: any, b: any) => +kPredkum(a) - +kPredkum(b)).map(cara).join('')}${R.uzly.map((u: any) =>
            `<circle class="${u.nejiste ? 'je-nejista' : `je-${u.typ ?? 'neuveden'}`}${svazkyPredku.has(u.svazek) ? ' je-linie' : ''}" cx="${u.x}" cy="${u.y}" r="${u.poradi ? 9 : 4.5}"/>${u.poradi ? `<text x="${u.x}" y="${u.y}" class="${u.typ === 'manzelstvi' && !u.nejiste ? 'na-plnem' : ''}">${u.poradi}</text>` : ''}`).join('')}</svg>
          ${R.karty.map(kartaNa).join('')}
          ${R.popisky.map((q: any) => popisek('rr-sv', q.x, q.y, (q.poradi ? `<b class="rr-cislo">${q.poradi}</b>` : '') + esc(popisSvazku(q.svazek)))).join('')}
        </div>
        <div class="rr-osa">${R.generace.map((g: any) => `<span><em>${nazevRady(g.g)}</em></span>`).join('')}</div>
      </div>
      <p class="rr-leg">${LEGENDA.map(([c, n]) => `<span><svg width="34" height="8" aria-hidden="true"><path class="rr-svazek ${c}" d="M1,4H33"/></svg>${n}</span>`).join('')}<span><i class="st-card is-prob"></i>pravděpodobná osoba</span><span><i class="st-card je-predek"></i>přímý předek</span><span><svg width="34" height="8" aria-hidden="true"><path class="rr-svazek je-manzelstvi je-linie" d="M1,4H33"/></svg>spojnice k předkům</span></p>
    </div>`;
    okno = view.querySelector<HTMLElement>('.rr-okno')!; platno = view.querySelector<HTMLElement>('.rr-platno')!; osa = view.querySelector<HTMLElement>('.rr-osa')!;
    vyska();
    const nova = misto && R.karty.find((k: any) => k.id === drz && !k.odkaz);
    if (nova) { rucne = true; t = { k: t.k, x: misto!.x - nova.x * t.k, y: misto!.y - nova.y * t.k };
      // po „Sbalit vše“ nesmí výchozí osoba zůstat mimo obrazovku; měřítko se nemění
      const w = R.rozmery.w * t.k, h = R.rozmery.h * t.k, x = t.x + nova.x * t.k, y = t.y + nova.y * t.k;
      if (drz === p.osoba && zakladni && (x < osa.offsetWidth || y < 0 || x + w > okno.clientWidth || y + h > okno.clientHeight)) stred(t.k, false); else pouzij();
    } else vystred();
    ovladej(okno);
    if (zamerit) [...view.querySelectorAll<HTMLElement>('.rk-zn, .rr-k:not(.je-odkaz) > .st-card')].find((b) => b.dataset.klic === zamerit || b.dataset.slug === zamerit)?.focus({ preventScroll: true });
  }
  function zmena() {
    if (!okno?.isConnected) return;
    if (px('--st-card-width') !== sirkaKarty) { vykresli(pohled); return; }
    vyska(); if (rucne) { omez(); pouzij(); } else vystred();
  }
  return { vykresli, zmena };
}
