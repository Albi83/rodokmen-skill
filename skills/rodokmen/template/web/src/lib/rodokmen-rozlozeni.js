// Rodokmen, 2. část: souřadnice karet a spojnic pro výběr ze sestavRodokmen(). Nezná genealogii ani DOM.
//
// 1) Pořadí: každá generace je řada bloků. Blok = člověk se svými partnery (nebo rodičovský pár) a nikdy se nerozdělí.
//    Sourozenci jsou v řadě od nejstaršího; starší stojí před párem, mladší za ním. Potomci drží stejné pořadí jako jejich rodiče.
// 2) Polohy: bloky se v řadě posouvají, dokud nejsou spojnice co nejkratší. Pořadí ani nejmenší mezery se při tom nemění,
//    takže se karty nemohou překrýt, ať je otevřených větví kolik chce.
// 3) Patra: vodorovné spojnice, které by ležely na sobě, vedou pod sebou v pořadí s nejmenším počtem křížení.

const VYCHOZI = { w: 264, h: 92, mezera: 24, svazek: 40, popisek: 24, krok: 12 };

// ---------- řady: Map generace → bloky zleva doprava ----------
const spoj = (...casti) => { const v = new Map(); for (const c of casti) for (const [g, b] of c) v.set(g, [...(v.get(g) ?? []), ...b]); return v; };
const odRady = (r, g) => new Map([...r].filter(([q]) => q >= g));
const nadRadou = (r, g) => new Map([...r].filter(([q]) => q < g));
const nic = () => new Map();

export function rozlozRodokmen({ kmen }, rozmery = {}) {
  const M = { ...VYCHOZI, ...rozmery };
  const kde = new Map(), svazky = [], cary = [], popisky = [];   // kde: uzel → { blok, dx } jeho karty

  /**
   * Blok v řadě g. vlevo a vpravo = další svazky [{ z, u }] (u = čí je to partner), uprostřed jeden člověk nebo pár s hlavním svazkem.
   * Vrací blok; svazky s dětmi zapíše do `svazky`, spojnice partnerů do `cary`.
   */
  function novyBlok(g, stred, hlavni, vlevo, vpravo) {
    const b = { g, karty: [], sirka: 0, klice: new Set(), x: 0 };
    const karta = (uzel, role) => { const k = { id: uzel?.id ?? null, uzel, odkaz: !!uzel?.odkaz, role, dx: b.sirka }; b.karty.push(k); if (uzel) kde.set(uzel, { blok: b, dx: b.sirka }); b.sirka += M.w; return k; };
    const uzelSvazku = (z, poradi) => { const s = { id: z.svazek.id, svazek: z.svazek, poradi, blok: b, dx: b.sirka + M.svazek / 2, deti: [] }; b.sirka += M.svazek; svazky.push(s); return s; };
    const cekaji = [];
    for (const { z, u } of vlevo) { const p = z.partner && karta(z.partner, 'partner'); cekaji.push({ z, u, p, s: uzelSvazku(z, z.poradi), strana: -1 }); }
    const prvni = karta(stred[0].uzel, stred[0].role);
    if (hlavni) {
      const s = uzelSvazku({ svazek: hlavni.svazek }, hlavni.poradi), druhy = karta(stred[1].uzel, stred[1].role);
      cary.push({ druh: 'svazek', s, blok: b, body: [[prvni.dx + M.w, ['pul']], [druhy.dx, ['pul']]] });
      if (prvni.id && druhy.id) popisky.push({ svazek: hlavni.svazek, blok: b, dx: druhy.dx, poradi: hlavni.poradi });
      hlavni.s = s;
    }
    for (const { z, u } of vpravo) { const s = uzelSvazku(z, z.poradi); cekaji.push({ z, u, s, p: z.partner && karta(z.partner, 'partner'), strana: 1 }); }
    // spojnice k dalším partnerům: k sousedovi rovně, přes jiné karty obloukem nad nimi
    const kolikaty = new Map();
    let oblouk = 0;
    for (const { z, u, p, s, strana } of strana1(cekaji)) {
      const kraj = kde.get(u).dx + (strana > 0 ? M.w : 0), soused = Math.abs(s.dx - kraj) <= M.svazek / 2 + .01, cil = p ? p.dx + (strana > 0 ? 0 : M.w) : s.dx;
      let body = [[kraj, ['pul']], [cil, ['pul']]];
      if (!soused) {
        const klic = `${u.id} ${strana}`, n = (kolikaty.get(klic) ?? 0) + 1, i = ++oblouk;
        kolikaty.set(klic, n);
        const rx = kraj - strana * Math.min(14 * n, M.w / 2 - 14);
        body = [[rx, ['karta']], [rx, ['oblouk', i]], [s.dx, ['oblouk', i]], [s.dx, ['pul']], [cil, ['pul']]];
      }
      if (p || z.deti.length) cary.push({ druh: 'svazek', s, blok: b, body });
      if (p) popisky.push({ svazek: z.svazek, blok: b, dx: p.dx, poradi: z.poradi });
    }
    return b;
  }
  const strana1 = (c) => [...c.filter((x) => x.strana < 0).reverse(), ...c.filter((x) => x.strana > 0)];   // bližší partneři mají nižší oblouk

  const najdi = (z, b) => svazky.find((s) => s.svazek === z.svazek && s.blok === b);
  const dite = (s, uzel, nejiste = uzel.nejiste) => { s.deti.push({ uzel, nejiste }); kde.get(uzel).blok.klice.add(s); };
  /** Děti svazku: každé je blok se vším, co je pod ním a nad jeho partnery. */
  const detiSvazku = (z, b) => spoj(...z.deti.map((d) => { const r = cely(blok(d, b.g + 1)); dite(najdi(z, b), d); return r; }));

  /** Člověk s partnery a potomky. pred / po = příbuzní partnerů, kteří patří vlevo / vpravo. */
  function blok(u, g, role = '') {
    const b = novyBlok(g, [{ uzel: u, role }], null, [], u.svazky.map((z) => ({ z, u })));
    const deti = u.svazky.map((z) => detiSvazku(z, b));
    const stromy = u.svazky.filter((z) => z.partner?.strom).map((z) => nad(z.partner.strom, g));
    return { pred: spoj(...stromy.map((t) => t.starsi)), jadro: spoj(new Map([[g, [b]]]), ...deti), po: spoj(...stromy.flatMap((t) => [t.vlevo, t.nahore, t.vpravo])) };
  }
  const cely = (x) => spoj(x.pred, x.jadro, x.po);

  /**
   * Všechno kolem osoby kmene kromě jejího vlastního bloku (ten kreslí volající, protože je v něm i její partner).
   *   starsi = starší sourozenci, vlevo a vpravo = ostatní v její řadě a níž, nahore = řady nad ní
   */
  function nad(k, g) {
    if (!k?.rodice) return { starsi: nic(), vlevo: nic(), nahore: nic(), vpravo: nic() };
    const { otec, matka } = k.rodice, h = g - 1;
    const dalsi = (r) => (r?.uzel.svazky ?? []).map((z) => ({ z, u: r.uzel }));
    // partneři z dřívějších svazků stojí vlevo, z pozdějších vpravo: pár zůstane u sebe a pořadí svazků je zleva doprava
    const vse = [...dalsi(matka), ...dalsi(otec)], vlevo = vse.filter((x) => x.z.drive), vpravo = [...dalsi(otec), ...dalsi(matka)].filter((x) => !x.z.drive);
    const cislo = (r) => (r?.uzel.svazky.length ? 1 : 0);
    const hlavni = { svazek: k.rodice.svazek, poradi: cislo(otec) + cislo(matka) === 1 ? (cislo(otec) ? k.rodice.poradiOtce : k.rodice.poradiMatky) : 0 };
    const b = novyBlok(h, [{ uzel: otec?.uzel, role: otec ? 'predek' : 'otec' }, { uzel: matka?.uzel, role: matka ? 'predek' : 'matka' }], hlavni, vlevo, vpravo);
    const starsi = spoj(...k.pred.map((u) => cely(blok(u, g)))), mladsi = spoj(...k.po.map((u) => cely(blok(u, g))));
    for (const u of [...k.pred, null, ...k.po]) if (u) dite(hlavni.s, u); else k.cekaNaBlok = () => dite(hlavni.s, k.uzel, k.nejiste);
    const polo = (co) => spoj(...co.map(({ z }) => detiSvazku(z, b)));
    const A = nad(otec, h), B = nad(matka, h);
    for (const r of [otec, matka]) r?.cekaNaBlok?.();
    const stromy = (co) => co.filter(({ z }) => z.partner?.strom).map(({ z }) => { const t = nad(z.partner.strom, h); z.partner.strom.cekaNaBlok?.(); return t; });
    const L = stromy(vlevo), P = stromy(vpravo);
    const pred = spoj(A.vlevo, A.starsi, ...L.flatMap((t) => [t.vlevo, t.starsi, t.nahore]), B.starsi, ...P.map((t) => t.starsi), A.nahore);
    const po = spoj(A.vpravo, ...L.map((t) => t.vpravo), ...P.flatMap((t) => [t.vlevo, t.nahore, t.vpravo]), B.vlevo, B.nahore, B.vpravo);
    return { starsi, vlevo: spoj(odRady(pred, g), polo(vlevo)), nahore: spoj(nadRadou(pred, g), new Map([[h, [b]]]), nadRadou(po, g)), vpravo: spoj(mladsi, polo(vpravo), odRady(po, g)) };
  }

  const X = blok(kmen.uzel, 0, 'vychozi'), K = nad(kmen, 0);
  kmen.cekaNaBlok?.();
  for (const [u] of [...kde]) for (const z of u.svazky ?? []) z.partner?.strom?.cekaNaBlok && !svazky.some((s) => s.deti.some((d) => d.uzel === z.partner)) && z.partner.strom.cekaNaBlok();
  const rady = [...spoj(K.vlevo, K.starsi, X.pred, K.nahore, X.jadro, K.vpravo, X.po)].sort(([a], [b]) => a - b);

  umisti(rady.map(([, b]) => b), svazky, kde, M);

  // ---------- patra vodorovných spojnic ----------
  const xS = (s) => s.blok.x + s.dx, xD = (d) => { const q = kde.get(d.uzel); return q.blok.x + q.dx + M.w / 2; };
  const patra = {};
  for (const [g] of rady) patra[g] = srovnejPatra(svazky.filter((s) => s.blok.g === g && s.deti.length).map((s) => { const deti = s.deti.map(xD), x = xS(s); return { s, x, deti, a: Math.min(x, ...deti), z: Math.max(x, ...deti) }; }));

  // ---------- výšky řádků ----------
  const R = {};
  let y = 0;
  for (const [g] of rady) {
    const oblouku = Math.max(0, ...cary.filter((c) => c.blok.g === g).flatMap((c) => c.body.map(([, [co, i]]) => (co === 'oblouk' ? i : 0))));
    R[g] = { y: y + (oblouku ? (oblouku + 1) * M.krok : 0) };
    y = R[g].y + M.h + M.popisek + (patra[g].length ? (patra[g].pocet + 1) * M.krok : 0);
  }
  const vyska = (g, [co, i = 0]) => ({ karta: R[g].y, pul: R[g].y + M.h / 2, oblouk: R[g].y - M.krok * i, pod: R[g].y + M.h + M.popisek + M.krok * (i + .5) })[co];
  const bloky = rady.flatMap(([, b]) => b), min = Math.min(...bloky.map((b) => b.x)), max = Math.max(...bloky.map((b) => b.x + b.sirka));
  const spojnice = cary.map(({ s, blok: b, body }) => ({ druh: 'svazek', svazek: s.id, typ: s.svazek.typ, nejiste: s.svazek.nejiste, body: body.map(([x, q]) => [b.x + x - min, vyska(b.g, q)]) }));
  for (const [g] of rady) for (const { s, x, patro } of patra[g]) for (const d of s.deti) {
    const dx = xD(d), p = vyska(g, ['pod', patro]);
    spojnice.push({ druh: 'dite', svazek: s.id, dite: d.uzel.id, nejiste: d.nejiste, body: [[x - min, vyska(g, ['pul'])], [x - min, p], [dx - min, p], [dx - min, R[g + 1].y]] });
  }
  return {
    karty: bloky.flatMap((b) => b.karty.map(({ dx, ...k }) => ({ ...k, g: b.g, x: b.x + dx - min, y: R[b.g].y }))),
    uzly: svazky.filter((s) => s.svazek && cary.some((c) => c.s === s)).map((s) => ({ svazek: s.id, x: xS(s) - min, y: vyska(s.blok.g, ['pul']), g: s.blok.g, poradi: s.poradi, typ: s.svazek.typ, nejiste: s.svazek.nejiste })),
    popisky: popisky.map((p) => ({ svazek: p.svazek, poradi: p.poradi, g: p.blok.g, x: p.blok.x + p.dx - min, y: R[p.blok.g].y + M.h })),
    spojnice, generace: rady.map(([g]) => ({ g, y: R[g].y, h: M.h })), sirka: max - min, vyska: R[rady.at(-1)[0]].y + M.h + M.popisek, rozmery: M,
  };
}

/** Vodorovné polohy bloků: co nejkratší spojnice při pevném pořadí a mezerách. Střídavě se srovnává řada po řadě. */
function umisti(rady, svazky, kde, M) {
  const mezi = (a, b) => ([...a.klice].some((s) => b.klice.has(s)) ? M.mezera : 2 * M.mezera);
  for (const r of rady) {
    let x = 0;
    r.forEach((b, i) => { b.vazby = []; b.od = x = i ? x + r[i - 1].sirka + mezi(r[i - 1], b) : 0; });   // od = nejlevější poloha v řadě
    const cela = x + r.at(-1).sirka;
    for (const b of r) b.x = b.od - cela / 2;
  }
  for (const s of svazky) {
    const deti = s.deti.map((d) => kde.get(d.uzel));
    for (const q of deti) {
      const a = { blok: s.blok, dx: s.dx }, b = { blok: q.blok, dx: q.dx + M.w / 2 };
      a.blok.vazby.push([a.dx, b, 1]); b.blok.vazby.push([b.dx, a, 1]);
    }
    for (let i = 1; i < deti.length; i++) if (deti[i].blok !== deti[i - 1].blok) {   // sourozenci drží u sebe
      deti[i].blok.vazby.push([deti[i].dx, deti[i - 1], .2]); deti[i - 1].blok.vazby.push([deti[i - 1].dx, deti[i], .2]);
    }
  }
  for (let kolo = 0; kolo < 240; kolo++) {
    let zmena = 0;
    for (const r of kolo % 2 ? rady : [...rady].reverse()) {
      const hromady = [];   // sousední bloky, které na sebe tlačí, se posouvají společně
      for (const b of r) {
        let vaha = 1e-7, soucet = 1e-7 * b.x;
        for (const [dx, k, w] of b.vazby) { const cil = k.blok.x + k.dx - dx, v = w / (Math.abs(cil - b.x) + 40); vaha += v; soucet += v * cil; }
        let h = { bloky: [b], vaha, soucet: soucet - vaha * b.od };
        while (hromady.length && hromady.at(-1).soucet / hromady.at(-1).vaha >= h.soucet / h.vaha) {
          const p = hromady.pop();
          h = { bloky: [...p.bloky, ...h.bloky], vaha: p.vaha + h.vaha, soucet: p.soucet + h.soucet };
        }
        hromady.push(h);
      }
      for (const h of hromady) for (const b of h.bloky) { const x = h.soucet / h.vaha + b.od; zmena = Math.max(zmena, Math.abs(x - b.x)); b.x = x; }
    }
    if (kolo > 12 && zmena < .2) break;
  }
  for (const r of rady) r.forEach((b, i) => { b.x = Math.round(b.x); if (i) b.x = Math.max(b.x, r[i - 1].x + b.od - r[i - 1].od); });
}

/** Rozdělí vodorovné čáry jedné řady do pater, aby neležely na sobě a co nejméně se křížily se svislými. */
function srovnejPatra(cary) {
  const uvnitr = (x, c) => x > c.a + 1 && x < c.z - 1, kryji = (p, q) => p.a <= q.z + 4 && q.a <= p.z + 4, rovna = (c) => c.z - c.a < 1;
  // kolik křížení vznikne, když p vede nad q (svislice dětí p protnou q, svislice rodičů q protne p; totožné svislice by splynuly)
  const cena = (p, q) => (kryji(p, q) ? p.deti.filter((x) => uvnitr(x, q)).length + (uvnitr(q.x, p) ? 1 : 0) + 1000 * p.deti.filter((x) => Math.abs(x - q.x) < 4).length : 0);
  const poradi = [];
  for (const c of cary.filter((q) => !rovna(q)).sort((p, q) => q.z - q.a - (p.z - p.a))) {
    let nej = 0, nejCena = Infinity;
    for (let i = 0; i <= poradi.length; i++) {
      const v = poradi.reduce((n, q, j) => n + (j < i ? cena(q, c) : cena(c, q)), 0);
      if (v < nejCena) { nejCena = v; nej = i; }
    }
    poradi.splice(nej, 0, c);
  }
  poradi.forEach((c, i) => { c.patro = Math.max(-1, ...poradi.slice(0, i).filter((q) => kryji(q, c)).map((q) => q.patro)) + 1; });
  for (const c of cary) c.patro ??= 0;
  cary.pocet = Math.max(0, ...cary.map((c) => c.patro)) + 1;
  return cary;
}
