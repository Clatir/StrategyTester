import { pobierz } from '../api.js';
import { el, pole, wymien, dialog, laduje, raz, ogloś } from '../dom.js';
import { liczba, r, cena, czasNY, rozbijNY, transakcji, kierunek } from '../format.js';
import { wspomnij, zapamietaj } from '../pamiec.js';
import { nazwaGodziny, nazwaSesji } from '../pora.js';
import { ramkaBledu } from '../bledy.js';
import { wykresTransakcji, jakoPng, KROKI } from '../swiece.js';

const WIERSZ = 30;
const INTERWALY = Object.keys(KROKI);
const NAJWIECEJ = 2000; // candles before the entry that the program sends at once
const NAJMNIEJ = 30; // fewer than this before the entry say nothing about where the price came from
const pipDla = (p) => (p.endsWith('JPY') ? 0.01 : 0.0001);
const DNI = ['poniedziałek', 'wtorek', 'środa', 'czwartek', 'piątek', 'sobota', 'niedziela'];

const KOLUMNY = [
  ['nr', 'Nr', (t, i) => i + 1, (t, i) => liczba(i + 1), true],
  ['para', 'Para', (t, i) => t.para[i], (t, i) => t.para[i]],
  ['kier', 'Kierunek', (t, i) => t.kier[i], (t, i) => kierunek(t.kier[i])],
  ['wejscie_t', 'Wejście (NY)', (t, i) => t.wejscie_t[i], (t, i) => czasNY(t.wejscie_t[i])],
  ['wyjscie_t', 'Wyjście (NY)', (t, i) => t.wyjscie_t[i], (t, i) => czasNY(t.wyjscie_t[i])],
  ['wejscie', 'Cena wejścia', (t, i) => t.wejscie[i], (t, i) => cena(t.wejscie[i], pipDla(t.para[i])), true],
  ['sl', 'SL', (t, i) => t.sl[i], (t, i) => cena(t.sl[i], pipDla(t.para[i])), true],
  ['wyjscie', 'Cena wyjścia', (t, i) => t.wyjscie[i], (t, i) => cena(t.wyjscie[i], pipDla(t.para[i])), true],
  ['powod', 'Powód wyjścia', (t, i) => t.powod[i], (t, i) => t.powod[i]],
  ['r', 'Wynik', (t, i) => t.r[i], (t, i) => r(t.r[i]), true],
];

/** Name of every way of dividing the trades, in the order of the screen. */
export const PODZIALY = {
  rok: 'Rok', para: 'Para', kierunek: 'Kierunek', dzien: 'Dzień tygodnia', sesja: 'Sesja (NY)', godzina: 'Godzina wejścia (NY)', powod: 'Powód wyjścia', sl_spready: 'SL w spreadach',
};

/** How the screen calls a group. `pora`: from `poraWejscia`. */
export const nazwaGrupy = (k, v, pora) => (k === 'godzina' ? nazwaGodziny(v, pora) : k === 'sesja' ? nazwaSesji(v, pora) : String(v));

// „Londyn (3–8)” and „5–10 spreadów” say themselves what they hold, so the borders live in one place.
function zPrzedzialow(grupy, dobierz) {
  const g = grupy.map((x) => ({ nazwa: x.grupa, granice: dobierz(String(x.grupa)) }));
  return g.some((x) => !x.granice) ? null : (v) => g.find(({ granice: [a, b] }) => (a <= b ? v >= a && v < b : v >= a || v < b))?.nazwa;
}
const godzinySesji = (t) => { const m = t.match(/\((\d+)–(\d+)\)/); return m && [Number(m[1]), Number(m[2])]; };
function ileSpreadow(t) {
  let m = t.match(/^(\d+)–(\d+)/);
  if (m) return [Number(m[1]), Number(m[2])];
  m = t.match(/^do (\d+)/);
  if (m) return [0, Number(m[1])];
  m = t.match(/^ponad (\d+)/);
  return m && [Number(m[1]), Infinity];
}

/**
 * For every way of dividing: the group of each trade. A division whose groups do not come out with the
 * same number of trades as in the result is left out, so a click never shows a different set.
 */
export function przypisz(t, podzial) {
  const chwile = (t.wejscie_t || []).map(rozbijNY);
  const sesja = zPrzedzialow(podzial.sesja || [], godzinySesji);
  const spready = zPrzedzialow(podzial.sl_spready || [], ileSpreadow);
  const w = {
    rok: chwile.map((c) => c.rok), para: t.para, kierunek: t.kier?.map(kierunek), dzien: chwile.map((c) => DNI[c.dzien]),
    sesja: sesja && chwile.map((c) => sesja(c.godzina)), godzina: chwile.map((c) => c.godzina), powod: t.powod,
    sl_spready: spready && t.koszt_spread?.map((k) => spready(k > 0 ? 1 / k : Infinity)),
  };
  const zgodne = {};
  for (const [nazwa, grupy] of Object.entries(podzial)) {
    const v = w[nazwa];
    if (v && grupy.every((g) => v.reduce((a, x) => a + (x === g.grupa), 0) === g.n)) zgodne[nazwa] = v;
  }
  return zgodne;
}

const BEZ_FILTRA = () => ({ wynik: '' });
// „Strata” means the same as in the longest losing streak: below zero, not without a profit.
export const NAZWY_WYNIKU = { zysk: 'zysk', strata: 'strata', zero: 'zero (0 R)' };
const WYNIKI = { zysk: (r) => r > 0, strata: (r) => r < 0, zero: (r) => r === 0 };

/**
 * The list of trades. `naFiltr(filtr)` is called after each change; `ustaw(podzial, grupa)` of the returned
 * object shows only the trades of one group.
 */
export function listaTransakcji(t, { adres, klucz, podzial, pora, zasady, naFiltr, bezWejsc }) {
  const n = t.r?.length || 0;
  if (!n) return { wezel: el('p', { class: 'pusto', id: 'bez-transakcji' }, bezWejsc || 'Strategia nie zawarła żadnej transakcji w tym zakresie. Sprawdź w „Okna testu i warianty”, na którym etapie odpadły sygnały, albo poluzuj warunki i przetestuj ponownie.') };
  const grupy = przypisz(t, podzial);
  const pamietany = wspomnij('filtr_transakcji');
  let filtr = pamietany?.klucz === klucz ? { ...BEZ_FILTRA(), ...pamietany.filtr } : BEZ_FILTRA();
  for (const k of Object.keys(filtr)) if (k !== 'wynik' && !grupy[k]) delete filtr[k];
  let sortuj = { po: 'nr', rosnaco: true };
  let widoczne = [];
  let aktywny = 0;

  const ramka = el('div', { class: 'wirtualna', tabindex: -1 });
  const cialo = el('tbody', {});
  const glowa = el('tr', { 'aria-rowindex': 1 });
  const tabela = el('table', { 'aria-label': 'Lista transakcji' }, el('thead', {}, glowa), cialo);
  ramka.append(tabela);
  const ile = el('span', { id: 'ile-transakcji', role: 'status' });
  const wyczysc = el('button', { type: 'button', class: 'maly', id: 'wyczysc-filtry', onclick: () => { ustawFiltr(BEZ_FILTRA()); wybory.values().next().value?.focus(); } }, 'Wyczyść filtry');

  const aktywne = () => Object.entries(filtr).filter(([, v]) => v !== '' && v !== null && v !== undefined);
  const pasuje = (i) => aktywne().every(([k, v]) => (k === 'wynik' ? WYNIKI[v](t.r[i]) : grupy[k][i] === v));

  function przelicz() {
    const [, , wartosc] = KOLUMNY.find((k) => k[0] === sortuj.po);
    widoczne = [...Array(n).keys()].filter(pasuje);
    const z = sortuj.rosnaco ? 1 : -1;
    widoczne.sort((a, b) => {
      const x = wartosc(t, a), y = wartosc(t, b);
      return (x < y ? -1 : x > y ? 1 : a - b) * z;
    });
    const razem = (f) => widoczne.reduce((s, i) => s + f(i), 0);
    const suma = razem((i) => t.r[i]);
    const koszt = razem((i) => t.koszt_spread[i] + t.koszt_poslizg[i] + t.koszt_swap[i]);
    const m = widoczne.length;
    ile.textContent = !m ? 'Żadna transakcja nie pasuje do filtrów.'
      : `${m === n ? transakcji(n) : `${liczba(m)} z ${liczba(n)} transakcji`}, średnio ${r(suma / m, 2, 0)}, razem ${r(suma, 1)}, koszt średnio ${liczba(koszt / m, 2)} R`;
    wyczysc.hidden = !aktywne().length;
    tabela.setAttribute('aria-rowcount', m + 1);
    wymien(glowa, KOLUMNY.map(([k, nazwa, , , liczbowa]) => el('th', { scope: 'col', class: liczbowa ? 'l' : null, 'aria-sort': sortuj.po === k ? (sortuj.rosnaco ? 'ascending' : 'descending') : null },
      el('button', { type: 'button', 'data-sort': k, onclick: () => { sortuj = { po: k, rosnaco: sortuj.po === k ? !sortuj.rosnaco : true }; ramka.scrollTop = 0; przelicz(); glowa.querySelector(`[data-sort="${k}"]`).focus(); } },
        `${nazwa}${sortuj.po === k ? (sortuj.rosnaco ? ' ▲' : ' ▼') : ''}`))));
    rysuj();
  }

  // Only the rows in view exist: thousands of trades stay quick.
  function rysuj() {
    const od = Math.max(0, Math.floor(ramka.scrollTop / WIERSZ) - 8);
    const do_ = Math.min(widoczne.length, od + 40);
    const odstep = (h) => el('tr', { class: 'odstep', 'aria-hidden': 'true', style: `height:${h}px` }, el('td', { colspan: KOLUMNY.length }));
    const fokus = document.activeElement?.closest?.('[data-poz]')?.dataset.poz;
    wymien(cialo, od ? odstep(od * WIERSZ) : null,
      widoczne.slice(od, do_).map((i, j) => el('tr', { 'data-poz': od + j, 'aria-rowindex': od + j + 2, onclick: () => otworz(od + j) },
        KOLUMNY.map(([k, , , tekst, liczbowa]) => el('td', { class: liczbowa ? 'l' : null },
          k === 'nr' ? el('button', { type: 'button', 'aria-label': `Pokaż wykres transakcji ${i + 1}`, tabindex: 0 }, tekst(t, i)) : tekst(t, i))))),
      do_ < widoczne.length ? odstep((widoczne.length - do_) * WIERSZ) : null);
    if (fokus !== undefined) cialo.querySelector(`[data-poz="${fokus}"] button`)?.focus({ preventScroll: true });
  }
  ramka.addEventListener('scroll', () => requestAnimationFrame(rysuj), { passive: true });
  ramka.addEventListener('keydown', (e) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const w = e.target.closest('[data-poz]');
    if (!w) return;
    e.preventDefault();
    const nast = Math.max(0, Math.min(widoczne.length - 1, Number(w.dataset.poz) + (e.key === 'ArrowDown' ? 1 : -1)));
    cialo.querySelector(`[data-poz="${nast}"] button`)?.focus();
  });

  function otworz(poz) {
    aktywny = poz;
    let interwal = wspomnij('wykres_interwal') || '';
    let tlo = Boolean(wspomnij('wykres_tlo'));
    let pytanie = 0;
    let wykres = null;
    let widok = {};
    let pierwszy = {}; // the view that „Cała transakcja” goes back to
    let dane = null;
    let koniecHistorii = false;
    let dociaga = false;
    const obraz = el('div', { class: 'miejsce-wykresu' });
    const tytul = el('p', { class: 'maly', 'aria-live': 'polite' });
    const blad = el('p', { class: 'blad', role: 'alert' });
    const poprz = el('button', { type: 'button', id: 'poprzednia', onclick: () => idz(-1) }, '← Poprzednia');
    const nast = el('button', { type: 'button', id: 'nastepna', onclick: () => idz(1) }, 'Następna →');
    const wybor = el('select', { id: 'interwal-wykresu', value: interwal, onchange: (e) => { interwal = e.target.value; zapamietaj('wykres_interwal', interwal); widok = {}; wczytaj(); } },
      el('option', { value: '' }, 'jak sygnał'), INTERWALY.map((x) => el('option', { value: x }, x)));
    const cala = el('button', { type: 'button', class: 'maly', id: 'wykres-cala', onclick: () => calaTransakcja() }, 'Cała transakcja');
    const kopia = el('button', { type: 'button', class: 'maly', id: 'kopiuj-wykres', onclick: raz(kopiujObraz) }, 'Kopiuj obraz');
    const ikona = (znak, nazwa, f, id) => el('button', { type: 'button', class: 'maly', id, 'aria-label': nazwa, title: nazwa, onclick: f }, znak);
    const zPora = t.wariant.some((_, i) => zasady(i).godziny?.length || zasady(i).dni?.length);
    const d = dialog({
      tytul: 'Wykres transakcji', klasa: 'szerokie',
      tresc: [el('div', { class: 'dialog-gora' }, tytul, el('div', { class: 'rzad' }, pole('Interwał świec', wybor), el('div', { class: 'przyciski' }, poprz, nast,
        el('button', { type: 'button', autofocus: true, onclick: () => d.close() }, 'Zamknij')))),
      el('div', { class: 'przyciski narzedzia' },
        ikona('◂', 'Starsze świece', () => wykres?.przesun?.(-wykres.ileWidac() / 3), 'wykres-starsze'), ikona('▸', 'Nowsze świece', () => wykres?.przesun?.(wykres.ileWidac() / 3), 'wykres-nowsze'),
        ikona('+', 'Przybliż', () => wykres?.przybliz?.(1 / 1.4), 'wykres-blizej'), ikona('−', 'Oddal', () => wykres?.przybliz?.(1.4), 'wykres-dalej'), cala, kopia,
        el('label', { class: 'wybor' }, el('input', { type: 'checkbox', id: 'wykres-tlo', checked: tlo, onchange: (e) => { tlo = e.target.checked; zapamietaj('wykres_tlo', tlo); pokaz(); } }),
          el('span', {}, zPora ? 'Pora wejścia i zakres poprzedniego dnia' : 'Zakres poprzedniego dnia')),
        el('span', { class: 'maly cichy' }, 'Kółko myszy przybliża, przeciąganie przewija. Klawisze: ← → transakcja, Shift + ← → przewijanie, + − 0.')),
      blad, obraz],
    });
    d.addEventListener('keydown', (e) => {
      if (e.target.tagName === 'SELECT' || e.ctrlKey || e.altKey || e.metaKey) return;
      const strzalka = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
      if (strzalka && e.shiftKey) wykres?.przesun?.((strzalka * wykres.ileWidac()) / 5);
      else if (strzalka) idz(strzalka);
      else if (e.key === '+' || e.key === '=') wykres?.przybliz?.(1 / 1.4);
      else if (e.key === '-') wykres?.przybliz?.(1.4);
      else if (e.key === '0') calaTransakcja();
      else return;
      e.preventDefault();
    });
    d.addEventListener('close', () => {
      pytanie++;
      ramka.scrollTop = Math.max(0, (aktywny - 5) * WIERSZ);
      rysuj();
      cialo.querySelector(`[data-poz="${aktywny}"] button`)?.focus({ preventScroll: true });
    });
    const opisTransakcji = (i) => `Transakcja ${liczba(i + 1)}: ${t.para[i]} ${kierunek(t.kier[i])}, ${r(t.r[i])}`;

    function idz(o) {
      const x = aktywny + o;
      if (x < 0 || x >= widoczne.length) return;
      aktywny = x;
      widok = {};
      wczytaj();
    }
    function calaTransakcja() {
      if (!dane) return;
      widok = { ...pierwszy };
      pokaz();
    }
    function pokaz() {
      if (!dane) return;
      const i = widoczne[aktywny]; // each version of the strategy can have its own hours
      wykres = wykresTransakcji(dane, { wysokosc: Math.max(240, Math.round(window.innerHeight * 0.5)), widok, tlo, godziny: zasady(i).godziny, dni: zasady(i).dni, dociagnij });
      wymien(obraz, wykres.wezel);
      obraz.dataset.transakcja = widoczne[aktywny];
      obraz.dataset.swiec = dane.swiece.t.length;
      kopia.disabled = !wykres.obrazek;
    }
    const przedWejsciem = (x) => x.swiece.t.filter((c) => c <= x.transakcja.wejscie_t).length;
    const adresWykresu = (i, przed) => {
      const q = new URLSearchParams();
      if (interwal) q.set('interwal', interwal);
      if (przed) { q.set('przed', przed); q.set('po', Math.max(25, dane.swiece.t.filter((x) => x > dane.transakcja.wyjscie_t).length)); }
      return `${adres}/transakcje/${i}/wykres${q.size ? `?${q}` : ''}`;
    };
    async function wczytaj() {
      const moje = ++pytanie;
      const i = widoczne[aktywny];
      poprz.disabled = aktywny === 0;
      nast.disabled = aktywny === widoczne.length - 1;
      blad.textContent = '';
      koniecHistorii = false;
      wymien(tytul, el('strong', {}, opisTransakcji(i)), ` (${liczba(aktywny + 1)} z ${liczba(widoczne.length)} na liście). Wejście ${czasNY(t.wejscie_t[i])}, wyjście ${czasNY(t.wyjscie_t[i])} NY, powód: ${t.powod[i]}.`,
        t.czesc_t?.[i] ? ` Część pozycji zamknięta wcześniej: ${czasNY(t.czesc_t[i])} NY, cena ${cena(t.czesc[i], pipDla(t.para[i]))}.` : null);
      if (!obraz.firstChild) wymien(obraz, laduje('świece'));
      try {
        const x = await pobierz(adresWykresu(i));
        if (moje !== pytanie) return;
        dane = x;
        if (przedWejsciem(x) < NAJMNIEJ) {
          // a trade from the beginning of a week: the first answer holds hardly anything before it
          const wiecej = await pobierz(adresWykresu(i, 2 * NAJMNIEJ)).catch(() => x);
          if (moje !== pytanie) return;
          if (przedWejsciem(wiecej) > przedWejsciem(x)) dane = wiecej;
        }
        widok = {};
        pokaz();
        pierwszy = { lewo: widok.lewo, prawo: widok.prawo };
      } catch (e) {
        if (moje !== pytanie) return;
        dane = wykres = null;
        wymien(obraz, ramkaBledu(e, { ponow: wczytaj }));
      }
    }
    /** Older candles, when the picture has been moved to the oldest one. */
    async function dociagnij() {
      if (dociaga || koniecHistorii || !dane) return;
      const mam = przedWejsciem(dane);
      if (mam >= NAJWIECEJ) { koniecHistorii = true; return; }
      dociaga = true;
      const moje = pytanie;
      try {
        const x = await pobierz(adresWykresu(widoczne[aktywny], Math.min(NAJWIECEJ, mam + 500)));
        if (moje !== pytanie) return;
        koniecHistorii = przedWejsciem(x) <= mam;
        if (!koniecHistorii) { dane = x; pokaz(); }
      } catch (e) {
        if (moje === pytanie) { koniecHistorii = true; blad.textContent = `Nie udało się dociągnąć starszych świec. ${e.message}`; }
      } finally { dociaga = false; }
    }
    async function kopiujObraz() {
      blad.textContent = '';
      const i = widoczne[aktywny];
      try {
        const png = await jakoPng(wykres.obrazek(), `${opisTransakcji(i)} · świece ${dane.interwal} · wejście ${czasNY(t.wejscie_t[i])} NY · powód wyjścia: ${t.powod[i]}`);
        try {
          await navigator.clipboard.write([new ClipboardItem({ 'image/png': png })]);
          kopia.textContent = 'Skopiowano';
          ogloś('Skopiowano wykres jako obraz.');
        } catch {
          // a browser without the right to the clipboard still gives the picture, as a file
          const a = el('a', { href: URL.createObjectURL(png), download: `transakcja-${i + 1}-${t.para[i]}-${dane.interwal}.png` });
          a.click();
          setTimeout(() => URL.revokeObjectURL(a.href), 10000);
          kopia.textContent = 'Zapisano jako plik';
        }
        setTimeout(() => { kopia.textContent = 'Kopiuj obraz'; }, 2500);
      } catch (e) { blad.textContent = e.message; }
    }
    wczytaj();
  }

  // --- filters

  const wybory = new Map();
  function ustawFiltr(nowy) {
    filtr = nowy;
    zapamietaj('filtr_transakcji', aktywne().length ? { klucz, filtr } : null);
    for (const [k, s] of wybory) s.value = filtr[k] === undefined || filtr[k] === null ? '' : String(filtr[k]);
    ramka.scrollTop = 0;
    przelicz();
    naFiltr?.(filtr);
  }
  const filtrPole = (k, nazwa, opcje, wszystkie) => {
    const s = el('select', { id: `filtr-${k}`, value: String(filtr[k] ?? ''), onchange: (e) => ustawFiltr({ ...filtr, [k]: opcje.find((o) => String(o[0]) === e.target.value)?.[0] ?? '' }) },
      el('option', { value: '' }, wszystkie), opcje.map(([v, tekst]) => el('option', { value: String(v) }, tekst)));
    wybory.set(k, s);
    return pole(nazwa, s);
  };
  const pola = [
    ...Object.entries(PODZIALY).filter(([k]) => grupy[k]).map(([k, nazwa]) => filtrPole(k, nazwa, podzial[k].map((g) => [g.grupa, nazwaGrupy(k, g.grupa, pora)]), k === 'kierunek' ? 'oba' : k === 'para' || k === 'godzina' || k === 'sesja' ? 'wszystkie' : 'każdy')),
    filtrPole('wynik', 'Wynik', Object.entries(NAZWY_WYNIKU), 'każdy'),
  ];
  const wezel = el('div', {},
    el('div', { class: 'rzad filtry' }, pola),
    el('div', { class: 'przyciski', style: 'margin:.5rem 0' }, ile, wyczysc),
    el('p', { class: 'maly cichy' }, 'Kliknij wiersz, żeby zobaczyć transakcję na wykresie świecowym.'),
    ramka);
  przelicz();
  return {
    wezel, klikalne: new Set(Object.keys(grupy)), filtr: () => filtr,
    wyczysc: () => ustawFiltr(BEZ_FILTRA()),
    /** Exactly the trades of one group; the same group once more shows all of them again. */
    ustaw(k, v) {
      const juz = aktywne().length === 1 && filtr[k] === v;
      ustawFiltr(juz ? BEZ_FILTRA() : { ...BEZ_FILTRA(), [k]: v });
      return !juz;
    },
  };
}
