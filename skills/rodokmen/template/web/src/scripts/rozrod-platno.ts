// Rozrod, 4. část: vykreslení a pracovní plocha (posun tažením, přiblížení kolečkem, prsty i tlačítky).
// Kartu kreslí tatáž funkce jako ve Vývodu (předává ji strom.astro), tady se jen umisťuje.
import { sestavRozrod, projdi, nazevGenerace, popisSvazku } from '../lib/rozrod.js';
import { rozloz } from '../lib/rozrod-rozlozeni.js';

type Karta = (id: string, opts: { cls?: string; label?: string }) => string;
const MIN = 0.15, MAX = 2;

export function rozrodPlatno({ graf, view, card, esc }: { graf: any; view: HTMLElement; card: Karta; esc: (v: unknown) => string }) {
  let okno: HTMLElement | null = null, platno: HTMLElement, osa: HTMLElement;
  let R: any = null, t = { x: 0, y: 0, k: 1 }, sirkaKarty = 0, ohnisko = '';
  const px = (jmeno: string) => {
    const v = getComputedStyle(view.parentElement!).getPropertyValue(jmeno).trim();
    return parseFloat(v) * (v.endsWith('rem') ? parseFloat(getComputedStyle(document.documentElement).fontSize) : 1);
  };
  const okraj = () => osa.offsetWidth;   // sloupec s názvy generací vlevo

  const popisek = (typ: string, x: number, y: number, html: string) => `<div class="rr-pop ${typ}" style="left:${x}px;top:${y}px">${html}</div>`;
  const kartaNa = (k: any) => {
    const o = graf.osoby[k.id], potomek = k.role === 'potomek';
    const nejista = potomek && k.uzel.nejiste;
    const label = [potomek ? k.uzel.vztah : k.svazek.vztah, nejista && 'nejistá vazba', o.nejista && 'pravděpodobná osoba'].filter(Boolean).join(' · ');
    const pod = potomek && k.uzel.odkaz ? popisek('', k.x, k.y + R.rozmery.h, 'už je zobrazen/a jinde ve stromu')
      : potomek && k.uzel.dal ? popisek('rr-dal', k.x, k.y + R.rozmery.h, `⋯ další děti: ${k.uzel.dal}`) : '';
    return `<div class="rr-k" style="left:${k.x}px;top:${k.y}px">${card(k.id, { label, cls: o.nejista ? 'is-prob' : '' })}</div>${pod}`;
  };
  const cara = (s: any) => {
    const d = s.body.map(([x, y]: number[], i: number) => `${i ? 'L' : 'M'}${x},${y}`).join('');
    const cls = s.nejiste ? 'je-nejista' : s.druh === 'svazek' ? `je-${s.typ ?? 'neuveden'}` : '';
    return `<path class="${s.druh === 'svazek' ? 'rr-svazek' : 'rr-dite'} ${cls}" data-svazek="${esc(s.svazek)}"${s.dite ? ` data-dite="${esc(s.dite)}"` : ''} d="${d}"/>`;
  };
  const LEGENDA: [string, string][] = [['je-manzelstvi', 'manželství'], ['je-partnerstvi', 'partnerství bez sňatku'], ['je-neuveden', 'druh svazku neuveden'], ['je-nejista', 'nejistá vazba']];

  /* ---------- pohled ---------- */
  function pouzij() {
    platno.style.transform = `translate(${t.x}px,${t.y}px) scale(${t.k})`;
    osa.classList.toggle('je-tesna', R.rozmery.h * t.k < 80);
    osa.querySelectorAll<HTMLElement>('span').forEach((s, i) => {
      s.style.top = `${t.y + R.generace[i].y * t.k}px`; s.style.height = `${R.generace[i].h * t.k}px`;
    });
  }
  function omez() {   // aspoň kus stromu zůstane vždy vidět
    const w = okno!.clientWidth, h = okno!.clientHeight, rez = 60;
    t.x = Math.min(w - rez, Math.max(okraj() + rez - R.sirka * t.k, t.x));
    t.y = Math.min(h - rez, Math.max(rez - R.vyska * t.k, t.y));
  }
  function zoom(k: number, x = okno!.clientWidth / 2, y = okno!.clientHeight / 2) {
    k = Math.min(MAX, Math.max(MIN, k));
    t = { x: x - (x - t.x) * (k / t.k), y: y - (y - t.y) * (k / t.k), k };
    omez(); pouzij();
  }
  function vystred(k = 1) {   // vejde-li se celý strom na šířku, vystředí se celý, jinak vybraná osoba
    const volno = okno!.clientWidth - okraj(), f = R.karty[0];
    const stred = R.sirka * k <= volno - 32 ? R.sirka / 2 : f.x + R.rozmery.w / 2;
    t = { x: okraj() + volno / 2 - stred * k, y: 20, k };
    pouzij();
  }
  function cely() {
    const volno = okno!.clientWidth - okraj();
    const k = Math.min(1, Math.max(MIN, Math.min((volno - 32) / R.sirka, (okno!.clientHeight - 40) / R.vyska)));
    t = { x: okraj() + (volno - R.sirka * k) / 2, y: Math.max(20, (okno!.clientHeight - R.vyska * k) / 2), k };
    pouzij();
  }
  function vyska() {
    const top = okno!.getBoundingClientRect().top + scrollY, mobil = matchMedia('(max-width: 760px)').matches;
    // na telefonu nechat kus stránky mimo plátno, aby šlo prstem posunout i ji
    okno!.style.height = `${mobil ? Math.round(innerHeight * .7) : Math.max(420, Math.floor(innerHeight - top - view.querySelector<HTMLElement>('.rr-leg')!.offsetHeight - 14))}px`;
  }

  /* ---------- ovládání ---------- */
  function ovladej(el: HTMLElement) {
    const prsty = new Map<number, { x: number; y: number }>();
    let tahne = false, start = { x: 0, y: 0 };
    const misto = (e: { clientX: number; clientY: number }) => { const r = el.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
    el.addEventListener('wheel', (e) => {
      e.preventDefault();
      const m = misto(e);
      zoom(t.k * Math.exp(-(e.deltaMode === 1 ? e.deltaY * 16 : e.deltaY) * (e.ctrlKey ? .01 : .0012)), m.x, m.y);
    }, { passive: false });
    el.addEventListener('pointerdown', (e) => {
      if (e.button || (e.target as HTMLElement).closest('.rr-ovl')) return;
      if (!prsty.size) tahne = false;
      prsty.set(e.pointerId, misto(e)); start = misto(e);
    });
    el.addEventListener('pointermove', (e) => {
      const byl = prsty.get(e.pointerId); if (!byl) return;
      const je = misto(e);
      if (!tahne && prsty.size === 1 && Math.hypot(je.x - start.x, je.y - start.y) < 5) return;   // drobný pohyb je pořád kliknutí
      if (!tahne) { tahne = true; el.classList.add('je-tah'); }
      if (!el.hasPointerCapture(e.pointerId)) el.setPointerCapture(e.pointerId);
      if (prsty.size === 2) {
        const [druhy] = [...prsty].filter(([id]) => id !== e.pointerId).map(([, p]) => p);
        const pred = Math.hypot(byl.x - druhy.x, byl.y - druhy.y), po = Math.hypot(je.x - druhy.x, je.y - druhy.y);
        t.x += (je.x - byl.x) / 2; t.y += (je.y - byl.y) / 2;
        prsty.set(e.pointerId, je);
        zoom(t.k * (pred ? po / pred : 1), (je.x + druhy.x) / 2, (je.y + druhy.y) / 2);
      } else { t.x += je.x - byl.x; t.y += je.y - byl.y; prsty.set(e.pointerId, je); omez(); pouzij(); }
    });
    const konec = (e: PointerEvent) => { prsty.delete(e.pointerId); if (!prsty.size) el.classList.remove('je-tah'); };
    el.addEventListener('pointerup', konec); el.addEventListener('pointercancel', konec);
    el.addEventListener('pointerleave', (e) => { if (!tahne) konec(e); });
    el.addEventListener('click', (e) => {
      const b = (e.target as HTMLElement).closest<HTMLElement>('.rr-ovl button');
      if (b) { ({ plus: () => zoom(t.k * 1.25), minus: () => zoom(t.k / 1.25), stred: () => vystred(1), cely })[b.dataset.co as 'plus']!(); return; }
      if (tahne) { e.preventDefault(); e.stopPropagation(); tahne = false; }   // puštění po tažení není kliknutí na kartu
    }, true);
    // klávesnicí vybraná karta se přisune do okna (prohlížeč by jinak odroloval skrytý obsah)
    el.addEventListener('focusin', (e) => {
      const k = (e.target as HTMLElement).closest<HTMLElement>('.rr-k');
      el.scrollLeft = el.scrollTop = 0;
      if (!k || !(e.target as HTMLElement).matches(':focus-visible')) return;
      const r = k.getBoundingClientRect(), o = el.getBoundingClientRect(), l = o.left + okraj();
      t.x += r.left < l ? l + 12 - r.left : r.right > o.right ? o.right - 12 - r.right : 0;
      t.y += r.top < o.top ? o.top + 12 - r.top : r.bottom > o.bottom ? o.bottom - 12 - r.bottom : 0;
      pouzij();
    });
  }

  /* ---------- vykreslení ---------- */
  function vykresli(id: string) {
    ohnisko = id;
    const strom = sestavRozrod(graf, id);
    sirkaKarty = px('--st-card-width');
    const mobil = matchMedia('(max-width: 760px)').matches;
    R = rozloz(strom, { w: sirkaKarty, h: px('--rr-card-height'), mezera: mobil ? 14 : 24, svazek: mobil ? 26 : 34, popisek: px('--rr-popisek') });
    const svazkyVidet = new Set<string>();
    projdi(strom, (u: any) => u.svazky.forEach((z: any) => svazkyVidet.add(z.id)));
    const mimo = graf.nezarazeni.filter((n: any) => svazkyVidet.has(n.svazek));
    const potomku = R.karty.filter((k: any) => k.role === 'potomek').length - 1;
    view.innerHTML = `<div class="rr">
      <div class="rr-okno" role="group" aria-label="Rozrod – plátno se posouvá tažením a přibližuje kolečkem">
        <div class="rr-platno" style="width:${R.sirka}px;height:${R.vyska}px">
          <svg class="rr-cary" width="${R.sirka}" height="${R.vyska}" aria-hidden="true">${R.spojnice.map(cara).join('')}${R.uzly.map((u: any) =>
            `<circle class="${u.nejiste ? 'je-nejista' : `je-${u.typ ?? 'neuveden'}`}" cx="${u.x}" cy="${u.y}" r="4.5"/>`).join('')}</svg>
          ${R.karty.map(kartaNa).join('')}
          ${R.popisky.map((p: any) => popisek('rr-sv', p.x, p.y, esc(popisSvazku(p.svazek.svazek) + (p.svazek.odkaz ? ' · zakresleno i u druhého z partnerů' : '')))).join('')}
        </div>
        <div class="rr-osa">${R.generace.map((g: any) => `<span><b>${g.gen}.</b> <em>${nazevGenerace(g.gen)}</em></span>`).join('')}</div>
        <div class="rr-ovl"><button type="button" data-co="plus" aria-label="Přiblížit">+</button><button type="button" data-co="minus" aria-label="Oddálit">−</button>
          <button type="button" data-co="stred">Vystředit</button><button type="button" data-co="cely">Celý strom</button></div>
      </div>
      <p class="rr-leg">${LEGENDA.map(([c, n]) => `<span><svg width="34" height="8" aria-hidden="true"><path class="rr-svazek ${c}" d="M1,4H33"/></svg>${n}</span>`).join('')}<span><i class="st-card is-prob"></i>pravděpodobná osoba</span></p>
      ${potomku ? '' : '<p class="small muted rr-nic">Potomky této osoby zatím nemáme zapsané.</p>'}
      ${mimo.length ? `<details class="rr-mimo"><summary>Příbuzní z poznámek, které nejde bezpečně zařadit do rozrodu (${mimo.length})</summary><ul>${mimo.map((n: any) =>
        `<li><strong>${esc(n.n)}</strong> <span class="muted">– ${esc(n.duvod)}</span>${n.t ? `<br><span class="small">${esc(n.t)}</span>` : ''}</li>`).join('')}</ul></details>` : ''}
    </div>`;
    okno = view.querySelector<HTMLElement>('.rr-okno')!;
    platno = view.querySelector<HTMLElement>('.rr-platno')!;
    osa = view.querySelector<HTMLElement>('.rr-osa')!;
    vyska(); vystred(1); ovladej(okno);
  }
  /** Po změně okna: nová výška plátna; při přechodu mobil/počítač se mění i velikost karet, pak se kreslí znovu. */
  function zmena() {
    if (!okno?.isConnected) return;
    if (px('--st-card-width') !== sirkaKarty) { vykresli(ohnisko); return; }
    vyska(); omez(); pouzij();
  }
  return { vykresli, zmena };
}
