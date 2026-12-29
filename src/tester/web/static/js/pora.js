// Names of sessions and hours cut to the hours of the strategy, so that a result never names a time without entries.
// The report has the same in `raport_badania._sesja`.
const DOBA = 1440;
const minuty = (x) => { const [g, m] = x.split(':').map(Number); return g * 60 + m; };
const zegar = (m) => [m / 60 % 24, m % 60].map((x) => String(Math.floor(x)).padStart(2, '0')).join(':');

/** Minutes in which the versions that played could enter. `null`: the whole day. */
export function poraWejscia({ okna, warianty }) {
  const godziny = [...new Set(okna.filter((o) => o.n).map((o) => o.wariant))].map((v) => warianty[v]?.definicja.godziny);
  if (!godziny.length || godziny.some((g) => !g?.length)) return null;
  const wolno = new Array(DOBA).fill(false);
  for (const [od, do_] of godziny.flat()) {
    for (let m = minuty(od); m !== minuty(do_); m = (m + 1) % DOBA) wolno[m] = true;
  }
  return wolno;
}

/** What is left of the time from hour `od` to hour `do_`: „02:15–03:00”. Empty when all of it or none. */
function czesc(wolno, od, do_) {
  const ile = ((do_ - od + 24) % 24) * 60;
  const kawalki = [];
  let start = null;
  for (let i = 0; i <= ile; i++) {
    const tak = i < ile && wolno[(od * 60 + i) % DOBA];
    if (tak && start === null) start = i;
    if (!tak && start !== null) {
      if (i - start === ile) return '';
      kawalki.push(`${zegar(od * 60 + start)}–${zegar(od * 60 + i)}`);
      start = null;
    }
  }
  return kawalki.join(' i ');
}

export function nazwaSesji(nazwa, wolno) {
  const m = wolno && String(nazwa).match(/^(.*) \((\d+)–(\d+)\)$/);
  const zostaje = m && czesc(wolno, Number(m[2]), Number(m[3]));
  return zostaje ? `${m[1]} (${zostaje})` : String(nazwa);
}

export const nazwaGodziny = (h, wolno) => (wolno && czesc(wolno, h, h + 1)) || `${String(h).padStart(2, '0')}:00`;
