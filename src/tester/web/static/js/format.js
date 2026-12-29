const zapisy = new Map();
function zapis(min, maks) {
  const k = `${min}-${maks}`;
  if (!zapisy.has(k)) {
    zapisy.set(k, new Intl.NumberFormat('pl-PL', { minimumFractionDigits: min, maximumFractionDigits: maks, useGrouping: 'always' }));
  }
  return zapisy.get(k);
}

export const BRAK = '–';
const jest = (x) => x !== null && x !== undefined && Number.isFinite(x);

export function liczba(x, miejsc = 0, maks = miejsc) {
  if (!jest(x)) return BRAK;
  const t = zapis(miejsc, maks).format(x);
  // a rounded zero must not keep its sign
  return /^-0([,]0*)?$/.test(t) ? t.slice(1) : t.replace('-', '−');
}

/** Decimal places at which rounding no longer moves the value onto or across the threshold. */
export function miejscaDo(x, miejsc, prog) {
  if (!jest(x) || prog === undefined) return miejsc;
  let m = miejsc;
  while (m < 6 && Math.sign(Number(x.toFixed(m)) - prog) !== Math.sign(x - prog)) m++;
  return m;
}

export function r(x, miejsc = 2, prog = undefined) {
  if (!jest(x)) return BRAK;
  const t = liczba(x, miejscaDo(x, miejsc, prog));
  return `${x > 0 && /[1-9]/.test(t) ? '+' : ''}${t}\u00a0R`;
}

export const procent = (x, miejsc = 0, prog = undefined) => (jest(x) ? `${liczba(x, miejscaDo(x, miejsc, prog))}%` : BRAK);
export const cena = (x, pip = 0.0001) => (jest(x) ? liczba(x, pip < 0.001 ? 5 : 3) : BRAK);

export function przedzial(od, do_) {
  return jest(od) && jest(do_) ? `od ${r(od, 2, 0)} do ${r(do_, 2, 0)}` : BRAK;
}

export function odmien(n, jeden, kilka, wiele) {
  if (n === 1) return jeden;
  return n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? kilka : wiele;
}
export const transakcji = (n) => `${liczba(n)} ${odmien(n, 'transakcja', 'transakcje', 'transakcji')}`;
export const prob = (n) => `${liczba(n)} ${odmien(n, 'próba', 'próby', 'prób')}`;
export const strategii = (n) => `${liczba(n)} ${odmien(n, 'strategia', 'strategie', 'strategii')}`;
export const kierunek = (k) => (k > 0 ? 'long' : 'short');
/** Without the basic version, which is always counted next to them. */
export const wariantow = (n) => (n ? `${liczba(n)} ${odmien(n, 'wariant', 'warianty', 'wariantów')}` : 'bez wariantów');

const strefa = (timeZone) => new Intl.DateTimeFormat('pl-PL', {
  timeZone, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});
const NY = strefa('America/New_York');
const PL = strefa('Europe/Warsaw');
const czesci = (t, s = NY) => Object.fromEntries(s.formatToParts(new Date(t * 1000)).map((x) => [x.type, x.value]));
export function czasNY(t) {
  if (!t) return BRAK;
  const c = czesci(t);
  return `${c.day}.${c.month}.${c.year} ${c.hour}:${c.minute}`;
}
/** The same moment in Poland; the date only when it is another day there. */
export function czasPL(t) {
  const [c, n] = [czesci(t, PL), czesci(t)];
  return `${c.day === n.day ? '' : `${c.day}.${c.month} `}${c.hour}:${c.minute}`;
}
/** Year, hour, minute of the day and weekday (Monday = 0) in New York. */
export function rozbijNY(t) {
  const c = czesci(t);
  return {
    rok: Number(c.year), godzina: Number(c.hour), minuta: Number(c.hour) * 60 + Number(c.minute),
    dzien: (Date.UTC(c.year, c.month - 1, c.day) / 86400000 + 3) % 7,
  };
}
/** Days of entry: code in the strategy file, name, number from `rozbijNY`. In the order of the market week. */
export const DNI_WEJSCIA = [['nd', 'Niedziela od 17:00', 6], ['pn', 'Poniedziałek', 0], ['wt', 'Wtorek', 1], ['sr', 'Środa', 2], ['cz', 'Czwartek', 3], ['pt', 'Piątek', 4]];
/** Number of the FX day: it starts at 17:00 in New York. */
export function dobaNY(t) {
  const c = czesci(t);
  return Math.floor((Date.UTC(c.year, c.month - 1, c.day, c.hour, c.minute) / 3600000 + 7) / 24);
}
export function dzienNY(t) {
  const c = czesci(t);
  return `${c.day}.${c.month}.${c.year}`;
}
export const dzien = (t) => new Date(t * 1000).toISOString().slice(0, 10).split('-').reverse().join('.');
// Borders of test windows are midnights: UTC for a chosen range, New York for calendar years.
export const dzienGranicy = (t) => (t % 86400 ? dzienNY(t) : dzien(t));
export const okres = (od, do_) => `${dzienGranicy(od)} – ${dzienGranicy(do_ - 1)}`;
export const dzienIso = (s) => s.split('-').reverse().join('.');
export const przesunDzien = (iso, o) => new Date(Date.parse(`${iso}T00:00:00Z`) + o * 86400000).toISOString().slice(0, 10);
/** „31.01.2015” or „2015-01-31” as 2015-01-31; null when it is not a day of the calendar. */
export function naDate(tekst) {
  const t = String(tekst).trim();
  const m = t.match(/^(\d{1,2})[.\-/ ](\d{1,2})[.\-/ ](\d{4})$/);
  const iso = m ? `${m[3]}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}` : t;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return null;
  const d = new Date(`${iso}T00:00:00Z`);
  return Number.isNaN(d.getTime()) || d.toISOString().slice(0, 10) !== iso ? null : iso;
}
export const chwila = (t) => (t ? new Date(t * 1000).toLocaleString('pl-PL', { dateStyle: 'short', timeStyle: 'short' }) : BRAK);

export function czas(sekundy) {
  const s = Math.max(0, Math.round(sekundy || 0));
  return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')} s`;
}

export function zostalo(sekundy) {
  if (!jest(sekundy)) return '';
  return sekundy < 60 ? 'zostało mniej niż minuta' : `zostało ok. ${liczba(Math.round(sekundy / 60))} min`;
}

/** An estimate in words, rounded so that it does not look like a measurement. */
export function dlugo(sekundy) {
  if (sekundy < 60) return 'mniej niż minuta';
  const m = Math.round(sekundy / 60);
  if (m < 88) return `ok. ${liczba(m < 20 ? m : Math.round(m / 5) * 5)} min`;
  const g = sekundy / 3600;
  return `ok. ${liczba(g < 10 ? Math.round(g * 2) / 2 : Math.round(g), 0, 1)} godz.`;
}

export function naLiczbe(tekst) {
  const t = String(tekst).trim().replace('−', '-').replace(',', '.').replace(/\s/g, '');
  return /^-?(\d+(\.\d*)?|\.\d+)$/.test(t) ? Number(t) : NaN;
}

export const doPola = (x) => (jest(x) ? String(Math.round(x * 1e4) / 1e4).replace('.', ',') : String(x ?? ''));
