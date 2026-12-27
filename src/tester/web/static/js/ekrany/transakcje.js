import { pobierz } from '../api.js';
import { el, pole, wymien, dialog, laduje } from '../dom.js';
import { liczba, r, cena, czasNY, transakcji } from '../format.js';
import { wykresTransakcji } from '../swiece.js';

const WIERSZ = 30;
const INTERWALY = ['M5', 'M15', 'M30', 'H1', 'H4', 'D'];
const kierunek = (k) => (k > 0 ? 'long' : 'short');
const pipDla = (p) => (p.endsWith('JPY') ? 0.01 : 0.0001);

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

export function listaTransakcji(t, adres) {
  const n = t.r?.length || 0;
  if (!n) return el('p', { class: 'pusto', id: 'bez-transakcji' }, 'Strategia nie zawarła żadnej transakcji w tym zakresie. Sprawdź w „Okna testu i warianty”, na którym etapie odpadły sygnały, albo poluzuj warunki i przetestuj ponownie.');
  let filtr = { para: '', kier: '' };
  let sortuj = { po: 'nr', rosnaco: true };
  let widoczne = [];
  let aktywny = 0;

  const ramka = el('div', { class: 'wirtualna', tabindex: -1 });
  const cialo = el('tbody', {});
  const glowa = el('tr', { 'aria-rowindex': 1 });
  const tabela = el('table', { 'aria-label': 'Lista transakcji' }, el('thead', {}, glowa), cialo);
  ramka.append(tabela);
  const ile = el('span', { class: 'cichy', 'aria-live': 'polite' });

  function przelicz() {
    const [, , klucz] = KOLUMNY.find((k) => k[0] === sortuj.po);
    widoczne = [...Array(n).keys()].filter((i) => (!filtr.para || t.para[i] === filtr.para) && (!filtr.kier || String(t.kier[i]) === filtr.kier));
    const z = sortuj.rosnaco ? 1 : -1;
    widoczne.sort((a, b) => {
      const x = klucz(t, a), y = klucz(t, b);
      return (x < y ? -1 : x > y ? 1 : a - b) * z;
    });
    const suma = widoczne.reduce((s, i) => s + t.r[i], 0);
    ile.textContent = widoczne.length ? `${transakcji(widoczne.length)}, średnio ${r(suma / widoczne.length)}, razem ${r(suma, 1)}` : 'Żadna transakcja nie pasuje do filtra.';
    tabela.setAttribute('aria-rowcount', widoczne.length + 1);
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
    let interwal = '';
    let pytanie = 0;
    const obraz = el('div', {});
    const tytul = el('p', { class: 'maly', 'aria-live': 'polite' });
    const poprz = el('button', { type: 'button', id: 'poprzednia', onclick: () => idz(-1) }, '← Poprzednia');
    const nast = el('button', { type: 'button', id: 'nastepna', onclick: () => idz(1) }, 'Następna →');
    const wybor = el('select', { id: 'interwal-wykresu', onchange: (e) => { interwal = e.target.value; wczytaj(); } },
      el('option', { value: '' }, 'jak sygnał'), INTERWALY.map((x) => el('option', { value: x }, x)));
    const d = dialog({
      tytul: 'Wykres transakcji', klasa: 'szerokie',
      tresc: [el('div', { class: 'dialog-gora' }, tytul, el('div', { class: 'rzad' }, pole('Interwał świec', wybor), el('div', { class: 'przyciski' }, poprz, nast,
        el('button', { type: 'button', autofocus: true, onclick: () => d.close() }, 'Zamknij')))),
      el('p', { class: 'maly cichy' }, 'Klawisze: ← i → zmieniają transakcję, Esc zamyka.'), obraz],
    });
    d.addEventListener('keydown', (e) => {
      if (e.target.tagName === 'SELECT' || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight')) return;
      e.preventDefault();
      idz(e.key === 'ArrowLeft' ? -1 : 1);
    });
    d.addEventListener('close', () => {
      ramka.scrollTop = Math.max(0, (aktywny - 5) * WIERSZ);
      rysuj();
      cialo.querySelector(`[data-poz="${aktywny}"] button`)?.focus({ preventScroll: true });
    });
    function idz(o) {
      const x = aktywny + o;
      if (x < 0 || x >= widoczne.length) return;
      aktywny = x;
      wczytaj();
    }
    async function wczytaj() {
      const moje = ++pytanie;
      const i = widoczne[aktywny];
      poprz.disabled = aktywny === 0;
      nast.disabled = aktywny === widoczne.length - 1;
      wymien(tytul, el('strong', {}, `Transakcja ${liczba(i + 1)}: ${t.para[i]} ${kierunek(t.kier[i])}, ${r(t.r[i])}`), ` (${liczba(aktywny + 1)} z ${liczba(widoczne.length)} na liście). Wejście ${czasNY(t.wejscie_t[i])}, wyjście ${czasNY(t.wyjscie_t[i])} NY, powód: ${t.powod[i]}.`);
      if (!obraz.firstChild) wymien(obraz, laduje('świece'));
      try {
        const x = await pobierz(`${adres}/transakcje/${i}/wykres${interwal ? `?interwal=${interwal}` : ''}`);
        if (moje !== pytanie) return;
        wymien(obraz, wykresTransakcji(x, Math.max(280, Math.round(window.innerHeight * 0.52))));
        obraz.dataset.transakcja = i;
      } catch (e) {
        if (moje === pytanie) wymien(obraz, el('p', { class: 'blad', role: 'alert' }, e.message));
      }
    }
    wczytaj();
  }

  const pary = [...new Set(t.para)].sort();
  const filtruj = (co, v) => { filtr = { ...filtr, [co]: v }; ramka.scrollTop = 0; przelicz(); };
  const wynik = el('div', {},
    el('div', { class: 'rzad', style: 'margin-bottom:.5rem' },
      pole('Para', el('select', { id: 'filtr-para', onchange: (e) => filtruj('para', e.target.value) }, el('option', { value: '' }, 'wszystkie'), pary.map((p) => el('option', { value: p }, p)))),
      pole('Kierunek', el('select', { id: 'filtr-kier', onchange: (e) => filtruj('kier', e.target.value) }, el('option', { value: '' }, 'oba'), el('option', { value: '1' }, 'long'), el('option', { value: '-1' }, 'short'))),
      ile),
    el('p', { class: 'maly cichy' }, 'Kliknij wiersz, żeby zobaczyć transakcję na wykresie świecowym.'),
    ramka);
  przelicz();
  return wynik;
}
