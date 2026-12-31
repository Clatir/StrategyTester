import { el, pole, wybor, nowyId, bladPola } from '../dom.js';
import { liczba, DNI_WEJSCIA } from '../format.js';

const warunki = (d) => [
  ...d.kontekst.map((w, i) => ['Kontekst', `kontekst.${i}`, w]),
  ['Sygnał', 'sygnal', d.sygnal],
  ...d.potwierdzenie.map((w, i) => ['Potwierdzenie', `potwierdzenie.${i}`, w]),
];

/** Everything a variant may change, with the value the strategy has now. */
function mozliwe(d, klocki) {
  const w = [];
  for (const [rola, droga, war] of warunki(d)) {
    const k = klocki.get(war.klocek);
    for (const p of k?.parametry || []) {
      w.push({ klucz: `${droga}.ustawienia.${p.klucz}`, nazwa: `${rola} ▸ ${k.nazwa} ▸ ${p.nazwa}`, p, teraz: war.ustawienia[p.klucz] });
    }
  }
  w.push({ klucz: 'waznosc.swiece', nazwa: 'Ważność ▸ liczba świec', p: { min: 1, maks: 500, krok: 1, opcje: [] }, teraz: d.waznosc.swiece },
    { klucz: 'godziny', nazwa: 'Godziny wejścia', teraz: d.godziny },
    { klucz: 'dni', nazwa: 'Dni wejścia', teraz: d.dni || [] },
    { klucz: 'trzymanie', nazwa: 'Jak długo trzymać pozycję', teraz: d.trzymanie || null },
    { klucz: 'sl', nazwa: 'Stop loss', teraz: d.sl },
    { klucz: 'tp', nazwa: 'Take profit', teraz: d.tp },
    { klucz: 'zarzadzanie', nazwa: 'Zarządzanie pozycją', teraz: d.zarzadzanie || null });
  return w;
}

function przenumeruj(d, funkcja) {
  d.warianty = d.warianty
    .map((v) => Object.fromEntries(Object.entries(v).map(([k, x]) => [funkcja(k), x]).filter(([k]) => k !== null)))
    .filter((v) => Object.keys(v).length);
}

export function poUsunieciuWarunku(d, rola, nr) {
  przenumeruj(d, (k) => {
    const m = k.match(new RegExp(`^${rola}\\.(\\d+)\\.(.*)`));
    if (!m) return k;
    const j = Number(m[1]);
    return j === nr ? null : j > nr ? `${rola}.${j - 1}.${m[2]}` : k;
  });
}

export function poZmianieKlocka(d, rola, nr) {
  const poczatek = rola === 'sygnal' ? 'sygnal.' : `${rola}.${nr}.`;
  przenumeruj(d, (k) => (k.startsWith(poczatek) ? null : k));
}

const godzinyNaTekst = (g) => (g || []).map((x) => x.join('-')).join(', ');
const tekstNaGodziny = (t) => t.split(',').map((x) => x.trim()).filter(Boolean).map((x) => x.split(/[-–]/).map((y) => y.trim()));

const dobreGodziny = (t) => tekstNaGodziny(t).every((x) => x.length === 2 && x[0] !== x[1] && x.every((y) => /^([01]\d|2[0-3]):[0-5]\d$/.test(y)));

const GRANICE = ['min', 'max'];

/** A new kind of SL or TP keeps the bounds, unless nothing is left to bound. */
export function zGranicami(nowy, stary) {
  if (nowy.typ === 'kontekst') return nowy;
  return { ...nowy, ...Object.fromEntries([...GRANICE, 'poza'].filter((k) => k in stary).map((k) => [k, stary[k]])) };
}

/** Smallest and largest distance in pips. They live in the level itself and leave it when the field is empty. */
export function granice(x, { etykieta, idp, droga, liczbaPole, zmiana, krok }) {
  if (x.typ === 'kontekst') return null;
  // the saved order of the fields, so that a bound typed back is not taken for a change
  const uloz = () => { for (const k of [...GRANICE, 'poza'].filter((g) => g in x)) { const v = x[k]; delete x[k]; x[k] = v; } };
  const poza = pole(`Gdy ${etykieta} wypada poza`, el('select', {
    id: `${idp}-poza`, value: x.poza || 'przesun', 'data-droga': `${droga}.poza`,
    onchange: (e) => { if (e.target.value === 'pomin') x.poza = 'pomin'; else delete x.poza; uloz(); zmiana(krok); },
  }, el('option', { value: 'przesun' }, 'przesuń do granicy'), el('option', { value: 'pomin' }, 'nie wchodź')));
  const pokaz = () => { poza.hidden = !GRANICE.some((k) => k in x); };
  pokaz();
  return [
    GRANICE.map((k, i) => pole(`${etykieta} ${i ? 'najwięcej' : 'najmniej'} pipsów`, liczbaPole({ min: 1, maks: 5000, krok: 1, puste: true }, x[k], (v) => {
      if (v === undefined) delete x[k]; else x[k] = v;
      if (!GRANICE.some((g) => g in x)) { delete x.poza; poza.querySelector('select').value = 'przesun'; }
      uloz();
      pokaz();
    }, { id: `${idp}-${k}`, nazwa: `granice ${etykieta}`, droga: `${droga}.${k}`, placeholder: 'brak' }))),
    poza,
  ];
}

/** The whole field, written in the order of the file; an empty one is the same as none. */
export function pelneZarzadzanie(z) {
  const w = {};
  if (z?.czesc) w.czesc = { ...z.czesc };
  if (z?.na_zero) w.na_zero = { po: z.na_zero.po, zapas: 0, ...z.na_zero };
  if (z?.kroczacy) w.kroczacy = { ...z.kroczacy };
  return Object.keys(w).length ? w : null;
}

/**
 * What to do with an open position: three rows, and their numbers only when they are in use. `ustaw` gets null for none.
 * `pomoc`: a sentence under a row that is in use.
 */
export function zarzadzanie(teraz, { idp, droga, liczbaPole, rysuj, ustaw, pomoc = {} }) {
  const z = teraz || {};
  const zmien = (co, wartosc, id, opis) => { ustaw(pelneZarzadzanie({ ...z, [co]: wartosc })); rysuj(id, { opis }); };
  const ile = (co, klucz, zakres, nazwa, czytana) => liczbaPole(zakres, z[co][klucz], (v) => { z[co][klucz] = v; },
    { id: `${idp}-${co}-${klucz}`, class: 'liczba krotkie', 'aria-label': czytana, nazwa, droga: `${droga}.${co}.${klucz}` });
  // a number never parts from the words next to it
  const razem = (...x) => el('span', { class: 'z-jednostka' }, x);
  const PROG = { min: 0.1, maks: 20, krok: 0.5 };
  const wiersz = (co, nazwa, start, co_, pola) => {
    const id = `${idp}-${co}`;
    const opis = z[co] && pomoc[co];
    return [el('div', { class: 'zmiana', 'data-droga': `${droga}.${co}` },
      wybor(nazwa, { id, checked: Boolean(z[co]), 'aria-describedby': opis ? `${id}-pomoc` : null, onchange: (e) => zmien(co, e.target.checked ? start : null, id, `${e.target.checked ? 'dodano' : 'usunięto'} ${co_}`) }),
      z[co] ? pola() : null), opis ? el('p', { class: 'maly cichy', id: `${id}-pomoc` }, opis) : null];
  };
  const typ = `${idp}-kroczacy`;
  const nowe = { nie: null, r: { typ: 'r', razy: 1 }, swing: { typ: 'swing' } };
  return [
    wiersz('czesc', 'Zamknij część pozycji', { po: 1, procent: 50 }, 'zamknięcie części pozycji', () => [
      razem(ile('czesc', 'procent', { min: 10, maks: 90, krok: 5 }, 'zamykana część', 'Zamykana część w procentach'), '%'),
      razem('po zysku', ile('czesc', 'po', PROG, 'próg zamknięcia części', 'Zamknij część po zysku, × ryzyko'), '× ryzyko')]),
    wiersz('na_zero', 'Przesuń SL na cenę wejścia', { po: 1, zapas: 1 }, 'przesunięcie SL na cenę wejścia', () => [
      razem('po zysku', ile('na_zero', 'po', PROG, 'próg SL na cenie wejścia', 'Przesuń SL po zysku, × ryzyko'), '× ryzyko,'),
      razem(el('label', { for: `${idp}-na_zero-zapas` }, 'zapas w pipsach'), ile('na_zero', 'zapas', { min: 0, maks: 100, krok: 1 }, 'zapas SL', 'SL na cenie wejścia: zapas w pipsach'))]),
    el('div', { class: 'zmiana', 'data-droga': `${droga}.kroczacy` },
      el('label', { for: typ }, 'SL podąża za ceną'),
      el('select', { id: typ, value: z.kroczacy?.typ || 'nie', onchange: (e) => zmien('kroczacy', nowe[e.target.value], typ, 'zmieniono SL podążający za ceną') },
        el('option', { value: 'nie' }, 'nie'), el('option', { value: 'r' }, 'w stałej odległości'), el('option', { value: 'swing' }, 'za ostatnim swingiem')),
      z.kroczacy?.typ === 'r' ? razem(ile('kroczacy', 'razy', PROG, 'odległość SL od ceny', 'Odległość SL od ceny, × ryzyko'), '× ryzyko') : null),
  ];
}

/** `maks`: how many variants the program accepts next to the basic version. */
export function edytorWariantow({ d, klocki, rysuj, zmiana, liczbaPole, opisy, maks }) {
  const lista = mozliwe(d, klocki);
  const domyslna = () => ({ 'waznosc.swiece': d.waznosc.swiece * 2 });

  function wartosc(wariant, klucz, opcja, idp, nr) {
    const krok = { opis: `zmieniono wariant ${nr + 1}`, klucz: `warianty.${nr}.${klucz}` };
    const droga = krok.klucz;
    const ustaw = (x) => { wariant[klucz] = x; };
    const v = wariant[klucz];
    const nazwa = 'Nowa wartość';
    if (klucz === 'godziny') {
      return el('input', { id: idp, value: godzinyNaTekst(v), size: 30, 'data-droga': droga, 'aria-label': 'Godziny w wariancie, puste pole to cała doba', placeholder: 'puste = cała doba, np. 07:00-10:00',
        oninput: (e) => { ustaw(tekstNaGodziny(e.target.value)); if (dobreGodziny(e.target.value)) bladPola(e.target, ''); zmiana(krok); },
        onchange: (e) => bladPola(e.target, dobreGodziny(e.target.value) ? '' : 'Wpisz godziny w postaci 07:00-10:00, kolejne po przecinku. Początek i koniec muszą być różne.') });
    }
    if (klucz === 'dni') {
      return el('span', { class: 'formacje', role: 'group', 'aria-label': 'Dni w wariancie' }, DNI_WEJSCIA.map(([kod, n]) => wybor(n, { checked: (v || []).includes(kod), onchange: (e) => {
        const s = new Set(wariant[klucz]);
        if (e.target.checked) s.add(kod); else s.delete(kod);
        ustaw(DNI_WEJSCIA.map(([k]) => k).filter((k) => s.has(k))); zmiana(krok);
      } })), el('span', { class: 'maly cichy' }, 'Nic nie zaznaczone to wszystkie dni.'));
    }
    if (klucz === 'trzymanie') {
      const nowe = { piatek: null, dni: { dni: 2, weekend: false }, weekend: { dni: 20, weekend: true } };
      return [
        el('select', { id: idp, 'aria-label': 'Zamknięcie w wariancie', value: !v ? 'piatek' : v.weekend ? 'weekend' : 'dni', onchange: (e) => { ustaw(nowe[e.target.value]); rysuj(null, krok); } },
          el('option', { value: 'piatek' }, 'w piątek o 16:00 NY'), el('option', { value: 'dni' }, 'po kilku dniach, najpóźniej w piątek'), el('option', { value: 'weekend' }, 'po podanej liczbie dni, także przez weekend')),
        v ? liczbaPole({ min: 1, maks: v.weekend ? 60 : 5, krok: 1 }, v.dni, (x) => { v.dni = x; }, { id: `${idp}-dni`, 'aria-label': 'Najdłużej dni', nazwa: `liczbę dni trzymania w wariancie ${nr + 1}`, droga: `${droga}.dni` }) : null,
      ];
    }
    if (klucz === 'sl' || klucz === 'tp') {
      const typ = klucz === 'sl' ? 'atr' : 'r';
      return [
        el('select', { id: idp, 'aria-label': nazwa, value: v.typ, onchange: (e) => { ustaw(zGranicami(e.target.value === 'sygnal' ? { typ: 'sygnal' } : { typ, razy: 2 }, v)); rysuj(null, krok); } },
          el('option', { value: 'sygnal' }, 'według sygnału'), el('option', { value: typ }, klucz === 'sl' ? 'mnożnik × ATR(14)' : 'mnożnik × ryzyko')),
        v.typ === 'sygnal' ? null : liczbaPole({ min: 0.1, maks: 20, krok: 0.5 }, v.razy, (x) => { v.razy = x; }, { id: `${idp}-razy`, 'aria-label': 'Mnożnik', nazwa: `mnożnik w wariancie ${nr + 1}`, droga: `${droga}.razy` }),
        granice(v, { etykieta: klucz.toUpperCase(), idp, droga, liczbaPole, zmiana, krok }),
      ];
    }
    if (klucz === 'zarzadzanie') {
      return el('div', { role: 'group', 'aria-label': `Zarządzanie pozycją w wariancie ${nr + 1}`, style: 'flex-basis:100%' }, zarzadzanie(v, { idp, droga, liczbaPole, rysuj, ustaw }));
    }
    const p = opcja?.p;
    if (!p) return el('code', {}, JSON.stringify(v));
    if (Array.isArray(p.domyslna)) {
      return el('span', { class: 'formacje' }, p.opcje.map(([o, n]) => wybor(n, { checked: v.includes(o), onchange: (e) => {
        const s = new Set(wariant[klucz]);
        if (e.target.checked) s.add(o); else s.delete(o);
        ustaw([...s]); zmiana(krok);
      } })));
    }
    if (p.opcje.length) {
      return el('select', { id: idp, 'aria-label': nazwa, value: v, onchange: (e) => { ustaw(e.target.value); zmiana(krok); } },
        p.opcje.map(([o, n]) => el('option', { value: o }, n)));
    }
    return liczbaPole(p, v, ustaw, { id: idp, 'aria-label': nazwa, nazwa: `wartość w wariancie ${nr + 1}`, droga });
  }

  function wiersz(wariant, klucz, nr, j) {
    const opcja = lista.find((x) => x.klucz === klucz);
    const idp = `war-${nr}-${j}`;
    return el('div', { class: 'zmiana', 'data-droga': `warianty.${nr}.${klucz}` },
      el('select', {
        class: 'co', id: `${idp}-co`, 'aria-label': `Wariant ${nr + 1}: co zmienić`, value: klucz,
        onchange: (e) => {
          const nowy = lista.find((x) => x.klucz === e.target.value);
          // the order of changes stays, so the row does not jump
          const wpisy = Object.entries(wariant).map(([k, v]) => (k === klucz ? [nowy.klucz, structuredClone(nowy.teraz)] : [k, v]));
          d.warianty[nr] = Object.fromEntries(wpisy);
          rysuj(null, { opis: `zmieniono wariant ${nr + 1}` });
        },
      }, lista.map((x) => el('option', { value: x.klucz, disabled: x.klucz !== klucz && x.klucz in wariant }, x.nazwa)),
      opcja ? null : el('option', { value: klucz }, klucz)),
      el('span', {}, '='),
      wartosc(wariant, klucz, opcja, idp, nr),
      el('button', { type: 'button', class: 'maly', 'aria-label': `Wariant ${nr + 1}: usuń zmianę`, onclick: () => {
        delete wariant[klucz];
        const pusty = !Object.keys(wariant).length;
        if (pusty) d.warianty.splice(nr, 1);
        rysuj('dodaj-wariant', { opis: pusty ? `usunięto wariant ${nr + 1}` : `usunięto zmianę „${opcja?.nazwa || klucz}” z wariantu ${nr + 1}` });
      } }, 'Usuń'));
  }

  const idNaglowka = nowyId('h');
  return el('section', { 'aria-labelledby': idNaglowka },
    el('h2', { id: idNaglowka }, `Warianty (${liczba(d.warianty.length)} z ${liczba(maks)})`),
    el('p', { class: 'maly cichy' }, 'Program sam wybiera wariant na wcześniejszych latach, a wynik liczy na późniejszych, których przy wyborze nie widział.'),
    d.warianty.map((wariant, nr) => el('div', { class: 'wariant', 'data-droga': `warianty.${nr}` },
      el('strong', {}, `Wariant ${nr + 1}`), ' ', el('span', { class: 'maly cichy', 'data-opis-wariantu': nr }, opisy[nr + 1] || ''),
      Object.keys(wariant).map((k, j) => wiersz(wariant, k, nr, j)),
      el('button', { type: 'button', class: 'maly', id: `dodaj-zmiane-${nr}`, onclick: () => {
        const wolna = lista.find((x) => x.klucz === 'godziny' && !(x.klucz in wariant)) || lista.find((x) => !(x.klucz in wariant));
        wariant[wolna.klucz] = structuredClone(wolna.teraz);
        rysuj(null, { opis: `dodano zmianę w wariancie ${nr + 1}` });
      } }, 'Dodaj zmianę w tym wariancie'),
      Object.keys(wariant).length > 1 ? [' ', el('button', { type: 'button', class: 'maly', onclick: () => {
        d.warianty.splice(nr, 1);
        rysuj('dodaj-wariant', { opis: `usunięto wariant ${nr + 1}` });
      } }, `Usuń wariant ${nr + 1}`)] : null)),
    el('button', { type: 'button', id: 'dodaj-wariant', disabled: d.warianty.length >= maks, onclick: () => {
      d.warianty.push(domyslna());
      rysuj(`war-${d.warianty.length - 1}-0-co`, { opis: 'dodano wariant' });
    } }, 'Dodaj wariant'),
    d.warianty.length >= maks ? el('span', { class: 'maly cichy' }, ` Więcej niż ${liczba(maks)} program nie przyjmie: każdy wariant to kolejna próba.`) : null);
}
