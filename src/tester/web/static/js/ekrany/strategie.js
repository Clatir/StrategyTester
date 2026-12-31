import { pobierz, wyslij, usun } from '../api.js';
import { el, pole, wybor, wymien, ogloś, raz, bladPola, dialog, wWidoku } from '../dom.js';
import { naLiczbe, doPola, wariantow, odmien, liczba, DNI_WEJSCIA } from '../format.js';
import { wspomnij, zapamietaj } from '../pamiec.js';
import { nieczytelne } from '../bledy.js';
import { pasuje, wedlugNurtu } from '../szukaj.js';
import { edytorWariantow, granice, zGranicami, zarzadzanie, pelneZarzadzanie, poUsunieciuWarunku, poZmianieKlocka } from './warianty.js';

const ROLE = [
  ['kontekst', 'Kontekst', 'Kiedy w ogóle szukać transakcji. Zero lub więcej warunków.', 'Dodaj kontekst'],
  ['sygnal', 'Sygnał', 'Co uruchamia zlecenie. Dokładnie jeden warunek.', null],
  ['potwierdzenie', 'Potwierdzenie', 'Co musi przyjść po sygnale. Zero lub więcej warunków.', 'Dodaj potwierdzenie'],
];
export const GODZINY = [['Londyn 02:00–04:40', ['02:00', '04:40']], ['Nowy Jork 07:00–10:00', ['07:00', '10:00']]];
const ZLA_GODZINA = 'Wpisz godzinę w postaci 07:00.';
const ROWNE_GODZINY = 'Początek i koniec są takie same. Zmień jedną godzinę albo usuń ten przedział.';
// enough to recognise the block by; the rest is seen after choosing it
const ustawieniaKlocka = ({ parametry: p }) => `Ustawienia: ${p.slice(0, 5).map((x) => x.nazwa).join(', ')}${p.length > 5 ? ` i jeszcze ${p.length - 5}` : ''}`;
const dobraGodzina = (t) => /^([01]\d|2[0-3]):[0-5]\d$/.test(t);
/** What is wrong with one end of a range of hours; equal ends are the fault of the second one. */
const bladGodziny = (g, j) => (!dobraGodzina(g[j]) ? ZLA_GODZINA : j && g[0] === g[1] ? ROWNE_GODZINY : '');

let usunieta = null; // the strategy deleted last, for „Cofnij”
let zInnegoEkranu = null; // a definition sent here from a result
const widokListy = { szukane: '', gora: 0 }; // choosing a strategy draws the screen again; the list has to stay as it was

/** Opens a definition as a new strategy; nothing is stored until „Zapisz”. */
export function otworzWEdytorze(definicja, skad) {
  zInnegoEkranu = { definicja, skad };
  location.hash = '#/strategie/nowa';
}

/** „Nazwa (2)”, „Nazwa (3)”: the first one that is free. */
export function wolnaNazwa(nazwa, zajete) {
  if (!zajete.has(nazwa)) return nazwa;
  const podstawa = nazwa.replace(/ \(\d+\)$/, '');
  let i = 2;
  while (zajete.has(`${podstawa} (${i})`)) i++;
  return `${podstawa} (${i})`;
}

export async function pokaz(miejsce, [wybrana], ctx) {
  const [katalog, lista, zlePliki] = await Promise.all([
    pobierz('/api/klocki'), pobierz('/api/strategie'), pobierz('/api/strategie/nieczytelne')]);
  ctx.wstaw();
  const klocki = new Map(katalog.klocki.map((k) => [k.id, k]));
  let strategie = lista.filter((s) => s.definicja);

  const domyslne = (id) => Object.fromEntries(klocki.get(id).parametry.map((p) => [p.klucz, structuredClone(p.domyslna)]));
  const warunek = (id, interwal) => ({ klocek: id, interwal, ustawienia: domyslne(id) });
  const pelna = (d) => {
    const w = (x) => ({ klocek: x?.klocek, interwal: x?.interwal, ustawienia: { ...(klocki.has(x?.klocek) ? domyslne(x.klocek) : {}), ...structuredClone(x?.ustawienia || {}) } });
    const zarz = pelneZarzadzanie(d.zarzadzanie);
    return {
      format: 1, nazwa: d.nazwa || '', uzasadnienie: d.uzasadnienie || '',
      kontekst: (d.kontekst || []).map(w), sygnal: w(d.sygnal), potwierdzenie: (d.potwierdzenie || []).map(w),
      waznosc: { swiece: 12, interwal: 'H1', ...d.waznosc }, godziny: (d.godziny || []).map((g) => [...g]),
      sl: { ...(d.sl || { typ: 'sygnal' }) }, tp: { ...(d.tp || { typ: 'sygnal' }) },
      ...(d.trzymanie ? { trzymanie: { ...d.trzymanie } } : {}), ...(d.dni?.length ? { dni: [...d.dni] } : {}), ...(zarz ? { zarzadzanie: zarz } : {}),
      warianty: (d.warianty || []).map((v) => ({ ...structuredClone(v), ...('zarzadzanie' in v ? { zarzadzanie: pelneZarzadzanie(v.zarzadzanie) } : {}) })),
    };
  };
  const nowa = () => pelna({ sygnal: { klocek: 'harmoniczne', interwal: 'H4' } });
  const nazwaKlocka = (id) => klocki.get(id)?.nazwa || id;

  let id = null;
  let slad = null; // which version of the file is here; another card may have saved a newer one
  let d = nowa();
  let zapisane = JSON.stringify(d); // what is on the disk
  let ostatnie = zapisane; // what the last step of the history led to
  let historia = [];
  let klocekPrzedtem = new Map(); // settings of blocks that were exchanged for another one
  let wrociloZeSzkicu = false;
  let otwarta = false;
  const brudny = () => JSON.stringify(d) !== zapisane;
  const kluczSzkicu = (x = id) => `szkic:${x || 'nowa'}`;

  // --- the editor's own frame: built once, so the focus and the texts do not jump

  const listaMiejsce = el('ul', { class: 'lista-strategii', onscroll: () => { if (listaMiejsce.isConnected) widokListy.gora = listaMiejsce.scrollTop; } });
  const edytor = el('div', {});
  const opisMiejsce = el('div', { class: 'opis-tekst', 'aria-live': 'polite', tabindex: 0, role: 'region', 'aria-label': 'Opis całej strategii' });
  const bladZapisu = el('p', { class: 'blad', role: 'alert' });
  const stanZapisu = el('span', { class: 'maly cichy', id: 'stan-zapisu' });
  const opisZmiany = el('span', { class: 'maly cichy', id: 'ostatnia-zmiana' });
  const cofnijG = el('button', { type: 'button', class: 'maly', id: 'cofnij', title: 'Ctrl+Z', 'aria-describedby': 'ostatnia-zmiana', onclick: () => cofnij() }, 'Cofnij');
  const odrzucG = el('button', { type: 'button', class: 'maly', id: 'odrzuc', onclick: () => odrzuc() }, 'Odrzuć zmiany');
  const zapiszG = el('button', { type: 'button', class: 'glowny', id: 'zapisz', title: 'Ctrl+S', onclick: () => zapisz() }, 'Zapisz');
  // the second half of a double click would make one more copy
  const nowaG = el('button', { type: 'button', id: 'zapisz-nowa', onclick: (e) => { if (e.detail < 2) zapisz(true); } }, 'Zapisz jako nową');
  const testG = el('button', { type: 'button', id: 'przetestuj', onclick: raz(() => przetestuj()) }, 'Przetestuj');
  const szukajG = el('button', { type: 'button', id: 'przeszukaj', onclick: raz(() => przetestuj('automat/nowe')) }, 'Przeszukaj ustawienia');
  const plikG = el('button', { type: 'button', id: 'pobierz-plik', onclick: () => { location.href = `/api/strategie/${id}/plik`; } }, 'Pobierz plik');
  const usunG = el('button', { type: 'button', id: 'usun', class: 'grozny', onclick: () => kasuj() }, 'Usuń strategię');
  const przyciski = [zapiszG, nowaG, testG, szukajG, usunG];
  const panel = el('div', { class: 'opis-calosci' },
    el('h2', {}, 'Cała strategia w jednym opisie'), opisMiejsce,
    el('div', { class: 'przyciski' }, zapiszG, nowaG, testG, szukajG, plikG, stanZapisu, odrzucG, usunG),
    el('div', { class: 'przyciski ostatnia-zmiana' }, cofnijG, opisZmiany),
    bladZapisu);

  let opisy = [];
  let zegar = 0;
  let pytanie = 0;
  let trwaZapis = null;

  function stanPanelu() {
    const zmieniona = brudny();
    stanZapisu.textContent = zmieniona ? (wrociloZeSzkicu ? 'Przywrócono niezapisane zmiany' : 'Niezapisane zmiany') : id ? 'Zapisane' : 'Jeszcze niezapisana';
    if (zmieniona && id) stanZapisu.append(' · plik na dysku jest sprzed zmian');
    testG.textContent = zmieniona || !id ? 'Zapisz i przetestuj' : 'Przetestuj';
    szukajG.textContent = zmieniona || !id ? 'Zapisz i przeszukaj' : 'Przeszukaj ustawienia';
    for (const g of [nowaG, plikG, usunG]) g.hidden = !id;
    odrzucG.hidden = !zmieniona;
    const krok = historia.at(-1);
    if (krok) cofnijG.removeAttribute('aria-disabled'); else cofnijG.setAttribute('aria-disabled', 'true');
    opisZmiany.textContent = krok ? `Ostatnia zmiana: ${krok.opis}.` : 'Nie ma czego cofnąć.';
  }

  /**
   * After every change of `d`. Changes with the same `klucz` in a row, such as typing in one field, make
   * one step back.
   */
  function zmiana({ opis = 'zmieniono ustawienie', klucz } = {}) {
    const teraz = JSON.stringify(d);
    if (teraz !== ostatnie) {
      const krok = historia.at(-1);
      if (!krok || !klucz || krok.klucz !== klucz) historia.push({ d: ostatnie, opis, klucz });
      if (historia.length > 200) historia.shift();
      ostatnie = teraz;
      wrociloZeSzkicu = false;
      bladZapisu.textContent = '';
      // a reason that belongs to several fields at once is checked only by the program, at the next save
      for (const k of edytor.querySelectorAll('[aria-invalid]:not(input, select, textarea)')) bladPola(k, '');
      zapamietaj(kluczSzkicu(), brudny() ? { d } : null);
      zaznaczSzkic();
    }
    stanPanelu();
    clearTimeout(zegar);
    zegar = setTimeout(opisz, 300);
  }

  async function opisz() {
    const moje = ++pytanie;
    const bezNazwy = !d.nazwa.trim();
    let o;
    // the name is not a part of the description, so its lack is no reason to hide it
    try { o = await wyslij('/api/opis', bezNazwy ? { ...d, nazwa: 'Nowa strategia' } : d); } catch (e) { o = { blad: e.message }; }
    if (moje !== pytanie || !ctx.zywy()) return;
    if (o.warianty) opisy = o.warianty;
    wymien(opisMiejsce,
      (o.uwagi || []).map((x) => el('p', { class: 'uwaga', 'data-uwaga': '' }, x)), // first: a long description scrolls
      o.blad ? el('p', {}, el('strong', {}, 'Do poprawienia: '), o.blad) : el('p', {}, o.opis),
      bezNazwy ? el('p', { class: 'cichy' }, 'Brakuje jeszcze nazwy strategii.') : null);
    for (const x of edytor.querySelectorAll('[data-opis-wariantu]')) x.textContent = opisy[Number(x.dataset.opisWariantu) + 1] || '';
  }

  // Redraws after a change of structure and puts the focus back where it was.
  function rysuj(fokus, krok) {
    const byl = fokus || (edytor.contains(document.activeElement) ? document.activeElement.id : null);
    wymien(edytor, formularz(), panel);
    if (byl) document.getElementById(byl)?.focus();
    zmiana(krok);
  }

  // --- fields

  const zakres = (p) => (p.min !== undefined && p.maks < 1e8 ? `od ${doPola(p.min)} do ${doPola(p.maks)}` : '');

  /** `p.puste`: the field may be left empty, and then `ustaw` gets undefined. */
  function liczbaPole(p, wartosc, ustaw, { nazwa = 'liczbę', droga, ...atrybuty } = {}) {
    const i = el('input', { type: 'text', inputmode: 'decimal', class: 'liczba', value: doPola(wartosc), 'data-droga': droga, title: zakres(p) || null, ...atrybuty });
    const puste = () => p.puste && !i.value.trim();
    const powod = () => {
      if (puste()) return '';
      const v = naLiczbe(i.value);
      return Number.isNaN(v) || v < (p.min ?? -Infinity) || v > (p.maks ?? Infinity) ? `Wpisz liczbę${zakres(p) ? ` ${zakres(p)}` : ''}.` : '';
    };
    const przyjmij = () => {
      const v = naLiczbe(i.value);
      // a wrong entry stays as text, so that nothing counts it as a number
      ustaw(puste() ? undefined : Number.isNaN(v) ? i.value : v);
      if (i.getAttribute('aria-invalid')) bladPola(i, powod());
      zmiana({ opis: `zmieniono „${nazwa}”`, klucz: droga });
    };
    i.addEventListener('input', przyjmij);
    i.addEventListener('change', () => bladPola(i, powod()));
    i.addEventListener('keydown', (e) => {
      if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return;
      e.preventDefault();
      const v = naLiczbe(i.value);
      if (Number.isNaN(v)) return;
      const n = Math.min(p.maks ?? 1e9, Math.max(p.min ?? -1e9, v + (e.key === 'ArrowUp' ? 1 : -1) * (p.krok || 1)));
      i.value = doPola(n);
      przyjmij();
    });
    i.sprawdz = () => { const t = powod(); bladPola(i, t); return !t; };
    return i;
  }

  function parametr(p, w, baza, droga) {
    const idp = `${baza}-${p.klucz}`;
    const v = w.ustawienia[p.klucz];
    const dr = `${droga}.ustawienia.${p.klucz}`;
    const krok = { opis: `zmieniono „${p.nazwa}”`, klucz: dr };
    const pomoc = p.opis ? el('p', { class: 'pomoc', id: `${idp}-pomoc` }, p.opis) : null;
    const opisany = p.opis ? `${idp}-pomoc` : null;
    if (p.opcje.length && Array.isArray(p.domyslna)) {
      return el('fieldset', { class: 'formacje-pole', 'data-droga': dr, 'aria-describedby': opisany }, el('legend', { class: 'etykieta' }, p.nazwa),
        el('div', { class: 'formacje' }, p.opcje.map(([o, nazwa], i) => wybor(nazwa, {
          id: `${idp}-${i}`, checked: v.includes(o),
          onchange: (e) => {
            const s = new Set(w.ustawienia[p.klucz]);
            if (e.target.checked) s.add(o); else s.delete(o);
            w.ustawienia[p.klucz] = p.opcje.map((x) => x[0]).filter((x) => s.has(x));
            zmiana(krok);
          },
        }))), pomoc);
    }
    const kontrolka = p.opcje.length
      ? pole(p.nazwa, el('select', { id: idp, value: v, 'data-droga': dr, 'aria-describedby': opisany, onchange: (e) => { w.ustawienia[p.klucz] = e.target.value; zmiana(krok); } },
        p.opcje.map(([o, nazwa]) => el('option', { value: o }, nazwa))))
      : pole(p.nazwa, liczbaPole(p, v, (x) => { w.ustawienia[p.klucz] = x; }, { id: idp, nazwa: p.nazwa, droga: dr, 'aria-describedby': opisany }),
        p.jednostka ? el('span', { class: 'cichy' }, p.jednostka) : null);
    if (pomoc) kontrolka.append(pomoc);
    return kontrolka;
  }

  const interwaly = (idp, v, ustaw, droga) => el('select', { id: idp, value: v, 'data-droga': droga, onchange: (e) => { ustaw(e.target.value); zmiana({ opis: 'zmieniono interwał', klucz: droga }); } },
    katalog.interwaly.map((x) => el('option', { value: x }, x)));

  /** „i 2 warianty”: what disappears from the variants together with a condition. */
  function straty(przed) {
    const ile = przed.length - d.warianty.length;
    const bylo = przed.reduce((a, v) => a + Object.keys(v).length, 0);
    const jest = d.warianty.reduce((a, v) => a + Object.keys(v).length, 0);
    if (ile > 0) return ` i ${liczba(ile)} ${odmien(ile, 'wariant', 'warianty', 'wariantów')}`;
    return bylo > jest ? ' i jego zmiany w wariantach' : '';
  }

  function zmienKlocek(rola, nr, w, nowy) {
    const droga = rola === 'sygnal' ? 'sygnal' : `${rola}.${nr}`;
    const stary = w.klocek;
    const przed = structuredClone(d.warianty);
    const dawniej = klocekPrzedtem.get(`${droga}/${nowy}`);
    klocekPrzedtem.set(`${droga}/${stary}`, { ustawienia: structuredClone(w.ustawienia), warianty: przed });
    w.klocek = nowy;
    poZmianieKlocka(d, rola, nr);
    const po = JSON.stringify(d.warianty);
    klocekPrzedtem.get(`${droga}/${stary}`).po = po;
    let strata = straty(przed);
    // going back to a block gives back its settings, and its variants when nothing else changed them
    w.ustawienia = dawniej ? structuredClone(dawniej.ustawienia) : domyslne(nowy);
    if (dawniej?.po === po) { d.warianty = structuredClone(dawniej.warianty); strata = ''; }
    rysuj(null, { opis: `klocek „${nazwaKlocka(stary)}” zmieniono na „${nazwaKlocka(nowy)}”${strata ? `, zniknęły jego ustawienia${strata}` : ''}` });
  }

  const klockiWedlugNurtu = (rola, szukane = '') => {
    const dobre = katalog.klocki.filter((k) => k.role.includes(rola) && pasuje(szukane, k.nazwa, k.nurt, k.opis || '', ...k.parametry.map((p) => p.nazwa)));
    return [...new Set(dobre.map((k) => k.nurt))].map((n) => [n, dobre.filter((k) => k.nurt === n)]);
  };

  /** All the blocks for one role in one window, with a search: the drop-down list alone is long. */
  function szukajKlocka(rola, nr, w, nazwaRoli) {
    const lista = el('div', { class: 'lista-klockow' });
    let okno = null;
    const wybierz = (id_) => { okno.close(); if (id_ !== w.klocek) zmienKlocek(rola, nr, w, id_); };
    const pokazListe = (szukane) => {
      const grupy = klockiWedlugNurtu(rola, szukane);
      wymien(lista, grupy.length ? grupy.map(([n, k]) => el('section', {}, el('h3', {}, n), k.map((x) => el('button', { type: 'button', 'data-klocek': x.id, 'aria-pressed': String(x.id === w.klocek), onclick: () => wybierz(x.id) },
        el('strong', {}, x.nazwa), el('span', { class: 'maly cichy' }, x.opis || ustawieniaKlocka(x))))))
        : el('p', { class: 'cichy' }, 'Żaden klocek nie pasuje. Spróbuj krótszego słowa.'));
    };
    const pole_ = el('input', {
      type: 'search', id: 'szukaj-klocka', autofocus: true, autocomplete: 'off', placeholder: 'nazwa, nurt albo ustawienie',
      oninput: (e) => pokazListe(e.target.value),
      onkeydown: (e) => { if (e.key === 'Enter' && pole_.value.trim()) { e.preventDefault(); lista.querySelector('button')?.click(); } },
    });
    pokazListe('');
    okno = dialog({ tytul: `Wybierz klocek: ${nazwaRoli}`, klasa: 'srednie', tresc: [pole('Szukaj', pole_), lista], przyciski: (x) => el('button', { type: 'button', onclick: x }, 'Anuluj') });
    okno.addEventListener('close', () => document.getElementById(`w-${rola}-${nr}-klocek`)?.focus());
  }

  const klocekWybor = (idp, rola, w, nr) => el('select', {
    id: idp, value: w.klocek, 'data-droga': `${rola === 'sygnal' ? 'sygnal' : `${rola}.${nr}`}.klocek`, onchange: (e) => zmienKlocek(rola, nr, w, e.target.value),
  }, klockiWedlugNurtu(rola).map(([n, k]) => el('optgroup', { label: n }, k.map((x) => el('option', { value: x.id }, x.nazwa)))));

  function kartaWarunku(rola, nazwaRoli, w, nr) {
    const baza = `w-${rola}-${nr}`;
    const droga = rola === 'sygnal' ? 'sygnal' : `${rola}.${nr}`;
    const k = klocki.get(w.klocek);
    return el('div', { class: 'warunek', 'data-warunek': `${rola}-${nr}` },
      el('div', { class: 'warunek-gora' },
        el('div', { class: 'pole' }, el('span', { class: 'etykieta' }, 'Rola'), el('strong', {}, nazwaRoli)),
        el('div', { class: 'pole' }, el('span', { class: 'etykieta' }, 'Nurt'), el('span', {}, k?.nurt || '–')),
        pole('Klocek', klocekWybor(`${baza}-klocek`, rola, w, nr), el('button', { type: 'button', class: 'maly', id: `${baza}-szukaj`, 'aria-label': `Szukaj klocka: ${nazwaRoli}`, onclick: () => szukajKlocka(rola, nr, w, nazwaRoli) }, 'Szukaj')),
        pole('Interwał', interwaly(`${baza}-interwal`, w.interwal, (x) => { w.interwal = x; }, `${droga}.interwal`)),
        rola === 'sygnal' ? null : el('button', {
          type: 'button', class: 'usun maly', 'aria-label': `Usuń: ${nazwaRoli} ${k?.nazwa || ''}`,
          onclick: () => {
            const przed = structuredClone(d.warianty);
            d[rola].splice(nr, 1);
            poUsunieciuWarunku(d, rola, nr);
            klocekPrzedtem = new Map(); // the numbers of conditions have moved
            rysuj(`dodaj-${rola}`, { opis: `usunięto warunek „${nazwaKlocka(w.klocek)}”${straty(przed)}` });
            ogloś(`Usunięto warunek ${nazwaKlocka(w.klocek)}. Ctrl+Z cofa.`);
          },
        }, 'Usuń warunek')),
      el('div', { class: 'rzad od-gory' }, (k?.parametry || []).map((p) => parametr(p, w, baza, droga))));
  }

  function godziny() {
    const ma = (g) => d.godziny.findIndex((x) => x[0] === g[0] && x[1] === g[1]);
    const konce = (i) => ['od', 'do'].map((co, j) => [j, document.getElementById(`g-${co}-${i}`)]);
    return el('fieldset', { 'data-droga': 'godziny' }, el('legend', {}, 'Godziny wejścia (czas nowojorski)'),
      el('div', { class: 'przyciski' },
        el('button', { type: 'button', id: 'g-doba', 'aria-pressed': String(!d.godziny.length), onclick: () => { d.godziny = []; rysuj('g-doba', { opis: 'usunięto godziny wejścia, zostaje cała doba' }); } }, 'Cała doba'),
        GODZINY.map(([nazwa, g], i) => el('button', {
          type: 'button', id: `g-${i}`, 'aria-pressed': String(ma(g) >= 0),
          onclick: () => {
            const byla = ma(g);
            if (byla >= 0) d.godziny.splice(byla, 1); else d.godziny.push([...g]);
            rysuj(`g-${i}`, { opis: `${byla >= 0 ? 'usunięto' : 'dodano'} godziny „${nazwa}”` });
          },
        }, nazwa)),
        el('button', { type: 'button', id: 'g-dodaj', onclick: () => { d.godziny.push(['12:00', '14:00']); rysuj(`g-od-${d.godziny.length - 1}`, { opis: 'dodano przedział godzin' }); } }, 'Dodaj przedział')),
      d.godziny.map((g, i) => el('div', { class: 'zmiana' },
        ['od', 'do'].map((co, j) => [
          el('label', { for: `g-${co}-${i}` }, co),
          el('input', {
            id: `g-${co}-${i}`, class: 'godzina', value: g[j], placeholder: '07:00', maxlength: 5, 'data-droga': `godziny.${i}.${j}`,
            oninput: (e) => { g[j] = e.target.value.trim(); for (const [k, x] of konce(i)) if (!bladGodziny(g, k)) bladPola(x, ''); zmiana({ opis: 'zmieniono godziny wejścia', klucz: `godziny.${i}` }); },
            onchange: () => { for (const [k, x] of konce(i)) bladPola(x, bladGodziny(g, k)); },
          }),
        ]),
        el('button', { type: 'button', class: 'maly', 'aria-label': `Usuń przedział ${g[0]}–${g[1]}`, onclick: () => { d.godziny.splice(i, 1); rysuj('g-dodaj', { opis: `usunięto godziny ${g[0]}–${g[1]}` }); } }, 'Usuń'))));
  }

  // The same way of choosing as for the hours: nothing chosen means all, and all chosen is the same as nothing.
  function dni() {
    const wybrane = new Set(d.dni || []);
    const ustaw = (nowe) => { if (nowe.length && nowe.length < DNI_WEJSCIA.length) d.dni = nowe; else delete d.dni; };
    return el('fieldset', { 'data-droga': 'dni' }, el('legend', {}, 'Dni wejścia'),
      el('p', { class: 'maly cichy' }, 'Liczy się dzień wejścia w Nowym Jorku: nowy zaczyna się tam zwykle o 6:00 w Polsce. Otwarta pozycja trwa także w pozostałe dni. Dni wybrane po obejrzeniu wyniku dodaj jako wariant, a program sprawdzi je na późniejszych latach.'),
      el('div', { class: 'przyciski' },
        el('button', { type: 'button', id: 'd-wszystkie', 'aria-pressed': String(!wybrane.size), onclick: () => { ustaw([]); rysuj('d-wszystkie', { opis: 'usunięto wybór dni, zostają wszystkie' }); } }, 'Wszystkie dni'),
        DNI_WEJSCIA.map(([kod, nazwa]) => el('button', {
          type: 'button', id: `d-${kod}`, 'aria-pressed': String(wybrane.has(kod)),
          onclick: () => {
            const byl = wybrane.has(kod);
            if (byl) wybrane.delete(kod); else wybrane.add(kod);
            ustaw(DNI_WEJSCIA.map(([k]) => k).filter((k) => wybrane.has(k)));
            rysuj(`d-${kod}`, { opis: `${byl ? 'usunięto' : 'dodano'} dzień wejścia „${nazwa}”` });
          },
        }, nazwa))));
  }

  function trzymanie() {
    const t = d.trzymanie;
    const maks = t?.weekend ? 60 : 5;
    const nowe = { piatek: undefined, dni: { dni: 2, weekend: false }, weekend: { dni: 20, weekend: true } };
    return el('fieldset', { 'data-droga': 'trzymanie' }, el('legend', {}, 'Jak długo trzymać pozycję'),
      el('p', { class: 'maly cichy' }, 'SL, TP i sygnał wyjścia działają zawsze. To jest najpóźniejsza chwila zamknięcia.'),
      el('div', { class: 'rzad od-gory' },
        pole('Zamknięcie', el('select', {
          id: 'trzymanie-typ', value: !t ? 'piatek' : t.weekend ? 'weekend' : 'dni',
          onchange: (e) => {
            const x = nowe[e.target.value];
            if (x) d.trzymanie = x; else delete d.trzymanie;
            rysuj('trzymanie-typ', { opis: 'zmieniono czas trzymania pozycji' });
          },
        }, el('option', { value: 'piatek' }, 'w piątek o 16:00 NY'), el('option', { value: 'dni' }, 'po kilku dniach, najpóźniej w piątek'),
        el('option', { value: 'weekend' }, 'po podanej liczbie dni, także przez weekend'))),
        t ? pole('Najdłużej dni', liczbaPole({ min: 1, maks, krok: 1 }, t.dni, (v) => { t.dni = v; }, { id: 'trzymanie-dni', nazwa: 'liczbę dni trzymania', droga: 'trzymanie.dni' })) : null));
  }

  function poziom(co, etykieta, typ, mnoznik, bezMnoznika = []) {
    const x = d[co];
    return el('div', { class: 'rzad od-gory', 'data-droga': co },
      pole(etykieta, el('select', {
        id: `${co}-typ`, value: x.typ, 'data-droga': `${co}.typ`,
        onchange: (e) => { d[co] = zGranicami(e.target.value === typ ? { typ, razy: 2 } : { typ: e.target.value }, x); rysuj(null, { opis: `zmieniono ${etykieta}` }); },
      }, el('option', { value: 'sygnal' }, 'według sygnału'), el('option', { value: typ }, mnoznik), bezMnoznika.map(([v, n]) => el('option', { value: v }, n)))),
      x.typ !== typ ? null : pole('Mnożnik', liczbaPole({ min: 0.1, maks: 20, krok: 0.5 }, x.razy, (v) => { x.razy = v; }, { id: `${co}-razy`, nazwa: `mnożnik ${etykieta}`, droga: `${co}.razy` })),
      granice(x, { etykieta, idp: co, droga: co, liczbaPole, zmiana, krok: { opis: `zmieniono granice ${etykieta}` } }));
  }

  function pozycja() {
    const ustaw = (x) => {
      delete d.zarzadzanie;
      // the variants stay last, as in the file, so that a field taken away and given back is not a change
      if (x) { const { warianty } = d; delete d.warianty; Object.assign(d, { zarzadzanie: x, warianty }); }
    };
    return el('fieldset', { 'data-droga': 'zarzadzanie' }, el('legend', {}, 'Zarządzanie pozycją'),
      el('p', { class: 'maly cichy' }, 'Co robić z otwartą pozycją, zanim cena dojdzie do SL albo TP. 1 × ryzyko to odległość od wejścia do pierwszego SL.'),
      zarzadzanie(d.zarzadzanie, {
        idp: 'zarzadzanie', droga: 'zarzadzanie', liczbaPole, rysuj, ustaw,
        pomoc: { na_zero: 'SL na cenie wejścia zwykle podnosi trafność, a nie zysk. Sprawdź go jako wariant obok strategii bez tej zmiany.' },
      }));
  }

  function wersje() {
    const s = strategie.find((x) => x.id === id);
    if (!s?.ma_poprzednia && !(s?.wbudowana && s.zmieniona)) return null;
    return el('div', { class: 'przyciski wersje' }, el('span', { class: 'maly cichy' }, 'Wersje w pliku:'),
      s.ma_poprzednia ? el('button', { type: 'button', class: 'maly', id: 'poprzednia-wersja', onclick: raz(() => zmienWersje('poprzednia', 'wczytano poprzednią wersję')) }, 'Poprzednia wersja') : null,
      s.wbudowana && s.zmieniona ? el('button', { type: 'button', class: 'maly', id: 'oryginal', onclick: raz(() => zmienWersje('oryginal', 'przywrócono oryginał z programu')) }, 'Przywróć oryginał') : null);
  }

  const zmianaTekstu = (co, nazwa) => (e) => { d[co] = e.target.value; zmiana({ opis: `zmieniono ${nazwa}`, klucz: co }); };

  function formularz() {
    return [
      el('div', { class: 'blok' },
        el('div', { class: 'pole' }, el('label', { for: 'nazwa' }, 'Nazwa strategii'),
          el('input', { id: 'nazwa', value: d.nazwa, maxlength: 120, 'data-droga': 'nazwa', style: 'width:100%', oninput: (e) => { bladPola(e.target, ''); zmianaTekstu('nazwa', 'nazwę')(e); } })),
        el('div', { class: 'pole', style: 'margin-top:.6rem' }, el('label', { for: 'uzasadnienie' }, 'Dlaczego to ma działać? Jedno zdanie, zapisane przed testem'),
          el('textarea', { id: 'uzasadnienie', rows: 2, value: d.uzasadnienie, 'data-droga': 'uzasadnienie', oninput: zmianaTekstu('uzasadnienie', 'uzasadnienie') })),
        wersje()),
      el('div', { class: 'blok' },
        ROLE.map(([rola, nazwa, pomoc, dodaj]) => el('fieldset', { 'data-droga': rola }, el('legend', {}, nazwa), el('p', { class: 'maly cichy' }, pomoc),
          (rola === 'sygnal' ? [d.sygnal] : d[rola]).map((w, i) => kartaWarunku(rola, nazwa, w, i)),
          dodaj ? el('button', {
            type: 'button', id: `dodaj-${rola}`,
            onclick: () => {
              d[rola].push(rola === 'kontekst' ? warunek('trend', 'D') : warunek('pin_bar', 'H1'));
              rysuj(`w-${rola}-${d[rola].length - 1}-klocek`, { opis: `dodano ${nazwa.toLowerCase()}` });
            },
          }, dodaj) : null)),
        el('fieldset', { 'data-droga': 'waznosc' }, el('legend', {}, 'Ważność po sygnale'),
          el('p', { class: 'maly cichy' }, 'Tyle czasu (przy otwartym rynku) jest na potwierdzenie i wejście.'),
          el('div', { class: 'rzad od-gory' },
            pole('Liczba świec', liczbaPole({ min: 1, maks: 500, krok: 1 }, d.waznosc.swiece, (x) => { d.waznosc.swiece = x; }, { id: 'waznosc-swiece', nazwa: 'liczba świec ważności', droga: 'waznosc.swiece' })),
            pole('Interwał świec', interwaly('waznosc-interwal', d.waznosc.interwal, (x) => { d.waznosc.interwal = x; }, 'waznosc.interwal')))),
        godziny(), dni(),
        el('fieldset', {}, el('legend', {}, 'Stop loss i take profit'),
          el('p', { class: 'maly cichy' }, 'Granice są w pipsach od prawdziwej ceny wejścia. Puste pole znaczy: bez granicy.'),
          el('div', { class: 'poziomy' }, poziom('sl', 'SL', 'atr', 'mnożnik × ATR(14) od wejścia'), poziom('tp', 'TP', 'r', 'mnożnik × ryzyko', [['kontekst', 'brak: wyjście, gdy kontekst się kończy']]))),
        pozycja(), trzymanie()),
      el('div', { class: 'blok' }, edytorWariantow({ d, klocki, rysuj, zmiana, liczbaPole, opisy, maks: katalog.limity?.warianty ?? 19 })),
    ];
  }

  // --- „Cofnij”

  function wroc(json) {
    d = JSON.parse(json);
    ostatnie = json;
    wrociloZeSzkicu = false;
    zapamietaj(kluczSzkicu(), brudny() ? { d } : null);
    zaznaczSzkic();
  }

  let cofa = false;
  async function cofnij() {
    const krok = historia.at(-1);
    if (!krok || cofa) return;
    cofa = true;
    try {
      if (krok.f) await krok.f();
      else { historia.pop(); wroc(krok.d); rysuj(document.activeElement === cofnijG ? 'cofnij' : null); }
      ogloś(`Cofnięto: ${krok.opis}.`);
    } catch (e) { bladZapisu.textContent = `Nie udało się cofnąć. ${e.message}`; }
    cofa = false;
  }

  function odrzuc() {
    const przed = JSON.stringify(d);
    wroc(zapisane);
    historia.push({ d: przed, opis: 'odrzucono niezapisane zmiany' });
    ogloś('Odrzucono niezapisane zmiany. Ctrl+Z cofa.');
    rysuj('cofnij');
  }

  async function odswiezListe() {
    strategie = (await pobierz('/api/strategie')).filter((s) => s.definicja);
    if (ctx.zywy()) rysujListe();
  }

  // The file changes at once, so the step back is the server's step back, with the draft put on top of it.
  async function zmienWersje(dokad, opis) {
    const przed = JSON.stringify(d);
    const moje = id;
    const wczytaj = async (adres) => {
      await wyslij(`/api/strategie/${moje}/${adres}`);
      await odswiezListe();
      if (!ctx.zywy() || id !== moje) return false;
      const s = strategie.find((x) => x.id === moje);
      d = pelna(s.definicja);
      slad = s.slad;
      zapisane = JSON.stringify(d);
      return true;
    };
    try {
      if (!await wczytaj(dokad)) return;
      const starsze = historia;
      historia = [{ opis, f: async () => {
        if (!await wczytaj('poprzednia')) return;
        historia = starsze;
        wroc(przed);
        rysuj('cofnij');
      } }];
      wroc(zapisane);
      rysuj('nazwa');
      ogloś(`Gotowe: ${opis}. Ctrl+Z cofa.`);
    } catch (e) { bladZapisu.textContent = e.message; }
  }

  // --- saving

  function pokazPowod(e) {
    let droga = String(e.pole || '').replace(/^definicja\./, '');
    let k = null;
    while (droga && !k) {
      k = edytor.querySelector(`[data-droga="${CSS.escape(droga)}"]`);
      droga = droga.split('.').slice(0, -1).join('.');
    }
    bladZapisu.textContent = k ? 'Nie zapisano. Powód stoi przy zaznaczonym polu.' : e.message;
    if (!k) return;
    if (!k.id) k.id = `pole-${k.dataset.droga}`;
    bladPola(k, e.message);
    (k.matches('input, select, textarea') ? k : k.querySelector('input, select, textarea, button') || k).focus();
  }

  function poprawne() {
    const zle = [...edytor.querySelectorAll('input.liczba')].filter((i) => i.sprawdz && !i.sprawdz());
    d.godziny.forEach((g, i) => ['od', 'do'].forEach((co, j) => {
      const x = document.getElementById(`g-${co}-${i}`);
      const powod = bladGodziny(g, j);
      if (powod) { bladPola(x, powod); zle.push(x); }
    }));
    const nazwa = document.getElementById('nazwa');
    if (!d.nazwa.trim()) { bladPola(nazwa, 'Podaj nazwę strategii.'); zle.unshift(nazwa); }
    if (!zle.length) return true;
    bladZapisu.textContent = `Nie zapisano. Popraw ${zle.length === 1 ? 'zaznaczone pole' : 'zaznaczone pola'}.`;
    zle[0].focus();
    return false;
  }

  const zajete = (tak) => { for (const g of przyciski) if (tak) g.setAttribute('aria-disabled', 'true'); else g.removeAttribute('aria-disabled'); };

  /**
   * Another card has saved this strategy in the meantime: which of the two stays is the user's choice.
   * `s`: the strategy as it is in the file. Gives true when the version of this card is to be written over it.
   */
  async function mojaZostaje(s) {
    const { opis: moj } = await wyslij('/api/opis', d).catch(() => ({}));
    if (!ctx.zywy()) return false;
    const odp = await new Promise((gotowe) => {
      let co = null;
      const wybierz = (x) => () => { co = x; okno.close(); };
      const okno = dialog({
        tytul: 'Ta strategia zmieniła się poza tą kartą', klasa: 'dwie-wersje',
        tresc: [
          el('p', {}, 'Od otwarcia tej karty ktoś zapisał inną wersję, na przykład Ty w drugiej karcie. Wybierz, która ma zostać. Drugą odzyskasz potem przyciskiem „Poprzednia wersja” albo „Cofnij”.'),
          !moj ? null : moj === s.opis ? el('p', { id: 'te-same-zasady' }, 'Zasady obu wersji są takie same. Różni je nazwa, uzasadnienie albo warianty.')
            : el('div', { class: 'dwie obie-wersje' },
              el('div', {}, el('h3', {}, 'W tej karcie'), el('p', { class: 'opis-tekst', tabindex: 0 }, moj)),
              el('div', {}, el('h3', {}, 'Na dysku'), el('p', { class: 'opis-tekst', tabindex: 0 }, s.opis))),
        ],
        przyciski: () => [
          el('button', { type: 'button', id: 'zostaw-moja', onclick: wybierz('moja') }, 'Zostaw wersję z tej karty'),
          el('button', { type: 'button', id: 'wez-z-dysku', onclick: wybierz('dysk') }, 'Weź wersję z dysku'),
          el('button', { type: 'button', autofocus: true, onclick: wybierz(null) }, 'Anuluj'),
        ],
      });
      okno.addEventListener('close', () => gotowe(co));
    });
    if (!ctx.zywy()) return false;
    if (odp === 'dysk') {
      const przed = JSON.stringify(d);
      slad = s.slad;
      zapisane = JSON.stringify(pelna(s.definicja));
      wroc(zapisane);
      historia.push({ d: przed, opis: 'wczytano wersję z dysku' });
      rysuj('cofnij');
      ogloś('Wczytano wersję z dysku. Ctrl+Z przywraca wersję z tej karty.');
      await odswiezListe();
    } else if (odp === 'moja') slad = s.slad;
    else bladZapisu.textContent = 'Nie zapisano. Na dysku jest inna wersja tej strategii.';
    return odp === 'moja';
  }

  function zapisz(jakoNowa = false) {
    trwaZapis ??= zapisuj(jakoNowa).finally(() => { trwaZapis = null; zajete(false); stanPanelu(); });
    return trwaZapis;
  }

  async function zapisuj(jakoNowa) {
    if (!otwarta || !poprawne()) return false;
    zajete(true);
    bladZapisu.textContent = '';
    const stare = jakoNowa ? null : id;
    if (jakoNowa) {
      d.nazwa = wolnaNazwa(d.nazwa.trim(), new Set(strategie.map((s) => s.definicja.nazwa)));
      document.getElementById('nazwa').value = d.nazwa;
      zmiana({ opis: 'zmieniono nazwę', klucz: 'nazwa' });
    }
    // What is typed from here on is not in the file yet, whatever the answer is.
    const wyslane = JSON.stringify(d);
    const szkic = kluczSzkicu();
    try {
      const o = await wyslij('/api/strategie', { id: stare, slad: stare && slad, definicja: JSON.parse(wyslane) });
      zapamietaj(szkic, null);
      if (!ctx.zywy()) return false;
      id = o.id;
      slad = o.slad;
      zapisane = wyslane;
      wrociloZeSzkicu = false;
      ctx.zastap(`#/strategie/${id}`);
      zapamietaj('ostatnia_strategia', id);
      zapamietaj(kluczSzkicu(), brudny() ? { d } : null);
      stanPanelu();
      await odswiezListe();
      if (!ctx.zywy()) return false;
      const naDysku = JSON.stringify(pelna(strategie.find((s) => s.id === id)?.definicja || d));
      // The program can write the same rules more simply, e.g. join touching hours. Not under someone's hands.
      if (naDysku !== wyslane && JSON.stringify(d) === wyslane) { zapisane = naDysku; wroc(naDysku); rysuj(); }
      else { const w = edytor.querySelector('.wersje'); const n = wersje(); if (w) w.replaceWith(n || ''); else if (n) edytor.querySelector('.blok').append(n); }
      if (jakoNowa) { const n = document.getElementById('nazwa'); n.focus(); n.select(); }
      ogloś(`Zapisano strategię ${d.nazwa}.`);
      return true;
    } catch (e) {
      if (!ctx.zywy()) return false;
      if (e.strategia) return await mojaZostaje(e.strategia) && zapisuj(false);
      pokazPowod(e);
      return false;
    }
  }

  async function przetestuj(ekran = 'test') {
    if (id && !brudny()) { // the test takes the rules from the file, so they have to be the ones seen here
      try { await odswiezListe(); } catch (e) { bladZapisu.textContent = e.message; return; }
      if (!ctx.zywy()) return;
      const s = strategie.find((x) => x.id === id);
      if (!s) { bladZapisu.textContent = 'Tej strategii nie ma już na dysku. Zapisz ją, jeśli ma wrócić na listę.'; return; }
      if (s.slad !== slad && !(await mojaZostaje(s) && await zapisz())) return;
    } else if (!await zapisz()) return;
    if (brudny()) return; // something was typed during the save: it has to be seen before the test
    ctx.idz(`#/${ekran}/${id}`);
  }

  async function kasuj() {
    if (trwaZapis) return;
    const moje = { id, nazwa: strategie.find((s) => s.id === id)?.definicja.nazwa || d.nazwa, szkic: brudny() ? { d } : null };
    trwaZapis = (async () => {
      zajete(true);
      try {
        await usun(`/api/strategie/${moje.id}`);
        zapamietaj(`szkic:${moje.id}`, null);
        if (wspomnij('ostatnia_strategia') === moje.id) zapamietaj('ostatnia_strategia', null);
        usunieta = moje;
        if (!ctx.zywy()) return;
        ctx.zastap('#/strategie');
        await odswiezListe();
        if (ctx.zywy()) poUsunieciu();
      } catch (e) { bladZapisu.textContent = e.message; }
    })().finally(() => { trwaZapis = null; zajete(false); });
    await trwaZapis;
  }

  /** Nothing is opened in place of the deleted one: a second click must not hit the next strategy. */
  function poUsunieciu() {
    otwarta = false;
    id = null;
    clearTimeout(zegar);
    pytanie++;
    const blad = el('p', { class: 'blad', role: 'alert' });
    const wracam = el('button', { type: 'button', id: 'cofnij-usuniecie', onclick: raz(async () => {
      blad.textContent = '';
      try {
        // the program may give another file name, when the old one has been taken in the meantime
        const { id: stare } = await wyslij(`/api/strategie/${usunieta.id}/cofnij-usuniecie`);
        const { szkic } = usunieta;
        if (szkic) zapamietaj(`szkic:${stare}`, szkic);
        usunieta = null;
        await odswiezListe();
        if (!ctx.zywy()) return;
        ctx.zastap(`#/strategie/${stare}`);
        wczytajDo(stare);
        document.getElementById('nazwa').focus();
        ogloś('Strategia wróciła na listę.');
      } catch (e) { blad.textContent = e.message; }
    }) }, 'Cofnij');
    wymien(edytor, el('div', { class: 'pusto', id: 'po-usunieciu' },
      el('p', { role: 'status' }, el('strong', {}, `Usunięto „${usunieta.nazwa}”. `), 'Wyniki testów i licznik prób zostają.'),
      el('div', { class: 'przyciski' }, wracam), blad,
      el('p', { class: 'cichy' }, strategie.length ? 'Wybierz strategię z listy albo ułóż nową.' : 'Nie ma już żadnej strategii. Ułóż nową albo wczytaj ją z pliku.')));
    rysujListe();
    wracam.focus({ preventScroll: true });
    document.getElementById('po-usunieciu').scrollIntoView({ block: 'nearest' }); // what was deleted, not the button alone
  }

  // --- the list

  function ostatni(s) {
    if (!s.ostatni) return 'jeszcze nie testowana';
    return el('span', {}, 'ostatni werdykt: ', el('a', { href: `#/wynik/${s.ostatni.wynik}/${s.ostatni.nr ?? 0}` }, s.ostatni.werdykt));
  }

  const maSzkic = (x) => (otwarta && (id || 'nowa') === (x || 'nowa') ? brudny() : wspomnij(`szkic:${x || 'nowa'}`) !== null);

  function zaznaczSzkic() {
    for (const x of listaMiejsce.querySelectorAll('[data-szkic]')) x.hidden = !maSzkic(x.dataset.szkic);
  }

  function rysujListe() {
    const wiersz = (x, nazwa, ...reszta) => el('li', { class: otwarta && x === id ? 'wybrana' : null },
      el('a', { class: 'nazwa', id: `lista-${x || 'nowa'}`, href: `#/strategie/${x || 'nowa'}`, 'aria-current': otwarta && x === id ? 'true' : null }, nazwa),
      el('span', { class: 'maly szkic', 'data-szkic': x || '', hidden: !maSzkic(x) }, ' niezapisane zmiany'), reszta);
    const pasujace = strategie.filter((s) => pasuje(szukaj.value, s.definicja.nazwa, s.opis));
    wymien(listaMiejsce,
      (otwarta && !id) || wspomnij('szkic:nowa') ? wiersz(null, 'Nowa strategia', el('div', { class: 'maly cichy' }, 'Jeszcze nie ma jej na dysku.')) : null,
      wedlugNurtu(pasujace, katalog.klocki).map(([nurt, s]) => [el('li', { class: 'nurt' }, el('h2', {}, nurt)),
        s.map((x) => wiersz(x.id, x.definicja.nazwa, el('div', { class: 'maly cichy', title: x.opis }, wariantow(x.definicja.warianty.length), ' · ', ostatni(x))))]));
    brakStrategii.hidden = strategie.length > 0 || otwarta;
    nicNiePasuje.hidden = pasujace.length > 0 || !strategie.length;
    poleSzukania.hidden = strategie.length < 6 && !szukaj.value;
  }

  function wczytajDo(ktora) {
    const s = strategie.find((x) => x.id === ktora);
    otwarta = true;
    id = s?.id ?? null;
    slad = s?.slad ?? null;
    d = s ? pelna(s.definicja) : nowa();
    zapisane = JSON.stringify(d);
    const szkic = wspomnij(kluczSzkicu());
    if (szkic?.d) {
      try { d = pelna(szkic.d); } catch { /* a draft from another version: the file is still whole */ }
    }
    wrociloZeSzkicu = brudny();
    if (!wrociloZeSzkicu && szkic) zapamietaj(kluczSzkicu(), null);
    ostatnie = JSON.stringify(d);
    historia = [];
    klocekPrzedtem = new Map();
    opisy = s?.warianty || [];
    bladZapisu.textContent = '';
    wymien(opisMiejsce, el('p', {}, s && !wrociloZeSzkicu ? s.opis : ''));
    if (id) zapamietaj('ostatnia_strategia', id);
    rysujListe();
    rysuj();
  }

  /** A definition from a file or from a result: it becomes a draft and „Cofnij” takes it away. */
  function przyjmij(definicja, opis) {
    wczytajDo(null);
    const przed = JSON.stringify(d);
    d = pelna({ ...definicja, nazwa: wolnaNazwa(definicja.nazwa || '', new Set(strategie.map((s) => s.definicja.nazwa))) });
    ostatnie = przed;
    ctx.zastap('#/strategie/nowa');
    rysuj('nazwa', { opis });
    rysujListe();
  }

  const szukaj = el('input', { type: 'search', id: 'szukaj-strategii', autocomplete: 'off', placeholder: 'nazwa albo słowo z opisu', value: widokListy.szukane, oninput: () => { widokListy.szukane = szukaj.value; rysujListe(); } });
  const poleSzukania = pole('Szukaj strategii', szukaj);
  const nicNiePasuje = el('p', { class: 'cichy', hidden: true }, 'Żadna strategia nie pasuje do wyszukiwania.');
  const poPrzywroceniu = el('p', { class: 'maly', role: 'status' });
  const przywroc = el('button', { type: 'button', class: 'maly', id: 'przywroc-gotowe', onclick: raz(async () => {
    poPrzywroceniu.textContent = '';
    try {
      const n = (await wyslij('/api/strategie/przywroc-gotowe')).przywrocone.length;
      await odswiezListe();
      poPrzywroceniu.textContent = n ? `Wróciło na listę: ${liczba(n)} ${odmien(n, 'strategia', 'strategie', 'strategii')}.` : 'Niczego nie brakuje. Zmienione strategie zostają zmienione; oryginał przywraca przycisk w strategii.';
    } catch (e) { poPrzywroceniu.textContent = e.message; }
  }) }, 'Przywróć gotowe strategie');
  const brakStrategii = el('p', { class: 'pusto', hidden: true }, 'Nie ma jeszcze żadnej strategii. Ułóż ją obok i zapisz.');
  const bladPliku = el('p', { class: 'blad', role: 'alert' });
  const plik = el('input', { type: 'file', accept: '.json,application/json', class: 'sr', tabindex: -1, id: 'plik-strategii', 'aria-label': 'Plik strategii' });
  plik.addEventListener('change', async () => {
    const f = plik.files[0];
    plik.value = '';
    if (!f) return;
    bladPliku.textContent = '';
    try {
      const x = JSON.parse(await f.text());
      const o = await wyslij('/api/opis', x);
      if (o.blad) throw new Error(`Plik ${f.name}: ${o.blad}`);
      if (!ctx.zywy()) return;
      przyjmij(x, `wczytano plik ${f.name}`);
      ogloś('Wczytano plik. Zapisz, żeby trafił na listę.');
    } catch (e) {
      bladPliku.textContent = e instanceof SyntaxError ? `Plik ${f.name} nie jest plikiem strategii z tego programu.` : e.message;
    }
  });

  // the focused field must not hide under the panel at the bottom
  const pilnuj = new ResizeObserver(() => {
    const przyklejony = panel.isConnected && getComputedStyle(panel).position === 'sticky';
    document.documentElement.style.setProperty('--panel-dol', przyklejony ? `${panel.offsetHeight}px` : '0px');
  });
  pilnuj.observe(panel);

  const nieMa = wybrana && wybrana !== 'nowa' && !strategie.some((s) => s.id === wybrana);
  wymien(miejsce,
    el('h1', { tabindex: -1 }, 'Strategie'),
    nieMa ? el('p', { class: 'uwaga', role: 'status' }, 'Nie ma już tej strategii na liście. Pokazuję inną.') : null,
    nieczytelne(zlePliki, { co: 'strategie', jeden: 'Nie wczytano 1 pliku strategii.', wiele: 'Nie wczytano plików strategii', uwaga: 'Pozostałe działają. Popraw plik albo wyjmij go z folderu.' }),
    el('div', { class: 'strategie' },
      el('div', { class: 'blok lista-kolumna z-lista' },
        el('div', { class: 'przyciski' },
          el('a', { class: 'przycisk', href: '#/strategie/nowa', id: 'nowa' }, 'Nowa strategia'),
          el('button', { type: 'button', onclick: () => plik.click() }, 'Wczytaj z pliku'), plik),
        bladPliku, poleSzukania, listaMiejsce, nicNiePasuje, brakStrategii,
        el('div', { class: 'przyciski pod-lista' }, przywroc), poPrzywroceniu),
      edytor));

  if (zInnegoEkranu) {
    const { definicja, skad } = zInnegoEkranu;
    zInnegoEkranu = null;
    przyjmij(definicja, skad);
  } else if (wybrana === 'nowa') {
    wczytajDo(null);
    document.getElementById('nazwa').focus({ preventScroll: true });
  } else {
    const ost = wspomnij('ostatnia_strategia');
    wczytajDo(!nieMa && wybrana ? wybrana : (strategie.find((s) => s.id === ost) || strategie[0])?.id);
    if (nieMa) ctx.zastap(id ? `#/strategie/${id}` : '#/strategie/nowa');
  }
  listaMiejsce.scrollTop = widokListy.gora;
  wWidoku(listaMiejsce, listaMiejsce.querySelector('.wybrana'));

  return {
    zapisz, cofnij,
    zamknij() { clearTimeout(zegar); pilnuj.disconnect(); document.documentElement.style.removeProperty('--panel-dol'); },
  };
}
