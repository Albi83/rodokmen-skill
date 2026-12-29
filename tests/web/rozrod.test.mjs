// Testy Rozrodu (genealogická logika a rozložení) na vymyšlených osobách. Bez závislostí, z kořene repozitáře:
//   node --test tests/web/rozrod.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
const lib = new URL('../../skills/rodokmen/template/web/src/lib/', import.meta.url);
const { sestavGraf, zaradBocniho, narozeni, datum, seradZname } = await import(new URL('rozrod-graf.js', lib));
const { sestavRozrod, projdi, vztahPotomka, nazevGenerace, popisSvazku, kotva, rodiceOsoby } = await import(new URL('rozrod.js', lib));
const { rozloz, urovneSkupin } = await import(new URL('rozrod-rozlozeni.js', lib));

// ---------- pomůcky: malý web z Kekulého čísel, stejný tvar jako export_web.py ----------
function web(P, { rodiny = {}, side = {}, zijici = true } = {}) {
  const people = {}, families = {};
  const s = (k) => (P[k] ? `p${k}` : null);
  for (const [k0, p] of Object.entries(P)) {
    const k = +k0;
    people[`p${k}`] = { k, slug: `p${k}`, name: p.n, y: p.y ?? '', years: p.y ?? '', st: p.st ?? 'doc', sex: k === 1 ? 'M' : k % 2 ? 'F' : 'M',
      facts: p.f ?? [], note: p.note ?? '', side: side[k] ?? [], family: P[2 * k] || P[2 * k + 1] ? `f${k}` : null };
    if (people[`p${k}`].family) families[`f${k}`] = { id: `f${k}`, father: s(2 * k), mother: s(2 * k + 1), children: [`p${k}`], marriage: p.snatek ?? [] };
  }
  return { people, families, root: 'p1', aliases: {}, rodiny, config: { zijici } };
}
const ZAKLAD = { 1: { n: 'Petr Test', y: '* 1980' }, 2: { n: 'Josef Test', y: '* 1950' }, 3: { n: 'Eva Zkušební', y: '* 1952' },
  4: { n: 'Karel Test', y: '1920 – 1990' }, 5: { n: 'Marie Vzorová', y: '1925 – 2000' } };
const os = (n, y, sex, dalsi = {}) => ({ n, y, sex, st: 'fam', ...dalsi });
const BRATR = {
  osoby: { bratr: os('Bratr Test', '* 1976', 'M'), prvni: os('První Partnerka', '', 'F'), druha: os('Druhá Partnerka', '', 'F'), treti: os('Třetí Partnerka', '', 'F'), vitek: os('Vítek Test', '* 2001', 'M') },
  svazky: [{ partneri: [2, 3], deti: ['bratr'] },
    { partneri: ['bratr', 'prvni'], typ: 'manzelstvi', stav: 'rozvod', bezdetny: true },
    { partneri: ['bratr', 'druha'], typ: 'partnerstvi', stav: 'ukonceny', deti: ['vitek'] },
    { partneri: ['bratr', 'treti'], typ: 'partnerstvi', stav: 'soucasny', bezdetny: true }],
};
const uzel = (koren, id) => { let u; projdi(koren, (x) => { if (x.id === id) u ??= x; }); return u; };
const cisla = (g) => (n) => g.osoby[n.id].n;

test('povinný test: tři vztahy bratra, Vítek jen u druhého', () => {
  const g = sestavGraf(web(ZAKLAD, { rodiny: BRATR }));
  assert.deepEqual(g.problemy, []);
  const b = uzel(sestavRozrod(g, 'p2'), 'r-bratr');
  assert.deepEqual(b.svazky.map((s) => g.osoby[s.partner].n), ['První Partnerka', 'Druhá Partnerka', 'Třetí Partnerka']);
  assert.deepEqual(b.svazky.map((s) => popisSvazku(s.svazek)),
    ['manželství · rozvedené · bezdětné', 'partnerství bez sňatku · ukončené', 'partnerství bez sňatku · současné · bezdětné']);
  assert.deepEqual(b.svazky.map((s) => s.deti.map(cisla(g))), [[], ['Vítek Test'], []]);
  assert.deepEqual(b.svazky.map((s) => s.vztah), ['bývalá manželka syna', 'bývalá partnerka syna', 'partnerka syna']);
  // spojnice k Vítkovi vychází z uzlu druhého svazku
  const r = rozloz(sestavRozrod(g, 'p2'));
  const cara = r.spojnice.filter((s) => s.dite === 'r-vitek');
  assert.equal(cara.length, 1);
  assert.equal(cara[0].svazek, 'z-3');
  assert.equal(cara[0].body[0][0], r.uzly.find((u) => u.svazek === 'z-3').x);
});

test('víc partnerů i u potomka v nižší generaci', () => {
  const rodiny = structuredClone(BRATR);
  Object.assign(rodiny.osoby, { x: os('X', '', 'F'), y: os('Y', '', 'F'), d1: os('D1', '* 2024', 'F'), d2: os('D2', '* 2021', 'M'), d3: os('D3', '* 2022', 'M') });
  rodiny.svazky.push({ partneri: ['vitek', 'y'], typ: 'manzelstvi', od: '2023', deti: ['d1'] }, { partneri: ['vitek', 'x'], typ: 'partnerstvi', od: '2020', deti: ['d3', 'd2'] });
  const g = sestavGraf(web(ZAKLAD, { rodiny }));
  const m = uzel(sestavRozrod(g, 'p4'), 'r-vitek');
  assert.equal(m.gen, 4);
  assert.deepEqual(m.svazky.map((s) => [g.osoby[s.partner].n, s.deti.map(cisla(g))]), [['X', ['D2', 'D3']], ['Y', ['D1']]]);
  assert.equal(m.svazky[0].deti[0].gen, 5);
  assert.equal(m.svazky[0].deti[0].vztah, 'prapravnuk');
});

test('úplný rozrod po mužské i ženské linii', () => {
  const rodiny = { osoby: { teta: os('Teta', '* 1948', 'F'), stryc: os('Strýc', '', 'M'), sest: os('Sestřenice', '* 1970', 'F'), jeji: os('Její syn', '* 1995', 'M') },
    svazky: [{ partneri: [4, 5], deti: ['teta'] }, { partneri: ['teta', 'stryc'], deti: ['sest'] }, { partneri: ['sest', null], deti: ['jeji'] }] };
  const g = sestavGraf(web(ZAKLAD, { rodiny }));
  const jmena = []; projdi(sestavRozrod(g, 'p5'), (u) => jmena.push(g.osoby[u.id].n));
  assert.deepEqual(jmena.sort(), ['Josef Test', 'Její syn', 'Marie Vzorová', 'Petr Test', 'Sestřenice', 'Teta'].sort());
  assert.equal(uzel(sestavRozrod(g, 'p5'), 'r-sest').svazky[0].partner, null);   // druhý rodič se nedoplňuje
});

test('generace a příbuzenské popisky', () => {
  assert.deepEqual([1, 2, 3, 4, 5].map((n) => vztahPotomka(n, 'M')), ['', 'syn', 'vnuk', 'pravnuk', 'prapravnuk']);
  assert.deepEqual([2, 3, 4, 5].map((n) => vztahPotomka(n, 'F')), ['dcera', 'vnučka', 'pravnučka', 'prapravnučka']);
  assert.deepEqual([1, 2, 3, 4, 5].map(nazevGenerace), ['výchozí osoba', 'děti', 'vnoučata', 'pravnoučata', 'prapravnoučata']);
  const P = Object.fromEntries([1, 2, 4, 8, 16, 32].map((k, i) => [k, { n: `Muž ${k}`, y: `${1980 - 30 * i} – 2000` }]));
  const g = sestavGraf(web(P));
  const k = sestavRozrod(g, 'p32');
  const gen = {}; projdi(k, (u) => { gen[u.id] = u.gen; });
  assert.deepEqual(gen, { p32: 1, p16: 2, p8: 3, p4: 4, p2: 5 });       // 5 generací, šestá se jen ohlásí
  assert.equal(uzel(k, 'p2').dal, 1);
  assert.equal(uzel(sestavRozrod(g, 'p4'), 'p1').vztah, 'vnuk');          // vztah je vždy k aktuální výchozí osobě
});

test('sourozenci podle narození, neznámé narození se nedomýšlí', () => {
  const rodiny = { osoby: { a: os('A', '', 'M'), b: os('B', '* 1985', 'M'), c: os('C', '† 1970', 'M'), d: os('D', '* 1950', 'M', { f: ['* 5. 3. 1950 Ves'] }), e: os('E', '* 1950', 'F', { f: ['* 1. 2. 1950 Ves'] }) },
    svazky: [{ partneri: [2, 3], deti: ['a', 'b', 'c', 'd', 'e'] }] };
  const g = sestavGraf(web(ZAKLAD, { rodiny }));
  assert.deepEqual(sestavRozrod(g, 'p2').svazky[0].deti.map(cisla(g)), ['E', 'D', 'Petr Test', 'B', 'A', 'C']);
});

test('pořadí partnerů: ruční, podle dat, bez dat podle zápisu', () => {
  const osoby = { a: os('A', '', 'F'), b: os('B', '', 'F'), c: os('C', '', 'F'), x: os('X', '* 1900', 'M') };
  const poradi = (sv) => { const g = sestavGraf(web(ZAKLAD, { rodiny: { osoby, svazky: sv.map(([p, d]) => ({ partneri: ['x', p], ...d })) } })); return sestavRozrod(g, 'r-x').svazky.map((s) => g.osoby[s.partner].n).join(''); };
  assert.equal(poradi([['a', { od: '1935' }], ['b', { od: '12. 5. 1921' }], ['c', { od: '1930' }]]), 'BCA');
  assert.equal(poradi([['a', {}], ['b', {}], ['c', {}]]), 'ABC');
  assert.equal(poradi([['a', { od: '1935' }], ['b', {}], ['c', { od: '1930' }]]), 'CBA');   // B bez data zůstane na svém místě
  assert.equal(poradi([['a', { poradi: 3, od: '1900' }], ['b', { poradi: 1 }], ['c', { poradi: 2 }]]), 'BCA');
  assert.deepEqual(seradZname([3, null, 1], (x) => x), [1, null, 3]);
});

test('typ a stav svazku jsou nezávislé a neznámé údaje se netvrdí', () => {
  const s = (d) => popisSvazku({ deti: [], ...d });
  assert.equal(s({ typ: 'manzelstvi' }), 'manželství');
  assert.equal(s({ typ: 'partnerstvi', stav: 'soucasny', od: '2010' }), 'partnerství bez sňatku · současné · od 2010');
  assert.equal(s({}), 'druh svazku neuveden');
  const g = sestavGraf(web(ZAKLAD, { rodiny: { osoby: { x: os('X', '', 'F') }, svazky: [{ partneri: [1, 'x'], typ: 'partnerstvi', stav: 'rozvod' }] } }));
  assert.match(g.problemy[0], /rozvod patří jen k manželství/);
  assert.equal(g.svazky['z-1'].stav, null);
});

test('sňatek s jiným partnerem se rodině nepřipíše', () => {
  const P = structuredClone(ZAKLAD);
  P[2].snatek = ['× 1. 2. 1940 Ves, Jiná Osoba', '× 20. 6. 1946 Ves, Marie Vzorová']; P[1].snatek = ['× 1970 Ves, Cizí Žena'];
  const g = sestavGraf(web(P));
  assert.deepEqual([g.svazky.f2.typ, g.svazky.f2.od], ['manzelstvi', '20. 6. 1946']);
  assert.equal(g.svazky.f1.typ, null);
});

test('nejisté osoby a vazby, chybějící datum není nejistota', () => {
  const P = structuredClone(ZAKLAD); P[4].st = 'prob';
  const g = sestavGraf(web(P, { rodiny: { osoby: { n: os('N', '', 'M'), bez: os('Bez data', '', 'M') }, svazky: [{ partneri: [2, 3], deti: [{ o: 'n', nejiste: true }, 'bez'] }] } }));
  assert.equal(g.osoby.p4.nejista, true);
  assert.equal(g.svazky.f2.deti[0].nejiste, true);                       // rodič je jen pravděpodobný
  const deti = Object.fromEntries(g.svazky.f1.deti.map((d) => [d.id, d.nejiste]));
  assert.deepEqual(deti, { p1: false, 'r-n': true, 'r-bez': false });
  assert.equal(g.osoby['r-bez'].nejista, false);
  const r = rozloz(sestavRozrod(g, 'p2'));
  assert.equal(r.spojnice.find((s) => s.dite === 'r-n').nejiste, true);
});

test('boční příbuzní z volného textu: jen jednoznační sourozenci', () => {
  const z = (name, text = '', dite = 'Jan Test') => zaradBocniho({ name, text }, dite);
  assert.deepEqual([z('Karel Test (1892 – 1970), bratr Jana').osoba.n, z('Karel Test (1892 – 1970), bratr Jana').osoba.sx], ['Karel Test', 'M']);
  assert.equal(z('Marie Testová (1892–1970)', 'Sestra Jana, provdaná do Vsi.').osoba.sx, 'F');
  assert.equal(z('Marie Testová (* 1892), sestra Jana', 'Pokřtěna 3. 4. 1892 ve Vsi.').osoba.nar, 18920403);
  assert.equal(z('Karel (* 1777), pravděpodobně bratr Jana').nejiste, true);
  assert.equal(z('Karel Test (* 1728), bratr', 'Křest 1728 (nejspíš 11.) ve Vsi.').nejiste, false);   // nejistý je den, ne vazba
  assert.equal(z('Marianna (Marie) Testová (1845–1916), sestra').osoba.n, 'Marianna (Marie) Testová');
  assert.deepEqual([z('Jan Test (* 1691 (?)), bratr').osoba.n, z('Jan Test (* 1691 (?)), bratr').osoba.y], ['Jan Test', '* 1691 (?)']);
  for (const [n, t] of [['Karel (* 1896), nevlastní bratr'], ['Anna, první manželka'], ['Další sourozenci Jana'], ['Karel (* 1700)', 'Bratr Tomáše z Lhoty.'], ['Karel (* 1700)', 'Soused.'], ['František (* 1816), bratr Jana, a jeho rodina']])
    assert.ok(z(n, t).duvod, n);
});

test('nezařazení příbuzní se neztratí, zdvojené zápisy se sloučí', () => {
  const side = { 2: [{ name: 'Hana Testová (* 1948), sestra Josefa', text: '' }, { name: 'Hana Testová (1948), sestra Josefa', text: '' }, { name: 'Otto (* 1940), nevlastní bratr', text: 'x' }] };
  const g = sestavGraf(web(ZAKLAD, { side }));
  assert.deepEqual(g.svazky.f2.deti.map((d) => d.id), ['b-hana-testova-1948', 'p2']);
  assert.deepEqual(g.nezarazeni.map((n) => n.n), ['Otto (* 1940), nevlastní bratr']);
  // osoba vedená v rodiny.json nahradí svůj textový zápis
  const g2 = sestavGraf(web(ZAKLAD, { side, rodiny: { osoby: { hana: os('Hana Testová', '* 1948', 'F', { bok: { k: 2, n: side[2][0].name } }) }, svazky: [{ partneri: [4, 5], deti: ['hana'] }] } }));
  assert.deepEqual(g2.svazky.f2.deti.map((d) => d.id), ['r-hana', 'p2']);
});

test('sourozenec zapsaný u rodiče: zařadí se jen při shodě jmen a věku', () => {
  const side = { 4: [   // Karel (* 1920), v linii jeho syn Josef (* 1950)
    { name: 'Hana Testová (* 1948)', text: 'Dcera Karla, sestra Josefa. Provdaná.' },
    { name: 'Jiří Test (* 1945)', text: 'Starší bratr děda Josefa, * 3. 2. 1945 Ves.' },
    { name: 'Ota Test (* 1946)', text: 'Syn Františka (* 1890), synovec Karla.' },
    { name: 'Ivo Test (* 1947)', text: 'Bratr Tomáše.' },
    { name: 'Vít Test (* 1905)', text: 'Bratr Josefa.' }] };
  const g = sestavGraf(web({ ...ZAKLAD, 8: { n: 'Jan Test', y: '1890 – 1950' } }, { side }));
  assert.deepEqual(g.svazky.f2.deti.map((d) => g.osoby[d.id].n), ['Jiří Test', 'Hana Testová', 'Josef Test']);
  assert.equal(g.osoby['b-hana-testova-1948'].sx, 'F');
  assert.deepEqual(g.svazky.f4.deti.map((d) => d.id), ['p4']);              // mezi sourozence rodiče se nedostanou
  assert.deepEqual(g.nezarazeni.map((n) => n.n), ['Ota Test (* 1946)', 'Ivo Test (* 1947)', 'Vít Test (* 1905)']);
  // slovo za „sestra“ psané malým písmenem není jméno jiné osoby
  assert.equal(zaradBocniho({ name: 'Marie (* 1892)', text: 'Sestra provdaná do Vsi.' }, 'Jan Test').osoba.sx, 'F');
});

test('navigace k rodičům: otec a matka mimo rozrod, neznámý se nenabízí', () => {
  const g = sestavGraf(web(ZAKLAD, { rodiny: BRATR }));
  assert.deepEqual(rodiceOsoby(g, 'r-bratr').map((r) => [r.id, r.vztah]), [['p2', 'otec'], ['p3', 'matka']]);
  assert.deepEqual(rodiceOsoby(g, 'p4'), []);
  const osoby = { m: os('Matka', '', 'F'), d: os('Dítě', '', 'M'), x: os('X', '', 'F'), y: os('Y', '', 'M'), z: os('Z', '', 'M') };
  const g2 = sestavGraf(web(ZAKLAD, { rodiny: { osoby, svazky: [{ partneri: ['m'], deti: [{ o: 'd', nejiste: true }] }, { partneri: ['x', 'y'], deti: ['z'] }] } }));
  assert.deepEqual(rodiceOsoby(g2, 'r-d'), [{ id: 'r-m', vztah: 'matka', nejiste: true }]);
  assert.deepEqual(rodiceOsoby(g2, 'r-z').map((r) => r.id), ['r-y', 'r-x']);   // otec první bez ohledu na pořadí v datech
  const ids = []; projdi(sestavRozrod(g, 'r-vitek'), (u) => ids.push(u.id));
  assert.deepEqual(ids, ['r-vitek']);                                        // rodiče ani sourozenci v rozrodu nejsou
});

test('víc svazků se čísluje, jediný ne', () => {
  const g = sestavGraf(web(ZAKLAD, { rodiny: BRATR }));
  const r = rozloz(sestavRozrod(g, 'r-bratr'));
  assert.deepEqual(r.uzly.map((u) => u.poradi), [1, 2, 3]);
  assert.deepEqual(r.popisky.map((p) => p.poradi), [1, 2, 3]);
  assert.deepEqual(rozloz(sestavRozrod(g, 'p2')).uzly.filter((u) => u.svazek === 'f1').map((u) => u.poradi), [0]);
});

test('dítě má jediné rodiče, chybné odkazy se ohlásí', () => {
  const rodiny = { osoby: { x: os('X', '', 'F'), d: os('D', '', 'M') }, svazky: [{ partneri: [2, 3], deti: ['d'] }, { partneri: [2, 'x'], deti: ['d', 1, 'nikdo'] }, { partneri: ['nikdo', 'x'] }] };
  const g = sestavGraf(web(ZAKLAD, { rodiny }));
  assert.equal(g.problemy.length, 4);
  const vyskyty = Object.values(g.svazky).flatMap((s) => s.deti.map((d) => d.id));
  assert.equal(new Set(vyskyty).size, vyskyty.length);
});

test('sňatek příbuzných: potomci se nakreslí jen jednou', () => {
  const osoby = Object.fromEntries(['otec', 'syn', 'dcera', 'vnuk', 'vnucka', 'dite'].map((k) => [k, os(k, '', k.match(/dcera|vnucka/) ? 'F' : 'M')]));
  const g = sestavGraf(web(ZAKLAD, { rodiny: { osoby, svazky: [{ partneri: ['otec'], deti: ['syn', 'dcera'] }, { partneri: ['syn'], deti: ['vnuk'] }, { partneri: ['dcera'], deti: ['vnucka'] }, { partneri: ['vnuk', 'vnucka'], deti: ['dite'] }] } }));
  const k = sestavRozrod(g, 'r-otec'); let n = 0;
  projdi(k, (u) => { n += u.id === 'r-dite'; });
  assert.equal(n, 1);
  assert.equal(uzel(k, 'r-vnucka').svazky[0].odkaz, true);
});

test('žijící osoby z rodiny.json se mimo místní náhled neukážou', () => {
  const g = sestavGraf(web(ZAKLAD, { rodiny: BRATR, zijici: false }));
  const vse = JSON.stringify(g);
  for (const t of ['Vítek', 'Partnerka', 'rozvod', 'partnerstvi', 'Bratr Test']) assert.ok(!vse.includes(t), t);
  assert.equal(g.svazky['z-3'].deti.length, 1);
});

test('kotva: osoba bez stránky vede k nejbližšímu přímému předkovi', () => {
  const g = sestavGraf(web(ZAKLAD, { rodiny: BRATR }));
  assert.equal(kotva(g, 'r-vitek'), 'p2');
  assert.equal(kotva(g, 'r-treti'), 'p2');
});

test('data narození', () => {
  assert.equal(datum('12. 3. 1873'), 18730312);
  assert.equal(datum('3/1867'), 18670300);
  for (const y of ['† před 1823', '? – 1850', '??? – 1905', '– 1900', '']) assert.equal(narozeni(y), null, y);
  assert.equal(narozeni('asi 1720–1785'), 17200000);
});

// ---------- rozložení ----------
function nahodna(sem) {   // opakovatelný náhodný rozrod s více svazky
  let s = sem; const r = () => (s = (s * 16807) % 2147483647) / 2147483647;
  const osoby = { k: os('K', '', 'M') }, svazky = []; let n = 0;
  (function rod(id, g) {
    if (g > 5) return;
    for (let i = 0, m = g === 1 ? 2 : Math.floor(r() * 4); i < m; i++) {
      const p = r() < .15 ? null : `p${n++}`; if (p) osoby[p] = os(p, '', 'F');
      const deti = []; for (let j = 0, d = Math.floor(r() * 4); j < d; j++) { const c = `d${n++}`; osoby[c] = os(c, '', 'M'); deti.push(c); }
      svazky.push({ partneri: [id, p], deti }); deti.forEach((c) => rod(c, g + 1));
    }
  })('k', 1);
  return sestavRozrod(sestavGraf(web(ZAKLAD, { rodiny: { osoby, svazky } })), 'r-k');
}
const usecky = (s) => s.body.slice(1).map((b, i) => ({ a: s.body[i], b, s })).filter(({ a, b }) => a[0] !== b[0] || a[1] !== b[1]);

test('rozložení: karty se nepřekrývají, partner hned za osobou, spojnice různých svazků se nekříží', () => {
  for (let sem = 1; sem <= 60; sem++) {
    const r = rozloz(nahodna(sem)), { w, h, svazek } = r.rozmery;
    for (const g of r.generace) {
      const rada = r.karty.filter((k) => k.gen === g.gen).sort((a, b) => a.x - b.x);
      rada.forEach((k, i) => { assert.equal(k.y, g.y); if (i) assert.ok(k.x - rada[i - 1].x >= w - 1e-6, `překryv ${sem}`); });
      rada.forEach((k, i) => { if (k.role === 'partner') { const p = rada[i - 1]; assert.ok(p.id === k.k || p.k === k.k, `partner ${sem}`); } });
    }
    assert.ok(r.karty.every((k) => k.x >= -1e-6 && k.x + w <= r.sirka + 1e-6));
    const u = r.spojnice.flatMap(usecky), sv = u.filter((x) => x.a[0] === x.b[0]), vo = u.filter((x) => x.a[1] === x.b[1]);
    assert.equal(sv.length + vo.length, u.length);
    for (const v of sv) for (const o of vo) {
      if (v.s.svazek === o.s.svazek) continue;
      const [y1, y2] = [v.a[1], v.b[1]].sort((a, b) => a - b), [x1, x2] = [o.a[0], o.b[0]].sort((a, b) => a - b);
      assert.ok(!(v.a[0] > x1 + .01 && v.a[0] < x2 - .01 && o.a[1] > y1 + .01 && o.a[1] < y2 - .01), `křížení sem=${sem} ${v.s.svazek} × ${o.s.svazek}`);
    }
    // dvě vodorovné části různých svazků nikdy neleží na sobě
    for (const a of vo) for (const b of vo) if (a.s.svazek < b.s.svazek && Math.abs(a.a[1] - b.a[1]) < .01) {
      const [p, q] = [a, b].map((z) => [z.a[0], z.b[0]].sort((m, n) => m - n));
      assert.ok(Math.min(p[1], q[1]) - Math.max(p[0], q[0]) < .01, `splynutí sem=${sem} ${a.s.svazek} + ${b.s.svazek}`);
    }
    // svislice neprochází kartou
    for (const v of sv) for (const k of r.karty) { const [y1, y2] = [v.a[1], v.b[1]].sort((a, b) => a - b); assert.ok(!(v.a[0] > k.x + .5 && v.a[0] < k.x + w - .5 && y2 > k.y + .5 && y1 < k.y + h - .5), `karta sem=${sem}`); }
    assert.ok(svazek > 0);
  }
});

test('úrovně skupin dětí', () => {
  assert.deepEqual(urovneSkupin([{ x: 10, min: 0, max: 50 }, { x: 30, min: 60, max: 90 }]), [1, 0]);
  assert.deepEqual(urovneSkupin([{ x: 80, min: 0, max: 20 }, { x: 90, min: 40, max: 60 }]), [0, 1]);
});
