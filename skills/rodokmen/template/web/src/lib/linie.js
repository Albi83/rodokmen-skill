// Zvýraznění přímé linie, společné pro Rozrod i Rodokmen. Bez DOM – testy tests/web/linie.test.mjs.
// Referenční osoba = výchozí osoba celého webu (site.root), nezávisle na tom, kdo je ve stromu právě vybraný.
import { primiPredci } from './rodokmen.js';

/** Potomci vybrané osoby na cestě k referenční osobě včetně ní (bez vybrané). Není-li vybraná její předek, je prázdná. */
export function primaLinie(graf, vybrana, referencni) {
  if (!graf.osoby[referencni] || vybrana === referencni) return new Set();
  const nad = primiPredci(graf, referencni);
  if (!nad.has(vybrana)) return new Set();
  return new Set([referencni, ...nad].filter((x) => x !== vybrana && primiPredci(graf, x).has(vybrana)));
}

/** Koho a které svazky zvýraznit. S `predky` i všechny předky vybrané osoby (Rodokmen), bez nich jen linii dolů (Rozrod). */
export function zvyrazneni(graf, vybrana, referencni, predky = false) {
  const potomci = primaLinie(graf, vybrana, referencni), predci = predky ? primiPredci(graf, vybrana) : new Set();
  const svazkyOd = (lide) => new Set([...lide].map((x) => graf.puvod[x]).filter(Boolean));
  const nahoru = predky ? svazkyOd([vybrana, ...predci]) : new Set(), dolu = svazkyOd(potomci);
  const lide = new Set([...predci, ...potomci]), naLinii = new Set([vybrana, ...lide]);
  return { lide, potomci, naLinii, nahoru, dolu, svazky: new Set([...nahoru, ...dolu]) };
}

/** Rozdělí lomenou čáru v bodě, který na ní leží: [před bodem, za bodem]; prázdný úsek = null. */
export function rozdel(body, [x, y]) {
  const mezi = (v, a, b) => v >= Math.min(a, b) - .01 && v <= Math.max(a, b) + .01;
  for (let i = 1; i < body.length; i++) {
    const [[x1, y1], [x2, y2]] = [body[i - 1], body[i]];
    if (!mezi(x, x1, x2) || !mezi(y, y1, y2)) continue;
    const pred = [...body.slice(0, i), [x, y]], za = [[x, y], ...body.slice(i)];
    return [pred, za].map((u) => (u.some(([a, b]) => Math.abs(a - x) + Math.abs(b - y) > .01) ? u : null));
  }
  return [body, null];
}

/** Doplní spojnicím `linie`. Svazek, ve kterém je na linii jen jeden z partnerů, se rozdělí v uzlu, takže partner zůstane neutrální.
 *  Zvýrazněné jdou nakonec, aby je neutrální čáry nepřekryly. */
export function obarviSpojnice(R, graf, Z) {
  const { w, h } = R.rozmery, out = [];
  const uKarty = ([x, y]) => R.karty.some((k) => Z.naLinii.has(k.id) && x >= k.x - .01 && x <= k.x + w + .01 && y >= k.y - .01 && y <= k.y + h + .01);
  for (const s of R.spojnice) {
    if (s.druh === 'dite') { out.push({ ...s, linie: Z.svazky.has(s.svazek) && Z.naLinii.has(s.dite) }); continue; }
    if (!Z.svazky.has(s.svazek) || Z.nahoru.has(s.svazek)) { out.push({ ...s, linie: Z.nahoru.has(s.svazek) }); continue; }
    const uzel = R.uzly.find((u) => u.svazek === s.svazek && rozdel(s.body, [u.x, u.y])[1]) ?? null;
    const [a, b] = uzel ? rozdel(s.body, [uzel.x, uzel.y]) : [s.body, null];
    if (a) out.push({ ...s, body: a, linie: uKarty(s.body[0]) });
    if (b) out.push({ ...s, body: b, linie: uKarty(s.body.at(-1)) });
  }
  return out.sort((a, b) => +a.linie - +b.linie);
}
