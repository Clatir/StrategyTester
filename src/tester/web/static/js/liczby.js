// A list of numbers typed by hand: „10 20 30”, „1,5; 2” or „10-50 co 10”.
import { naLiczbe, doPola } from './format.js';

export const NAJWIECEJ = 100; // on one list, the same limit as in the program
const LICZBA = String.raw`\d+(?:[.,]\d+)?`;
const ZAKRES = new RegExp(String.raw`(${LICZBA})\s*(?:-|–|—|do)\s*(${LICZBA})\s*co\s*(${LICZBA})`, 'gi');

/** A range that this field would take, to show how one is written. */
export function przyklad({ min, maks, krok }) {
  const co = krok * 10 ** Math.max(0, Math.floor(Math.log10((maks - min) / krok / 20)));
  // the program counts steps from the smallest value, and a range typed here has no negative numbers
  const od = min < 0 ? min + Math.ceil(-min / krok - 1e-9) * krok : min;
  const ile = Math.min(4, Math.floor((maks - od) / co + 1e-9));
  const [a, b, c] = [od, od + ile * co, co].map((x) => doPola(Math.round(x * 1e6) / 1e6));
  return `np. ${a}-${b} co ${c}`;
}

/** `{ liczby, zle }`: sorted without repeats, or a sentence about what is wrong. A comma inside a number is a decimal one. */
export function liczbyZTekstu(tekst) {
  const w = [];
  let zle = '';
  const reszta = String(tekst).replace(ZAKRES, (_, ...x) => {
    const [od, do_, co] = x.slice(0, 3).map(naLiczbe);
    if (!(co > 0) || do_ < od) zle ||= 'Zakres zapisz od mniejszej liczby do większej, np. 10-50 co 10.';
    else if ((do_ - od) / co >= NAJWIECEJ) zle ||= `To za dużo wartości naraz, najwyżej ${NAJWIECEJ}. Zwiększ krok.`;
    // counted from the start every time, so that a small step does not add up its rounding
    else for (let i = 0; od + i * co <= do_ + co * 1e-6; i++) w.push(Math.round((od + i * co) * 1e6) / 1e6);
    return ' ';
  });
  for (const t of reszta.split(/[;\s]+|,(?=\s|$)/).filter(Boolean)) {
    const v = naLiczbe(t);
    if (Number.isNaN(v)) zle ||= `Nie rozumiem „${t}”. Oddziel liczby spacją, np. 10 20 30, albo podaj zakres: 10-50 co 10.`;
    else w.push(v);
  }
  const liczby = [...new Set(w)].sort((a, b) => a - b);
  if (!zle && liczby.length > NAJWIECEJ) zle = `To za dużo wartości naraz, najwyżej ${NAJWIECEJ}.`;
  return { liczby: zle ? [] : liczby, zle };
}
