// Testy Rodokmenu (výběr osob, rozbalování, rozložení) na vymyšlených osobách. Z kořene repozitáře:
//   node --test tests/web/rodokmen.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
const lib = new URL('../../skills/rodokmen/template/web/src/lib/', import.meta.url);
const { vychoziPohled, prepni, sestavRodokmen, projdiVse, vztahPribuzneho } = await import(new URL('rodokmen.js', lib));
const { rozlozRodokmen } = await import(new URL('rodokmen-rozlozeni.js', lib));

// ---------- malý graf: [otec, matka, ...děti]; žena = jméno končící na „a“ (kromě mužů v MUZI) ----------
const MUZI = /^(Pra)?[Dd]eda$|^Strejda$/;
function graf(rodiny) {
  const osoby = {}, svazky = {}, vlastni = {}, puvod = {};
  const o = (id) => { if (id) osoby[id] ??= { id, n: `${id} Test`, sx: /a$/.test(id) && !MUZI.test(id) ? 'F' : 'M', y: '' }; };
  rodiny.forEach(([a, b, ...deti], i) => {
    const id = `s${i}`;
    [a, b, ...deti].forEach(o);
    svazky[id] = { id, a: a || null, b: b || null, typ: 'manzelstvi', stav: null, deti: deti.map((d) => ({ id: d, nejiste: false })) };
    for (const x of [a, b]) if (x) (vlastni[x] ??= []).push(id);
    for (const d of deti) puvod[d] = id;
  });
  return { osoby, svazky, vlastni, puvod };
}
const RODINA = [
  ['Otec', 'Matka', 'Bratr', 'Petr', 'Sestra'], ['Deda', 'Baba', 'Strejda', 'Otec', 'Tetka'], ['Dedek', 'Babka', 'Matka', 'Ujec'],
  ['Petr', 'Jana', 'Syn', 'Dcera'], ['Tchan', 'Tchyna', 'Jana', 'Svagr'], ['Pradeda', 'Prababa', 'Prastryc', 'Deda'],
  ['Strejda', 'Zena', 'Bratranec', 'Sestrena'], ['Otec', 'Druha', 'Polobratr'], ['Bratranec', 'Nevesta', 'Pravnuk'], ['Tatik', 'Matkana', 'Nevesta'], ['', 'Samota', 'Dedek'],
  ['Praded', 'Prabab', 'Baba', 'Babin'], ['Babin', 'Babina', 'Babinec'], ['Babinec', 'Babincova', 'Babinek'],
];
const G = graf(RODINA);
const videt = (p) => { const s = new Set(); projdiVse(sestavRodokmen(G, p).kmen, (u) => { if (!u.odkaz) s.add(u.id); }); return s; };
const uzel = (p, id) => { let r; projdiVse(sestavRodokmen(G, p).kmen, (u) => { if (u.id === id && !u.odkaz) r = u; }); return r; };
const ma = (p, ...ids) => { const v = videt(p); for (const i of ids) assert.ok(v.has(i), `${i} má být vidět`); };
const nema = (p, ...ids) => { const v = videt(p); for (const i of ids) assert.ok(!v.has(i), `${i} nemá být vidět`); };

function zkontroluj(p, g = G) {   // nic se nepřekrývá, každá osoba je jednou a čáry končí u karet
  const R = rozlozRodokmen(sestavRodokmen(g, p)), { w, h } = R.rozmery;
  for (let i = 0; i < R.karty.length; i++) for (let j = 0; j < i; j++) {
    const a = R.karty[i], b = R.karty[j];
    assert.ok(a.y !== b.y || Math.abs(a.x - b.x) >= w, `překryv ${a.id} × ${b.id} v pohledu ${p.otevrene}`);
  }
  const plne = R.karty.filter((k) => k.id && !k.odkaz).map((k) => k.id);
  assert.equal(new Set(plne).size, plne.length);
  for (const s of R.spojnice.filter((x) => x.druh === 'dite')) {
    const [x, y] = s.body.at(-1);
    assert.ok(R.karty.some((k) => k.id === s.dite && Math.abs(k.x + w / 2 - x) < .01 && k.y === y), `čára k ${s.dite}`);
  }
  // vodorovná čára manželství nesmí procházet cizí kartou
  for (const s of R.spojnice) for (let i = 1; i < s.body.length; i++) {
    const [[x1, y1], [x2, y2]] = [s.body[i - 1], s.body[i]];
    if (y1 === y2) for (const k of R.karty) assert.ok(!(y1 > k.y + 1 && y1 < k.y + h - 1 && Math.max(x1, x2) > k.x + 1 && Math.min(x1, x2) < k.x + w - 1), `čára ${s.svazek} přes ${k.id}`);
  }
  // spojnice dvou různých svazků nesmí ležet na sobě (křížit se smí)
  const vod = R.spojnice.flatMap((s) => s.body.slice(1).map((b, i) => [s.svazek, s.body[i], b])).filter(([, a, b]) => a[1] === b[1]);
  for (const [s1, a, b] of vod) for (const [s2, c, d] of vod) if (s1 < s2 && a[1] === c[1])
    assert.ok(Math.min(Math.max(a[0], b[0]), Math.max(c[0], d[0])) - Math.max(Math.min(a[0], b[0]), Math.min(c[0], d[0])) < 1, `čáry ${s1} a ${s2} na sobě v pohledu ${p.otevrene}`);
  return R;
}

test('po otevření: partner, děti, rodiče, sourozenci a prarodiče; dál jen značky', () => {
  const p = vychoziPohled(G, 'Petr');
  ma(p, 'Petr', 'Jana', 'Syn', 'Dcera', 'Otec', 'Matka', 'Bratr', 'Sestra', 'Deda', 'Baba', 'Dedek', 'Babka');
  nema(p, 'Strejda', 'Pradeda', 'Tchan', 'Polobratr', 'Ujec');
  assert.equal(uzel(p, 'Deda').znacky.nahoru.n, 2);
  assert.equal(uzel(p, 'Otec').znacky.strany.n, 2);
  assert.equal(uzel(p, 'Otec').znacky.dolu.n, 2);
  assert.equal(uzel(p, 'Jana').znacky.nahoru.n, 2);
  assert.equal(uzel(p, 'Babka').znacky.nahoru, undefined);
  assert.equal(uzel(p, 'Syn').znacky.dolu, undefined);
  zkontroluj(p);
});

test('ty → předci manželky → zpět: vždy jedna strana, společné děti zůstanou', () => {
  const p = vychoziPohled(G, 'Petr'), z = prepni(G, p, 'r:Jana');
  ma(z, 'Petr', 'Jana', 'Syn', 'Dcera', 'Tchan', 'Tchyna');
  nema(z, 'Otec', 'Matka', 'Bratr', 'Deda');
  assert.equal(uzel(z, 'Petr').znacky.nahoru.n, 2);
  assert.equal(uzel(z, 'Petr').znacky.strany.n, 2);
  zkontroluj(z);
  const s = prepni(G, z, 's:Jana'); ma(s, 'Svagr'); zkontroluj(s);
  const zpet = prepni(G, z, 'r:Petr');
  ma(zpet, 'Otec', 'Matka', 'Syn'); nema(zpet, 'Tchan', 'Tchyna'); zkontroluj(zpet);
});

test('strýcové a bratranci: do stran i dolů může být otevřeno víc větví', () => {
  let p = vychoziPohled(G, 'Petr');
  for (const k of ['s:Otec', 'd:Strejda', 's:Matka', 'd:Bratranec', 'd:Otec']) { p = prepni(G, p, k); zkontroluj(p); }
  ma(p, 'Strejda', 'Zena', 'Bratranec', 'Sestrena', 'Tetka', 'Ujec', 'Pravnuk', 'Druha', 'Polobratr', 'Petr', 'Syn');
  assert.equal(uzel(p, 'Bratranec').vztah, 'bratranec');
  assert.equal(uzel(p, 'Strejda').vztah, 'strýc');
  assert.equal(uzel(p, 'Polobratr').vztah, 'nevlastní bratr');
  assert.equal(uzel(p, 'Nevesta').znacky.nahoru.n, 2);
});

test('▲ u partnera příbuzného: předci se ukážou nad ním, výchozí osoba ani zbytek se nezmění', () => {
  let p = vychoziPohled(G, 'Petr');
  for (const k of ['s:Otec', 'd:Strejda', 'd:Bratranec']) p = prepni(G, p, k);
  const pred = videt(p), z = prepni(G, p, 'r:Nevesta');
  assert.equal(z.osoba, 'Petr');
  ma(z, ...pred, 'Tatik', 'Matkana');
  assert.equal(videt(z).size, pred.size + 2);
  assert.equal(uzel(z, 'Tatik').vztah, 'otec · Nevesta');
  assert.equal(uzel(z, 'Nevesta').znacky.nahoru.otevreno, true);
  const R = zkontroluj(z), karta = (id) => R.karty.find((k) => k.id === id);
  assert.equal(karta('Tatik').y, karta('Strejda').y); assert.ok(karta('Tatik').x < karta('Matkana').x);
  assert.deepEqual([...videt(prepni(G, z, 'r:Nevesta'))].sort(), [...pred].sort());
});

test('▲ u partnera dítěte a u další partnerky otce: otec zůstává vlevo, sourozenci jdou otevřít taky', () => {
  const g = graf([...RODINA, ['Syn', 'Snacha', 'Vnuk'], ['Svat', 'Svatka', 'Snacha', 'Svatovic'], ['Prasvat', 'Prasvatka', 'Svat'], ['Dru', 'Drua', 'Druha', 'Druhy']]);
  let p = vychoziPohled(g, 'Petr');
  for (const k of ['d:Syn', 's:Snacha', 'r:Svat', 'd:Otec', 's:Druha']) { p = prepni(g, p, k); assert.equal(p.osoba, 'Petr'); assert.ok(p.otevrene.includes(k), k); zkontroluj(p, g); }
  const R = zkontroluj(p, g), x = (id) => R.karty.find((k) => k.id === id).x;
  for (const [o, m] of [['Svat', 'Svatka'], ['Prasvat', 'Prasvatka'], ['Dru', 'Drua'], ['Otec', 'Matka']]) assert.ok(x(o) < x(m), `${o} vlevo od ${m}`);
  assert.ok(R.karty.some((k) => k.id === 'Svatovic') && R.karty.some((k) => k.id === 'Druhy'));
});

test('sbalení větve sbalí i všechno, co z ní vedlo', () => {
  let p = vychoziPohled(G, 'Petr');
  for (const k of ['s:Otec', 'd:Strejda', 'r:Deda']) p = prepni(G, p, k);
  p = prepni(G, p, 'r:Otec');
  nema(p, 'Deda', 'Strejda', 'Bratranec', 'Pradeda');
  assert.ok(!p.otevrene.some((k) => /Deda|Strejda|s:Otec/.test(k)));
  ma(prepni(G, p, 'r:Otec'), 'Deda', 'Baba'); nema(prepni(G, p, 'r:Otec'), 'Strejda');
});

test('rodina babiččina bratra mezi rodiči ničím neprochází', () => {
  let p = vychoziPohled(G, 'Petr');
  for (const k of ['r:Baba', 's:Baba', 'd:Babin', 'd:Babinec', 's:Deda', 's:Matka']) { p = prepni(G, p, k); zkontroluj(p); }
  ma(p, 'Babinec', 'Babinek', 'Prastryc', 'Ujec');
});

test('chybějící rodič je prázdné místo, ne vymyšlená osoba', () => {
  let p = prepni(G, vychoziPohled(G, 'Petr'), 'r:Dedek');
  const R = zkontroluj(p);
  assert.deepEqual(R.karty.filter((k) => !k.id).map((k) => k.role), ['otec']);
  ma(p, 'Samota');
});

test('sňatek příbuzných: člověk je nakreslený jednou, podruhé jen odkaz', () => {
  const g = graf([['Otec', 'Matka', 'Petr'], ['Deda', 'Baba', 'Otec', 'Teta'], ['Dedek', 'Teta', 'Matka']]);
  let p = vychoziPohled(g, 'Petr');
  for (const k of ['s:Otec', 'r:Teta']) { p = prepni(g, p, k); zkontroluj(p, g); }
  const kolik = []; projdiVse(sestavRodokmen(g, p).kmen, (u) => { if (u.id === 'Teta') kolik.push(u.odkaz); });
  assert.equal(kolik.filter((x) => !x).length, 1);
});

test('každá osoba i každá otevřená větev drží pohromadě (náhodné klikání)', () => {
  let seed = 7; const rnd = (n) => (seed = (seed * 48271) % 2147483647) % n;
  for (const id of Object.keys(G.osoby)) {
    let p = vychoziPohled(G, id);
    for (let i = 0; i < 25; i++) {
      const z = []; projdiVse(sestavRodokmen(G, p).kmen, (u) => z.push(...Object.values(u.znacky)));
      zkontroluj(p); if (!z.length) break;
      p = prepni(G, p, z[rnd(z.length)].klic);
      assert.ok(videt(p).has(id));
    }
  }
});

test('názvy vztahů', () => {
  const v = (id, a, b) => vztahPribuzneho(G, id, a, b);
  assert.deepEqual([v('Deda', 2), v('Prababa', 3), v('Tetka', 1, 0), v('Prastryc', 2, 0), v('Sestrena', 1, 1), v('Syn', 0, 1), v('Dcera', 0, 2)],
    ['dědeček', 'prababička', 'teta', 'prastrýc', 'sestřenice', 'synovec', 'praneteř']);
});
