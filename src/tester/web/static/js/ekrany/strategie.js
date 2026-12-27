import { pobierz, wyslij, wyslijPlik, usun } from '../api.js';
import { el, pole, wybor, wymien, nowyId, potwierdz, ogloś, laduje } from '../dom.js';
import { naLiczbe, doPola } from '../format.js';
import { edytorWariantow, poUsunieciuWarunku, poZmianieKlocka } from './warianty.js';

const ROLE = [
  ['kontekst', 'Kontekst', 'Kiedy w ogóle szukać transakcji. Zero lub więcej warunków.', 'Dodaj kontekst'],
  ['sygnal', 'Sygnał', 'Co uruchamia zlecenie. Dokładnie jeden warunek.', null],
  ['potwierdzenie', 'Potwierdzenie', 'Co musi przyjść po sygnale. Zero lub więcej warunków.', 'Dodaj potwierdzenie'],
];
export const GODZINY = [['Londyn 02:00–04:40', ['02:00', '04:40']], ['Nowy Jork 07:00–10:00', ['07:00', '10:00']]];

export async function pokaz(miejsce, [wybrana], ctx) {
  wymien(miejsce, laduje('strategie'));
  const [katalog, lista, naglowki] = await Promise.all([pobierz('/api/klocki'), pobierz('/api/strategie'), pobierz('/api/wyniki')]);
  const klocki = new Map(katalog.klocki.map((k) => [k.id, k]));
  let strategie = lista;

  const domyslne = (id) => Object.fromEntries(klocki.get(id).parametry.map((p) => [p.klucz, structuredClone(p.domyslna)]));
  const warunek = (id, interwal) => ({ klocek: id, interwal, ustawienia: domyslne(id) });
  const pelna = (d) => {
    const w = (x) => ({ klocek: x?.klocek, interwal: x?.interwal, ustawienia: { ...(klocki.has(x?.klocek) ? domyslne(x.klocek) : {}), ...(x?.ustawienia || {}) } });
    return {
      format: 1, nazwa: d.nazwa || '', uzasadnienie: d.uzasadnienie || '',
      kontekst: (d.kontekst || []).map(w), sygnal: w(d.sygnal), potwierdzenie: (d.potwierdzenie || []).map(w),
      waznosc: { swiece: 12, interwal: 'H1', ...d.waznosc }, godziny: (d.godziny || []).map((g) => [...g]),
      sl: { ...(d.sl || { typ: 'sygnal' }) }, tp: { ...(d.tp || { typ: 'sygnal' }) }, warianty: structuredClone(d.warianty || []),
    };
  };
  const nowa = () => pelna({ sygnal: { klocek: 'harmoniczne', interwal: 'H4' } });

  let id = null;
  let d = nowa();
  let zapisane = JSON.stringify(d);
  const brudny = () => JSON.stringify(d) !== zapisane;

  const listaMiejsce = el('ul', { class: 'lista-strategii' });
  const edytor = el('div', {});
  const opisMiejsce = el('div', { 'aria-live': 'polite' });
  const bladZapisu = el('p', { class: 'blad', role: 'alert' });
  const stanZapisu = el('span', { class: 'maly cichy' });
  let opisy = [];
  let zegar = 0;
  let pytanie = 0;

  function zmiana() {
    bladZapisu.textContent = '';
    stanZapisu.textContent = brudny() ? 'Niezapisane zmiany' : id ? 'Zapisane' : '';
    const test = document.getElementById('przetestuj');
    if (test) test.textContent = brudny() || !id ? 'Zapisz i przetestuj' : 'Przetestuj';
    const pl = document.getElementById('pobierz-plik');
    if (pl) pl.disabled = brudny() || !id;
    clearTimeout(zegar);
    zegar = setTimeout(opisz, 300);
  }

  async function opisz() {
    const moje = ++pytanie;
    let o;
    try { o = await wyslij('/api/opis', d); } catch (e) { o = { blad: e.message }; }
    if (moje !== pytanie) return;
    opisy = o.warianty || [];
    wymien(opisMiejsce, o.blad ? el('p', { class: 'blad' }, o.blad) : el('p', {}, o.opis));
    for (const x of edytor.querySelectorAll('[data-opis-wariantu]')) x.textContent = opisy[Number(x.dataset.opisWariantu) + 1] || '';
  }

  // Redraws after a change of structure and puts the focus back where it was.
  function rysuj(fokus) {
    const byl = fokus || document.activeElement?.id;
    wymien(edytor, formularz());
    if (byl) document.getElementById(byl)?.focus();
    zmiana();
  }

  function liczbaPole(p, wartosc, ustaw, atrybuty = {}) {
    const i = el('input', { type: 'text', inputmode: 'decimal', class: 'liczba', value: doPola(wartosc), title: p.min !== undefined && p.maks < 1e8 ? `od ${doPola(p.min)} do ${doPola(p.maks)}` : null, ...atrybuty });
    const przyjmij = () => {
      const v = naLiczbe(i.value);
      // a wrong entry goes to the server as text, which answers with the reason
      ustaw(Number.isNaN(v) ? i.value : v);
      zmiana();
    };
    i.addEventListener('input', przyjmij);
    i.addEventListener('keydown', (e) => {
      if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return;
      e.preventDefault();
      const v = naLiczbe(i.value);
      if (Number.isNaN(v)) return;
      const n = Math.min(p.maks ?? 1e9, Math.max(p.min ?? -1e9, v + (e.key === 'ArrowUp' ? 1 : -1) * (p.krok || 1)));
      i.value = doPola(n);
      przyjmij();
    });
    return i;
  }

  function parametr(p, w, baza) {
    const idp = `${baza}-${p.klucz}`;
    const v = w.ustawienia[p.klucz];
    if (p.opcje.length && Array.isArray(p.domyslna)) {
      return el('fieldset', { class: 'formacje-pole' }, el('legend', { class: 'etykieta' }, p.nazwa),
        el('div', { class: 'formacje' }, p.opcje.map(([o, nazwa], i) => wybor(nazwa, {
          id: `${idp}-${i}`, checked: v.includes(o),
          onchange: (e) => {
            const s = new Set(w.ustawienia[p.klucz]);
            if (e.target.checked) s.add(o); else s.delete(o);
            w.ustawienia[p.klucz] = p.opcje.map((x) => x[0]).filter((x) => s.has(x));
            zmiana();
          },
        }))));
    }
    if (p.opcje.length) {
      return pole(p.nazwa, el('select', { id: idp, value: v, onchange: (e) => { w.ustawienia[p.klucz] = e.target.value; zmiana(); } },
        p.opcje.map(([o, nazwa]) => el('option', { value: o }, nazwa))));
    }
    return pole(p.nazwa, liczbaPole(p, v, (x) => { w.ustawienia[p.klucz] = x; }, { id: idp }),
      p.jednostka ? el('span', { class: 'cichy' }, p.jednostka) : null);
  }

  const interwaly = (idp, v, ustaw) => el('select', { id: idp, value: v, onchange: (e) => { ustaw(e.target.value); zmiana(); } },
    katalog.interwaly.map((x) => el('option', { value: x }, x)));

  function klocekWybor(idp, rola, w, nr) {
    const nurty = [...new Set(katalog.klocki.filter((k) => k.role.includes(rola)).map((k) => k.nurt))];
    return el('select', {
      id: idp, value: w.klocek,
      onchange: (e) => {
        w.klocek = e.target.value;
        w.ustawienia = domyslne(w.klocek);
        poZmianieKlocka(d, rola, nr);
        rysuj();
      },
    }, nurty.map((n) => el('optgroup', { label: n }, katalog.klocki.filter((k) => k.nurt === n && k.role.includes(rola)).map((k) => el('option', { value: k.id }, k.nazwa)))));
  }

  function kartaWarunku(rola, nazwaRoli, w, nr) {
    const baza = `w-${rola}-${nr}`;
    const k = klocki.get(w.klocek);
    return el('div', { class: 'warunek', 'data-warunek': `${rola}-${nr}` },
      el('div', { class: 'warunek-gora' },
        el('div', { class: 'pole' }, el('span', { class: 'etykieta' }, 'Rola'), el('strong', {}, nazwaRoli)),
        el('div', { class: 'pole' }, el('span', { class: 'etykieta' }, 'Nurt'), el('span', {}, k?.nurt || '–')),
        pole('Klocek', klocekWybor(`${baza}-klocek`, rola, w, nr)),
        pole('Interwał', interwaly(`${baza}-interwal`, w.interwal, (x) => { w.interwal = x; })),
        rola === 'sygnal' ? null : el('button', {
          type: 'button', class: 'usun maly', 'aria-label': `Usuń: ${nazwaRoli} ${k?.nazwa || ''}`,
          onclick: () => { d[rola].splice(nr, 1); poUsunieciuWarunku(d, rola, nr); rysuj(`dodaj-${rola}`); },
        }, 'Usuń warunek')),
      el('div', { class: 'rzad' }, (k?.parametry || []).map((p) => parametr(p, w, baza))));
  }

  function godziny() {
    const ma = (g) => d.godziny.findIndex((x) => x[0] === g[0] && x[1] === g[1]);
    return el('fieldset', {}, el('legend', {}, 'Godziny wejścia (czas nowojorski)'),
      el('div', { class: 'przyciski' },
        el('button', { type: 'button', id: 'g-doba', 'aria-pressed': String(!d.godziny.length), onclick: () => { d.godziny = []; rysuj('g-doba'); } }, 'Cała doba'),
        GODZINY.map(([nazwa, g], i) => el('button', {
          type: 'button', id: `g-${i}`, 'aria-pressed': String(ma(g) >= 0),
          onclick: () => { if (ma(g) >= 0) d.godziny.splice(ma(g), 1); else d.godziny.push([...g]); rysuj(`g-${i}`); },
        }, nazwa)),
        el('button', { type: 'button', id: 'g-dodaj', onclick: () => { d.godziny.push(['12:00', '14:00']); rysuj(`g-od-${d.godziny.length - 1}`); } }, 'Dodaj przedział')),
      d.godziny.map((g, i) => el('div', { class: 'zmiana' },
        ['od', 'do'].map((co, j) => [
          el('label', { for: `g-${co}-${i}` }, co),
          el('input', { id: `g-${co}-${i}`, class: 'godzina', value: g[j], placeholder: '07:00', maxlength: 5, oninput: (e) => { g[j] = e.target.value.trim(); zmiana(); } }),
        ]),
        el('button', { type: 'button', class: 'maly', 'aria-label': `Usuń przedział ${g[0]}–${g[1]}`, onclick: () => { d.godziny.splice(i, 1); rysuj('g-dodaj'); } }, 'Usuń'))));
  }

  function poziom(co, etykieta, typ, mnoznik) {
    const x = d[co];
    return el('div', { class: 'rzad' },
      pole(etykieta, el('select', {
        id: `${co}-typ`, value: x.typ,
        onchange: (e) => { d[co] = e.target.value === 'sygnal' ? { typ: 'sygnal' } : { typ: typ, razy: 2 }; rysuj(); },
      }, el('option', { value: 'sygnal' }, 'według sygnału'), el('option', { value: typ }, mnoznik))),
      x.typ === 'sygnal' ? null : pole('k', liczbaPole({ min: 0.1, maks: 20, krok: 0.5 }, x.razy, (v) => { x.razy = v; }, { id: `${co}-razy` })));
  }

  function formularz() {
    return [
      el('div', { class: 'blok' },
        el('div', { class: 'pole' }, el('label', { for: 'nazwa' }, 'Nazwa strategii'),
          el('input', { id: 'nazwa', value: d.nazwa, maxlength: 120, style: 'width:100%', oninput: (e) => { d.nazwa = e.target.value; zmiana(); } })),
        el('div', { class: 'pole', style: 'margin-top:.6rem' }, el('label', { for: 'uzasadnienie' }, 'Dlaczego to ma działać? Jedno zdanie, zapisane przed testem'),
          el('textarea', { id: 'uzasadnienie', rows: 2, value: d.uzasadnienie, oninput: (e) => { d.uzasadnienie = e.target.value; zmiana(); } }))),
      el('div', { class: 'blok' },
        ROLE.map(([rola, nazwa, pomoc, dodaj]) => el('fieldset', {}, el('legend', {}, nazwa), el('p', { class: 'maly cichy' }, pomoc),
          (rola === 'sygnal' ? [d.sygnal] : d[rola]).map((w, i) => kartaWarunku(rola, nazwa, w, i)),
          dodaj ? el('button', {
            type: 'button', id: `dodaj-${rola}`,
            onclick: () => {
              d[rola].push(rola === 'kontekst' ? warunek('trend', 'D') : warunek('pin_bar', 'H1'));
              rysuj(`w-${rola}-${d[rola].length - 1}-klocek`);
            },
          }, dodaj) : null)),
        el('fieldset', {}, el('legend', {}, 'Ważność po sygnale'),
          el('p', { class: 'maly cichy' }, 'Tyle czasu (przy otwartym rynku) jest na potwierdzenie i wejście.'),
          el('div', { class: 'rzad' },
            pole('Liczba świec', liczbaPole({ min: 1, maks: 500, krok: 1 }, d.waznosc.swiece, (x) => { d.waznosc.swiece = x; }, { id: 'waznosc-swiece' })),
            pole('Interwał świec', interwaly('waznosc-interwal', d.waznosc.interwal, (x) => { d.waznosc.interwal = x; })))),
        godziny(),
        el('fieldset', {}, el('legend', {}, 'Stop loss i take profit'),
          el('div', { class: 'rzad' }, poziom('sl', 'SL', 'atr', 'k × ATR(14) od wejścia'), poziom('tp', 'TP', 'r', 'k × ryzyko')))),
      el('div', { class: 'blok' }, edytorWariantow({ d, klocki, rysuj, zmiana, liczbaPole, opisy })),
      el('div', { class: 'opis-calosci' },
        el('h2', {}, 'Cała strategia w jednym opisie'),
        opisMiejsce,
        el('div', { class: 'przyciski' },
          el('button', { type: 'button', class: 'glowny', id: 'zapisz', onclick: () => zapisz(id) }, 'Zapisz'),
          el('button', { type: 'button', id: 'zapisz-nowa', disabled: !id, onclick: () => zapisz(null) }, 'Zapisz jako nową'),
          el('button', { type: 'button', id: 'przetestuj', onclick: przetestuj }, 'Przetestuj'),
          el('button', { type: 'button', id: 'pobierz-plik', onclick: () => { location.href = `/api/strategie/${id}/plik`; } }, 'Pobierz plik'),
          el('button', { type: 'button', id: 'usun', disabled: !id, onclick: kasuj }, 'Usuń'),
          stanZapisu),
        bladZapisu),
    ];
  }

  async function zapisz(stare) {
    try {
      const o = await wyslij('/api/strategie', { id: stare, definicja: d });
      id = o.id;
      zapisane = JSON.stringify(d);
      ctx.zastap(`#/strategie/${id}`);
      strategie = await pobierz('/api/strategie');
      rysujListe();
      rysuj('zapisz');
      ogloś('Strategia zapisana.');
      return true;
    } catch (e) {
      // the same reason may already stand in the description right above
      bladZapisu.textContent = opisMiejsce.textContent === e.message ? 'Nie zapisano. Powód jest wyżej.' : e.message;
      return false;
    }
  }

  async function przetestuj() {
    if ((brudny() || !id) && !await zapisz(id)) return;
    location.hash = `#/test/${id}`;
  }

  async function kasuj() {
    if (!await potwierdz('Usunąć strategię?', `„${d.nazwa}” zniknie z listy. Wyniki testów i licznik prób zostają.`, 'Usuń strategię')) return;
    try {
      await usun(`/api/strategie/${id}`);
      zapisane = JSON.stringify(d);
      location.hash = '#/strategie';
      if (!wybrana) { strategie = await pobierz('/api/strategie'); wczytajDo(strategie.find((s) => !s.blad)?.id); }
    } catch (e) { bladZapisu.textContent = e.message; }
  }

  function ostatni(s) {
    if (!s.ostatni) return el('div', { class: 'maly cichy' }, 'Jeszcze nie testowana.');
    const n = naglowki.find((w) => w.id === s.ostatni.wynik)?.strategie.findIndex((x) => x.nazwa === s.definicja.nazwa) ?? 0;
    return el('div', { class: 'maly' }, 'Ostatni werdykt: ', el('a', { href: `#/wynik/${s.ostatni.wynik}/${Math.max(0, n)}` }, s.ostatni.werdykt));
  }

  function rysujListe() {
    wymien(listaMiejsce, strategie.map((s) => el('li', { class: s.id === id ? 'wybrana' : null },
      s.blad ? el('p', { class: 'blad' }, s.blad) : [
        el('a', { class: 'nazwa', href: `#/strategie/${s.id}`, 'aria-current': s.id === id ? 'true' : null }, s.definicja.nazwa),
        el('div', { class: 'maly cichy skrot-opisu', title: s.opis }, s.opis),
        ostatni(s),
      ])));
  }

  function wczytajDo(ktora) {
    const s = strategie.find((x) => x.id === ktora && !x.blad);
    id = s?.id ?? null;
    d = s ? pelna(s.definicja) : nowa();
    zapisane = JSON.stringify(d);
    opisy = s?.warianty || [];
    rysujListe();
    rysuj();
  }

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
      if (o.blad) throw new Error(o.blad);
      if (brudny() && !await potwierdz('Porzucić niezapisane zmiany?', 'Wczytanie pliku zastąpi to, co jest w edytorze.', 'Wczytaj plik')) return;
      id = null;
      d = pelna(x);
      zapisane = '';
      rysujListe();
      rysuj('nazwa');
      ogloś('Wczytano plik. Zapisz, żeby trafił na listę.');
    } catch (e) {
      bladPliku.textContent = e instanceof SyntaxError ? 'To nie jest plik strategii z tego programu.' : e.message;
    }
  });

  wymien(miejsce,
    el('h1', {}, 'Strategie'),
    el('div', { class: 'strategie' },
      el('div', { class: 'blok lista-kolumna' },
        el('div', { class: 'przyciski' },
          el('a', { class: 'przycisk', href: '#/strategie/nowa', id: 'nowa' }, 'Nowa strategia'),
          el('button', { type: 'button', onclick: () => plik.click() }, 'Wczytaj z pliku'), plik),
        bladPliku,
        strategie.length ? listaMiejsce : el('p', { class: 'pusto' }, 'Nie ma jeszcze żadnej strategii. Ułóż ją obok i zapisz.')),
      edytor));

  if (wybrana === 'nowa') { rysujListe(); rysuj('nazwa'); zapisane = JSON.stringify(d); zmiana(); }
  else wczytajDo(wybrana || strategie.find((s) => !s.blad)?.id);

  return { brudny, zamknij: () => clearTimeout(zegar) };
}
