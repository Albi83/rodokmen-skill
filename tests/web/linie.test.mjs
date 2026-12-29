// Testy zvýraznění přímé linie (Rozrod i Rodokmen) na vymyšlených osobách:  node --test tests/web/linie.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
const lib = new URL('../../skills/rodokmen/template/web/src/lib/', import.meta.url);
const { primaLinie, zvyrazneni, rozdel, obarviSpojnice } = await import(new URL('linie.js', lib));
const { sestavRozrod } = await import(new URL('rozrod.js', lib));
const { rozloz } = await import(new URL('rozrod-rozlozeni.js', lib));
const { sestavRodokmen, vychoziPohled } = await import(new URL('rodokmen.js', lib));
const { rozlozRodokmen } = await import(new URL('rodokmen-rozlozeni.js', lib));

function graf(rodiny) {   // [otec, matka, ...děti]; žena = jméno na „a“
  const osoby = {}, svazky = {}, vlastni = {}, puvod = {};
  rodiny.forEach(([a, b, ...deti], i) => {
    for (const x of [a, b, ...deti]) if (x) osoby[x] ??= { id: x, n: `${x} Test`, sx: /a$/.test(x) ? 'F' : 'M', y: '' };
    svazky[`s${i}`] = { id: `s${i}`, a: a || null, b: b || null, typ: 'manzelstvi', stav: null, deti: deti.map((d) => ({ id: d, nejiste: false })) };
    for (const x of [a, b]) if (x) (vlastni[x] ??= []).push(`s${i}`);
    for (const d of deti) puvod[d] = `s${i}`;
  });
  return { osoby, svazky, vlastni, puvod };
}
const G = graf([['Prastar', 'Prababa', 'Starec', 'Strejc'], ['Starec', 'Baba', 'Teta', 'Otec', 'Stryk'], ['Starec', 'Druha', 'Polobratr'], ['Otec', 'Matka', 'Cil', 'Sestra'], ['Stryk', 'Zena', 'Bratranec']]);
const s = (x) => [...x].sort();

test('linie vede jen přes přímé potomky k referenční osobě', () => {
  assert.deepEqual(s(primaLinie(G, 'Prastar', 'Cil')), ['Cil', 'Otec', 'Starec']);
  assert.deepEqual(s(primaLinie(G, 'Baba', 'Cil')), ['Cil', 'Otec']);
  assert.deepEqual(s(primaLinie(G, 'Prastar', 'Bratranec')), ['Bratranec', 'Starec', 'Stryk'], 'řídí se zadaným ID');
});
test('bez linie: referenční osoba sama, příbuzný mimo linii, partner a neznámé ID', () => {
  for (const [o, r] of [['Cil', 'Cil'], ['Stryk', 'Cil'], ['Druha', 'Cil'], ['Bratranec', 'Cil'], ['Starec', 'nikdo']]) assert.equal(primaLinie(G, o, r).size, 0, o);
});
test('Rozrod zvýrazní jen linii dolů, Rodokmen i předky', () => {
  assert.deepEqual(s(zvyrazneni(G, 'Starec', 'Cil').lide), ['Cil', 'Otec']);
  assert.deepEqual(s(zvyrazneni(G, 'Starec', 'Cil', true).lide), ['Cil', 'Otec', 'Prababa', 'Prastar']);
  assert.deepEqual(s(zvyrazneni(G, 'Stryk', 'Cil', true).lide), ['Baba', 'Prababa', 'Prastar', 'Starec']);
});
test('sňatek příbuzných: zvýrazní se obě cesty', () => {
  const g = graf([['A', 'Ba', 'C', 'Da'], ['C', 'Xa', 'E'], ['Y', 'Da', 'Fa'], ['E', 'Fa', 'Cil']]);
  assert.deepEqual(s(primaLinie(g, 'A', 'Cil')), ['C', 'Cil', 'Da', 'E', 'Fa']);
});
test('rozdělení čáry v bodě', () => {
  assert.deepEqual(rozdel([[0, 0], [10, 0]], [4, 0]), [[[0, 0], [4, 0]], [[4, 0], [10, 0]]]);
  assert.deepEqual(rozdel([[0, 0], [10, 0]], [10, 0]), [[[0, 0], [10, 0]], null]);
});

for (const [jmeno, vyrob, predky] of [
  ['Rozrod', (o) => rozloz(sestavRozrod(G, o)), false],
  ['Rodokmen', (o) => { const p = vychoziPohled(G, o); return rozlozRodokmen(sestavRodokmen(G, { ...p, otevrene: [...p.otevrene, ...Object.keys(G.osoby).map((x) => `d:${x}`)] })); }, true]])
  test(`${jmeno}: spojnice linie jsou souvislé, partner zůstane neutrální a délka čar se nezmění`, () => {
    const delka = (sp) => sp.reduce((n, x) => n + x.body.slice(1).reduce((m, [a, b], i) => m + Math.abs(a - x.body[i][0]) + Math.abs(b - x.body[i][1]), 0), 0);
    const R = vyrob('Starec'), Z = zvyrazneni(G, 'Starec', 'Cil', predky), sp = obarviSpojnice(R, G, Z), { w, h } = R.rozmery;
    assert.ok(Math.abs(delka(sp) - delka(R.spojnice)) < .01);
    const zlate = sp.filter((x) => x.linie), dolu = zlate.filter((x) => Z.dolu.has(x.svazek));
    assert.deepEqual(s(dolu.filter((x) => x.druh === 'dite').map((x) => x.dite)), ['Cil', 'Otec']);
    assert.equal(dolu.filter((x) => x.druh === 'svazek').length, 2);
    const dotyk = (x, id) => { const k = R.karty.find((q) => q.id === id); return [x.body[0], x.body.at(-1)].some(([a, b]) => a >= k.x && a <= k.x + w && b >= k.y && b <= k.y + h); };
    for (const id of ['Baba', 'Matka', 'Druha']) assert.ok(!zlate.some((x) => dotyk(x, id)), id);
    const zlom = sp.findIndex((x) => x.linie);
    assert.ok(sp.slice(zlom).every((x) => x.linie), 'zvýrazněné jsou nakonec');
    assert.equal(zlate.some((x) => x.dite === 'Starec'), predky);
  });
