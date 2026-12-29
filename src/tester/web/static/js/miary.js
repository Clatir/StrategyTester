// One name, one description and one way of writing for every measure, used by all the screens.
import { el } from './dom.js';
import { liczba, r, procent, przedzial, odmien, BRAK } from './format.js';

const ZNAKI = { 'Brak przewagi': 'brak', 'Obiecująca': 'dobry', 'Potwierdzona w sejfie': 'dobry' };
export const znak = (w) => el('span', { class: `znak ${ZNAKI[w] || ''}`, 'aria-hidden': 'true' });
export const WERDYKTY = ['Obiecująca', 'Potwierdzona w sejfie', 'Brak przewagi', 'Za mało danych'];
export const opisDanych = (d) => (d === 'syntetyczne' ? 'sztuczne ceny (tryb próbny)' : 'ceny z EODHD');

const PROG_HOLMA = 0.05;
const losowe = (s) => s.losowe?.lepsza_od ?? s.lepsza_od ?? null;
// down to one decimal, exactly as in the verdict, so that 94,96 never reads as 95
const wDol = (x) => { const d = Math.floor(x * 10 + 1e-9) / 10; return procent(d, d % 1 ? 1 : 0); };
const bezZnaku = (x, m) => `${liczba(x, m)}\u00a0R`;
const dni = (n) => `${liczba(n)} ${odmien(n, 'dzień', 'dni', 'dni')}`;

/** The entry price with a margin above the slippage: such a trade ends with a small plus, though nothing was won. */
const plusNaZerze = (s, w) => (s.okna || []).some((o) => o.n && s.warianty?.[o.wariant]?.definicja?.zarzadzanie?.na_zero?.zapas > (w?.koszty?.poslizg ?? 0));

/** `pokaz(s)`: value as text, `ile(s)`: number to sort by, `opis(s, w)`: what it means. */
export const MIARY = {
  transakcji: {
    nazwa: 'Transakcji', ile: (s) => s.n, pokaz: (s) => liczba(s.n),
    opis: () => 'Zamknięte transakcje z okresu testu.',
  },
  srednia: {
    nazwa: 'Średni wynik', ile: (s) => s.srednia, pokaz: (s) => r(s.srednia, 2, 0),
    opis: (s) => `Na jedną transakcję. Przedział 95%: ${przedzial(s.przedzial.od, s.przedzial.do)}. Tyle mógłby wyjść przy innym układzie tygodni.`,
  },
  przedzial: {
    nazwa: 'Przedział 95%', ile: (s) => s.przedzial?.od, pokaz: (s) => przedzial(s.przedzial.od, s.przedzial.do),
    opis: () => 'W tych granicach mógłby wyjść średni wynik przy innym układzie tygodni.',
  },
  suma: {
    nazwa: 'Suma', ile: (s) => s.suma, pokaz: (s) => r(s.suma, 1),
    opis: () => 'Wszystkie transakcje razem. 1 R to kwota ryzykowana w jednej transakcji (od wejścia do SL).',
  },
  obsuniecie: {
    nazwa: 'Największe obsunięcie', ile: (s) => (s.n ? -s.obsuniecie : null), pokaz: (s) => r(s.n ? -s.obsuniecie : null, 1),
    opis: (s) => `Największy spadek od szczytu w historii.${Number.isFinite(s.obsuniecie_mozliwe?.p95) ? ` Przy innej kolejności tygodni w 95 na 100 przypadków nie przekraczał ${bezZnaku(s.obsuniecie_mozliwe.p95, 1)}.` : ''}`,
  },
  stop: {
    nazwa: 'Kiedy przestać', ile: (s) => s.prog_przerwania, pokaz: (s) => (Number.isFinite(s.prog_przerwania) ? `spadek ponad ${bezZnaku(s.prog_przerwania, 1)}` : BRAK),
    opis: () => 'Tak duży spadek w ciągu roku, liczony od początku tego roku, zdarza się tej strategii raz na 20 lat. Po takim spadku sprawdź ją od nowa.',
  },
  // never shown without the mean: on its own it says nothing about profit
  trafnosc: {
    nazwa: 'Trafność', ile: (s) => s.trafne, pokaz: (s) => (s.n ? `${procent(s.trafne * 100)} przy średnio ${r(s.srednia, 2, 0)}` : BRAK),
    opis: (s, w) => `Jaka część transakcji skończyła się plusem. Bez średniego wyniku niewiele mówi.${plusNaZerze(s, w) ? ' Transakcje zamknięte na cenie wejścia z zapasem też liczą się tu jako plus.' : ''}`,
  },
  losowe: {
    nazwa: 'Lepsza od losowych', ile: losowe, pokaz: (s) => (losowe(s) === null ? BRAK : `od ${wDol(losowe(s))}`),
    opis: (s, w) => `${w?.ile_losowych ? `Porównanie z ${liczba(w.ile_losowych)} ${odmien(w.ile_losowych, 'strategią', 'strategiami', 'strategiami')}, które wchodzą w przypadkowych chwilach${s.losowe ? ` (średnio ${r(s.losowe.srednia)} po kosztach)` : ''}.` : 'Porównanie ze strategiami, które wchodzą w przypadkowych chwilach.'} Potrzeba 95%.`,
  },
  drozej: {
    nazwa: 'Przy kosztach × 1,5', ile: (s) => s.koszty?.razy_1_5, pokaz: (s) => r(s.koszty?.razy_1_5, 2, 0),
    opis: () => 'Średni wynik, gdy spread, poślizg i swap są większe o połowę. Do werdyktu musi zostać powyżej zera.',
  },
  straty: {
    nazwa: 'Najdłuższa seria strat', ile: (s) => s.serie?.straty, pokaz: (s) => (s.serie && s.n ? liczba(s.serie.straty) : BRAK),
    opis: () => 'Tyle stratnych transakcji z rzędu.',
  },
  tempo: {
    nazwa: 'Transakcji na miesiąc', ile: (s) => s.serie?.na_miesiac, pokaz: (s) => (s.serie && s.n ? liczba(s.serie.na_miesiac, 1) : BRAK),
    opis: () => 'Średnio, ze wszystkich wybranych par razem.',
  },
  naraz: {
    nazwa: 'Najwięcej pozycji naraz', ile: (s) => s.serie?.naraz, pokaz: (s) => (Number.isFinite(s.serie?.naraz) && s.n ? liczba(s.serie.naraz) : BRAK),
    opis: () => 'Tyle pozycji było otwartych jednocześnie, licząc wszystkie pary.',
  },
  czekanie: {
    nazwa: 'Najdłużej bez nowego szczytu', ile: (s) => s.serie?.bez_szczytu_dni, pokaz: (s) => (Number.isFinite(s.serie?.bez_szczytu_dni) && s.n ? dni(s.serie.bez_szczytu_dni) : BRAK),
    opis: () => 'Tyle dni krzywa nie wyszła ponad swój poprzedni szczyt.',
  },
  holm: {
    nazwa: 'p po poprawce Holma', ile: (s) => s.p_holm, pokaz: (s) => (s.n ? procentP(s.p_holm) : BRAK),
    opis: (s, w) => `Jak łatwo o taki wynik bez żadnej przewagi${w?.rodzina ? `, gdy badano ${liczba(w.rodzina)} ${odmien(w.rodzina, 'strategię', 'strategie', 'strategii')}` : ''}. Im mniej, tym lepiej; próg to 0,05.`,
  },
  dsr: {
    nazwa: 'DSR (Deflated Sharpe Ratio)', ile: (s) => s.dsr, pokaz: (s) => liczba(s.dsr, 2),
    opis: () => 'Od 0 do 1. Uwzględnia liczbę prób: im bliżej 1, tym mniej to wygląda na szczęśliwy traf.',
  },
  prob: {
    nazwa: 'Prób w liczniku', ile: (s, w) => w?.proby, pokaz: (s, w) => liczba(w?.proby),
    opis: () => 'Ile prób było w liczniku w chwili testu.',
  },
};

function procentP(p) {
  let m = 3;
  while (m < 6 && Number.isFinite(p) && (Number(p.toFixed(m)) > PROG_HOLMA) !== (p > PROG_HOLMA)) m++;
  return liczba(p, m);
}

export function miara(nazwa, wartosc, objasnienie, klasa) {
  return el('div', { class: klasa }, el('dt', {}, nazwa), el('dd', {}, el('span', { class: 'wartosc' }, wartosc), el('span', { class: 'objasnienie' }, objasnienie)));
}

export const zMiary = (m, s, w, klasa) => miara(m.nazwa, m.pokaz(s, w), m.opis(s, w), klasa);
