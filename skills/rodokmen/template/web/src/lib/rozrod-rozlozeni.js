// Rozrod, 3. část: souřadnice karet a spojnic. Nezná genealogii ani DOM – dostane strom ze sestavRozrod() a rozměry.
//
// Rodinný blok = osoba a hned za ní všichni partneři. V mezeře před každým partnerem je uzel svazku; z něj (ne z karty)
// vedou děti. K druhému a dalšímu partnerovi vede od osoby spojnice nad kartami, děti sestupují pod nimi, takže se
// čáry různých svazků nekříží. Karty mají vždy stejnou velikost.

const VYCHOZI = { w: 264, h: 92, mezera: 24, svazek: 40, popisek: 24, krok: 12 };

/** Úroveň vodorovné části pro každou skupinu dětí (0 = nejvýš), aby svislice jednoho svazku neprotínala vodorovnou část jiného. */
export function urovneSkupin(skupiny) {
  const uroven = skupiny.map(() => 0);
  const nad = (i, j) => {   // má být i výš než j? (i, j v pořadí zleva)
    const [a, b] = i < j ? [skupiny[i], skupiny[j]] : [skupiny[j], skupiny[i]];
    const pravaVys = a.max >= b.x, levaVys = b.min <= a.x;
    return i < j ? levaVys && !pravaVys : pravaVys;
  };
  for (let kolo = 0; kolo < skupiny.length; kolo++)
    for (let i = 0; i < skupiny.length; i++) for (let j = 0; j < skupiny.length; j++)
      if (i !== j && nad(i, j)) uroven[j] = Math.max(uroven[j], uroven[i] + 1);
  return uroven;
}

export function rozloz(koren, rozmery = {}) {
  const M = { ...VYCHOZI, ...rozmery };
  const sirkaBloku = (u) => M.w + u.svazky.reduce((s, z) => s + M.svazek + (z.partner ? M.w : 0), 0);

  // Obrys podstromu po řádcích: sudé řádky karty, liché vodorovné spojnice pod nimi. Podstromy se přisunou těsně k sobě.
  const spoj = (a, b, posun) => { b.forEach((r, i) => { if (!r) return; const q = [r[0] + posun, r[1] + posun]; a[i] = a[i] ? [Math.min(a[i][0], q[0]), Math.max(a[i][1], q[1])] : q; }); };
  const odstup = (a, b, mezera) => { let p = -Infinity; b.forEach((r, i) => { if (r && a[i]) p = Math.max(p, a[i][1] + mezera - r[0]); }); return p; };

  function mer(u) {
    const sirka = sirkaBloku(u), stred = M.w / 2;
    let x = M.w;
    const uzly = u.svazky.map((z) => { const uz = x + M.svazek / 2; x += M.svazek + (z.partner ? M.w : 0); return uz; });
    const obrys = [[0, sirka]];
    const skupiny = [];
    const deti = [];   // obrys všech dětí (index 0 = řádek karet dětí)
    u.svazky.forEach((z, i) => {
      if (!z.deti.length) return;
      const g = { i, x: uzly[i], deti: [] };
      z.deti.forEach((d, j) => {
        const m = mer(d);
        const p = deti.length ? odstup(deti, m.obrys, j ? M.mezera : Math.max(M.mezera, M.svazek)) : 0;
        spoj(deti, m.obrys, p);
        g.deti.push({ m, p });
      });
      const s = g.deti.map((d) => d.p + stred);
      g.min = Math.min(...s); g.max = Math.max(...s);
      skupiny.push(g);
    });
    if (skupiny.length) {
      // děti pod své svazky: průměrná odchylka středů skupin od uzlů = 0
      const posun = skupiny.reduce((s, g) => s + g.x - (g.min + g.max) / 2, 0) / skupiny.length;
      for (const g of skupiny) { g.min += posun; g.max += posun; for (const d of g.deti) d.p += posun; }
      obrys[1] = [Math.min(...skupiny.map((g) => Math.min(g.min, g.x))), Math.max(...skupiny.map((g) => Math.max(g.max, g.x)))];
      deti.forEach((r, i) => { if (r) obrys[i + 2] = [r[0] + posun, r[1] + posun]; });
      const ur = urovneSkupin(skupiny);
      skupiny.forEach((g, i) => { g.uroven = ur[i]; });
    }
    return { u, uzly, obrys, skupiny };
  }

  const strom = mer(koren);
  // výška mezer podle nejsložitější rodiny v generaci
  const generace = [];
  (function projdi(m, g) {
    const r = (generace[g] ??= { nad: 0, urovni: 0 });
    r.nad = Math.max(r.nad, m.u.svazky.length - 1);
    for (const s of m.skupiny) { r.urovni = Math.max(r.urovni, s.uroven + 1); for (const d of s.deti) projdi(d.m, g + 1); }
  })(strom, 0);
  let y = 0;
  for (const r of generace) { r.y = y + r.nad * M.krok + (r.nad ? M.krok : 0); y = r.y + M.h + M.popisek + r.urovni * M.krok + (r.urovni ? M.krok : 0); }

  const vlevo = Math.min(...strom.obrys.filter(Boolean).map((r) => r[0]));
  const karty = [], spojnice = [], popisky = [], uzly = [];
  const body = (...p) => p;
  (function umisti(m, x, g) {
    const { u } = m, r = generace[g], pul = r.y + M.h / 2;
    karty.push({ id: u.id, role: 'potomek', x, y: r.y, gen: u.gen, uzel: u });
    u.svazky.forEach((z, i) => {
      const ux = x + m.uzly[i], px = ux + M.svazek / 2;
      const poradi = u.svazky.length > 1 ? i + 1 : 0;   // víc svazků jedné osoby se čísluje, ať popisek patří ke správné spojnici
      uzly.push({ svazek: z.id, poradi, x: ux, y: pul, typ: z.svazek.typ, nejiste: z.svazek.nejiste });
      if (z.partner || z.deti.length) {
        const start = i === 0 ? body([x + M.w, pul], [ux, pul]) : (() => {
          const ry = r.y - M.krok * i, rx = x + M.w - Math.min(14, M.w / 2 / u.svazky.length) * i;   // vzdálenější partner blíž středu karty, ať se oblouky nekříží
          return body([rx, r.y], [rx, ry], [ux, ry], [ux, pul]);
        })();
        spojnice.push({ druh: 'svazek', svazek: z.id, typ: z.svazek.typ, nejiste: z.svazek.nejiste, body: z.partner ? [...start, [px, pul]] : start });
      }
      if (z.partner) {
        karty.push({ id: z.partner, role: 'partner', x: px, y: r.y, gen: u.gen, svazek: z, k: u.id });
        popisky.push({ svazek: z, poradi, x: px, y: r.y + M.h });
      }
    });
    for (const s of m.skupiny) {
      const z = u.svazky[s.i], by = r.y + M.h + M.popisek + M.krok * (s.uroven + .5);
      const dy = generace[g + 1].y;
      for (const d of s.deti) {
        const cx = x + d.p + M.w / 2;
        spojnice.push({ druh: 'dite', svazek: z.id, dite: d.m.u.id, nejiste: d.m.u.nejiste, body: [[x + s.x, pul], [x + s.x, by], [cx, by], [cx, dy]] });
        umisti(d.m, x + d.p, g + 1);
      }
    }
  })(strom, -vlevo, 0);
  const sirka = Math.max(...strom.obrys.filter(Boolean).map((r) => r[1])) - vlevo;
  return { karty, spojnice, popisky, uzly, generace: generace.map((r, i) => ({ gen: i + 1, y: r.y, h: M.h })), sirka, vyska: generace.at(-1).y + M.h + M.popisek, rozmery: M };
}
