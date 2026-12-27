// Searching and grouping for lists that no longer fit on one screen.
const bezOgonkow = (t) => String(t).toLowerCase().replace(/ł/g, 'l').normalize('NFD').replace(/[\u0300-\u036f]/g, '');

/** Every word of the question has to be somewhere in the texts; Polish letters may be left out. */
export function pasuje(szukane, ...teksty) {
  const calosc = bezOgonkow(teksty.join(' '));
  return bezOgonkow(szukane).split(/\s+/).every((s) => calosc.includes(s));
}

/** Strategies by the school of their signal, in the order of the block catalogue. */
export function wedlugNurtu(strategie, klocki) {
  const nurty = [...new Set(klocki.map((k) => k.nurt))];
  const nurt = new Map(klocki.map((k) => [k.id, k.nurt]));
  const grupy = new Map(nurty.map((n) => [n, []]));
  for (const s of strategie) {
    const n = nurt.get(s.definicja.sygnal.klocek) || 'Inne';
    if (!grupy.has(n)) grupy.set(n, []);
    grupy.get(n).push(s);
  }
  const poNazwie = (a, b) => a.definicja.nazwa.localeCompare(b.definicja.nazwa, 'pl', { numeric: true }); // 7.6 before 7.10
  return [...grupy].filter(([, x]) => x.length).map(([n, x]) => [n, x.sort(poNazwie)]);
}
