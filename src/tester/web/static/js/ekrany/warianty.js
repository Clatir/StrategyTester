import { el, wybor, nowyId } from '../dom.js';

const MAKS = 20;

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
    { klucz: 'sl', nazwa: 'Stop loss', teraz: d.sl },
    { klucz: 'tp', nazwa: 'Take profit', teraz: d.tp });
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

export function edytorWariantow({ d, klocki, rysuj, zmiana, liczbaPole, opisy }) {
  const lista = mozliwe(d, klocki);
  const domyslna = () => ({ 'waznosc.swiece': d.waznosc.swiece * 2 });

  function wartosc(wariant, klucz, opcja, idp) {
    const ustaw = (x) => { wariant[klucz] = x; };
    const v = wariant[klucz];
    const nazwa = 'Nowa wartość';
    if (klucz === 'godziny') {
      return el('input', { id: idp, value: godzinyNaTekst(v), size: 30, 'aria-label': 'Godziny w wariancie, puste pole to cała doba', placeholder: 'puste = cała doba, np. 07:00-10:00',
        oninput: (e) => { ustaw(tekstNaGodziny(e.target.value)); zmiana(); } });
    }
    if (klucz === 'sl' || klucz === 'tp') {
      const typ = klucz === 'sl' ? 'atr' : 'r';
      return [
        el('select', { id: idp, 'aria-label': nazwa, value: v.typ, onchange: (e) => { ustaw(e.target.value === 'sygnal' ? { typ: 'sygnal' } : { typ, razy: 2 }); rysuj(); } },
          el('option', { value: 'sygnal' }, 'według sygnału'), el('option', { value: typ }, klucz === 'sl' ? 'k × ATR(14)' : 'k × ryzyko')),
        v.typ === 'sygnal' ? null : liczbaPole({ min: 0.1, maks: 20, krok: 0.5 }, v.razy, (x) => { v.razy = x; }, { id: `${idp}-razy`, 'aria-label': 'k' }),
      ];
    }
    const p = opcja?.p;
    if (!p) return el('code', {}, JSON.stringify(v));
    if (Array.isArray(p.domyslna)) {
      return el('span', { class: 'formacje' }, p.opcje.map(([o, n]) => wybor(n, { checked: v.includes(o), onchange: (e) => {
        const s = new Set(wariant[klucz]);
        if (e.target.checked) s.add(o); else s.delete(o);
        ustaw([...s]); zmiana();
      } })));
    }
    if (p.opcje.length) {
      return el('select', { id: idp, 'aria-label': nazwa, value: v, onchange: (e) => { ustaw(e.target.value); zmiana(); } },
        p.opcje.map(([o, n]) => el('option', { value: o }, n)));
    }
    return liczbaPole(p, v, ustaw, { id: idp, 'aria-label': nazwa });
  }

  function wiersz(wariant, klucz, nr, j) {
    const opcja = lista.find((x) => x.klucz === klucz);
    const idp = `war-${nr}-${j}`;
    return el('div', { class: 'zmiana' },
      el('select', {
        class: 'co', id: `${idp}-co`, 'aria-label': `Wariant ${nr + 1}: co zmienić`, value: klucz,
        onchange: (e) => {
          const nowy = lista.find((x) => x.klucz === e.target.value);
          // the order of changes stays, so the row does not jump
          const wpisy = Object.entries(wariant).map(([k, v]) => (k === klucz ? [nowy.klucz, structuredClone(nowy.teraz)] : [k, v]));
          d.warianty[nr] = Object.fromEntries(wpisy);
          rysuj();
        },
      }, lista.map((x) => el('option', { value: x.klucz, disabled: x.klucz !== klucz && x.klucz in wariant }, x.nazwa)),
      opcja ? null : el('option', { value: klucz }, klucz)),
      el('span', {}, '='),
      wartosc(wariant, klucz, opcja, idp),
      el('button', { type: 'button', class: 'maly', 'aria-label': `Wariant ${nr + 1}: usuń zmianę`, onclick: () => {
        delete wariant[klucz];
        if (!Object.keys(wariant).length) d.warianty.splice(nr, 1);
        rysuj('dodaj-wariant');
      } }, 'Usuń'));
  }

  const idNaglowka = nowyId('h');
  return el('section', { 'aria-labelledby': idNaglowka },
    el('h2', { id: idNaglowka }, `Warianty (${d.warianty.length} z ${MAKS})`),
    el('p', { class: 'maly cichy' }, 'Program sam wybiera wariant na wcześniejszych latach, a wynik liczy na późniejszych, których przy wyborze nie widział.'),
    d.warianty.map((wariant, nr) => el('div', { class: 'wariant' },
      el('strong', {}, `Wariant ${nr + 1}`), ' ', el('span', { class: 'maly cichy', 'data-opis-wariantu': nr }, opisy[nr + 1] || ''),
      Object.keys(wariant).map((k, j) => wiersz(wariant, k, nr, j)),
      el('button', { type: 'button', class: 'maly', id: `dodaj-zmiane-${nr}`, onclick: () => {
        const wolna = lista.find((x) => x.klucz === 'godziny' && !(x.klucz in wariant)) || lista.find((x) => !(x.klucz in wariant));
        wariant[wolna.klucz] = structuredClone(wolna.teraz);
        rysuj();
      } }, 'Dodaj zmianę w tym wariancie'))),
    el('button', { type: 'button', id: 'dodaj-wariant', disabled: d.warianty.length >= MAKS, onclick: () => {
      d.warianty.push(domyslna());
      rysuj(`war-${d.warianty.length - 1}-0-co`);
    } }, 'Dodaj wariant'));
}
