import { pobierz } from '../api.js';
import { el, wybor, wymien, pole } from '../dom.js';
import { chwila, liczba, przedzial } from '../format.js';
import { krzywe, legenda, przedzialObraz, osPrzedzialu, zakresOsi } from '../wykresy.js';
import { MIARY, WERDYKTY, znak, opisDanych } from '../miary.js';
import { wspomnij, zapamietaj } from '../pamiec.js';
import { ramkaBledu, nieczytelne } from '../bledy.js';
import { pasuje } from '../szukaj.js';
import { podobienstwo } from './podobienstwo.js';

const KOLORY = ['var(--seria1)', 'var(--seria2)', 'var(--seria3)'];
const GLOWNE = [['transakcji', 'Transakcji'], ['srednia', 'Średni wynik'], ['przedzial'], ['suma', 'Suma'], ['obsuniecie', 'Obsunięcie'], ['losowe', 'Lepsza od losowych']];
const STATYSTYKA = ['holm', 'dsr', 'prob', 'drozej', 'straty', 'czekanie', 'tempo'];
const KOLEJNOSC = [
  ['nowe', 'od najnowszych', (a, b) => (b.w.kiedy || 0) - (a.w.kiedy || 0) || a.nr - b.nr],
  ['srednia', 'od najlepszego średniego wyniku', (a, b) => (b.s.srednia ?? -Infinity) - (a.s.srednia ?? -Infinity)],
  ['nazwa', 'według nazwy', (a, b) => a.s.nazwa.localeCompare(b.s.nazwa, 'pl')],
  ['werdykt', 'według werdyktu', (a, b) => WERDYKTY.indexOf(a.s.werdykt) - WERDYKTY.indexOf(b.s.werdykt)],
];

export async function pokaz(miejsce, _, ctx) {
  const { wyniki, nieczytelne: zle } = await pobierz('/api/wyniki');
  ctx.wstaw();
  const wszystkie = new Map(wyniki.flatMap((w) => w.strategie.map((s, nr) => [`${w.id}/${nr}`, { w, s, nr }])));
  const z = wspomnij('porownanie') || {};
  const wybrane = new Set((z.wybrane || []).filter((k) => wszystkie.has(k)));
  // key -> colour slot; a strategy keeps its colour while it is drawn
  const naWykresie = new Map((z.naWykresie || []).filter(([k]) => wybrane.has(k)));
  let kolejnosc = KOLEJNOSC.some((k) => k[0] === z.kolejnosc) ? z.kolejnosc : 'nowe';
  let statystykaOtwarta = false;
  const pelne = new Map();
  const tabela = el('div', {});
  const wykres = el('div', {});
  const razem = podobienstwo(ctx);
  const listaMiejsce = el('div', {});
  let pytanie = 0;

  const zapisz = () => zapamietaj('porownanie', { wybrane: [...wybrane], naWykresie: [...naWykresie], kolejnosc });
  const wolny = () => [0, 1, 2].find((i) => ![...naWykresie.values()].includes(i));
  const opis = ({ w }) => `${chwila(w.kiedy)} · ${w.zakres.pary.length === 5 ? 'wszystkie pary' : w.zakres.pary.join(', ')}`;

  async function rysuj(fokus) {
    const moje = ++pytanie;
    if (!wybrane.size) {
      wymien(tabela, el('p', { class: 'pusto' }, 'Zaznacz na liście co najmniej jedną strategię, najlepiej dwie lub więcej.'));
      razem.pokaz([]);
      wymien(wykres);
      return;
    }
    const klucze = [...wszystkie.keys()].filter((k) => wybrane.has(k));
    const niewczytane = [];
    await Promise.all(klucze.map(async (k) => {
      if (pelne.has(k)) return;
      const { w, nr } = wszystkie.get(k);
      try {
        const [x, t] = await Promise.all([pobierz(`/api/wyniki/${w.id}`), pobierz(`/api/wyniki/${w.id}/${nr}/transakcje`)]);
        pelne.set(k, { x, s: x.strategie[nr], t });
      } catch (e) { niewczytane.push([k, e]); }
    }));
    if (moje !== pytanie || !ctx.zywy()) return;
    const dobre = klucze.filter((k) => pelne.has(k));
    // one bad file must not hide the others
    const bledy = niewczytane.map(([k, e]) => ramkaBledu(e, { wstep: `Nie wczytano: ${wszystkie.get(k).s.nazwa}, ${opis(wszystkie.get(k))}.`, ponow: () => rysuj(), folder: 'wyniki' }));
    razem.pokaz(dobre.map((k) => { const { w, nr, s } = wszystkie.get(k); return { wynik: w.id, nr, nazwa: s.nazwa, kiedy: w.kiedy }; }));
    if (!dobre.length) { wymien(tabela, bledy); wymien(wykres); return; }
    const os = zakresOsi(dobre.map((k) => pelne.get(k).s.przedzial));
    const th = (n, l, a) => el('th', { scope: 'col', class: l ? 'l' : null, ...a }, n);
    const rozneDane = new Set(dobre.map((k) => { const { x } = pelne.get(k); return `${x.dane}|${x.zakres.od}|${x.zakres.do}|${x.zakres.pary}|${JSON.stringify(x.koszty)}`; })).size > 1;
    const nazwa = (k, werdykt) => { const { w, nr, s } = wszystkie.get(k); return el('td', { class: 'nazwa-wyniku' }, el('a', { href: `#/wynik/${w.id}/${nr}` }, s.nazwa), werdykt ? el('div', {}, znak(s.werdykt), s.werdykt) : null, el('div', { class: 'cichy maly' }, opis(wszystkie.get(k)))); };
    const szczegoly = el('details', { id: 'statystyka', open: statystykaOtwarta, ontoggle: (e) => { statystykaOtwarta = e.target.open; } }, el('summary', {}, 'Szczegóły statystyczne'),
      el('div', { class: 'przewijane' }, el('table', {},
        el('thead', {}, el('tr', {}, th('Strategia'), STATYSTYKA.map((m) => th(MIARY[m].nazwa, 1, { class: 'l lamany' })))),
        el('tbody', {}, dobre.map((k) => { const { s, x } = pelne.get(k); return el('tr', {}, nazwa(k), STATYSTYKA.map((m) => el('td', { class: 'l' }, MIARY[m].pokaz(s, x)))); })))));
    wymien(tabela, bledy,
      rozneDane ? el('p', { class: 'maly', id: 'rozne-dane' }, el('strong', {}, 'Uwaga: '), 'te wyniki różnią się zakresem, parami, kosztami albo danymi, więc nie porównują się jeden do jednego.') : null,
      el('div', { class: 'przewijane' }, el('table', { id: 'tabela-porownania' },
        el('thead', {}, el('tr', {}, th('Na wykresie', 0, { class: 'lamany waski' }), th('Strategia i werdykt'),
          GLOWNE.map(([m, n]) => (m === 'przedzial' ? th([MIARY.przedzial.nazwa, osPrzedzialu(os)], 0, { class: 'kolumna-przedzialu' }) : th(n, 1, { class: 'l lamany' }))))),
        el('tbody', {}, dobre.map((k) => {
          const { s, x } = pelne.get(k);
          return el('tr', {},
            el('td', { class: 'na-wykresie' }, el('input', {
              type: 'checkbox', id: `wykres-${k}`, 'aria-label': `Pokaż na wykresie: ${s.nazwa}, ${chwila(wszystkie.get(k).w.kiedy)}`, checked: naWykresie.has(k),
              disabled: !naWykresie.has(k) && naWykresie.size >= KOLORY.length,
              title: !naWykresie.has(k) && naWykresie.size >= KOLORY.length ? 'Na wykresie są już trzy' : null,
              onchange: (e) => { if (e.target.checked) naWykresie.set(k, wolny()); else naWykresie.delete(k); zapisz(); rysuj(e.target.id); },
            }), naWykresie.has(k) ? el('span', { class: 'kreska', style: `background:${KOLORY[naWykresie.get(k)]}`, 'aria-hidden': 'true' }) : null),
            nazwa(k, true),
            GLOWNE.map(([m]) => (m === 'przedzial' ? el('td', { title: przedzial(s.przedzial.od, s.przedzial.do) }, przedzialObraz(s.przedzial, os)) : el('td', { class: 'l' }, MIARY[m].pokaz(s, x)))));
        })))),
      szczegoly);
    const serie = dobre.filter((k) => naWykresie.has(k)).map((k) => {
      const { s, t } = pelne.get(k);
      return { nazwa: `${s.nazwa} (${chwila(wszystkie.get(k).w.kiedy)})`, krotka: s.nazwa, kolor: KOLORY[naWykresie.get(k)], t: t.wyjscie_t || [], r: t.r || [] };
    });
    wymien(wykres, el('h2', { style: 'margin-top:1rem' }, 'Krzywe wyniku'), el('p', { class: 'maly cichy' }, 'Najwyżej trzy naraz. Wybór w kolumnie „Na wykresie”.'),
      serie.length ? [legenda(serie), krzywe(serie, { opis: 'Porównanie wyniku narastająco w R.' })] : el('p', { class: 'pusto' }, 'Zaznacz strategię w kolumnie „Na wykresie”.'));
    if (fokus) document.getElementById(fokus)?.focus();
  }

  const szukaj = el('input', { type: 'search', id: 'szukaj-porownania', autocomplete: 'off', placeholder: 'nazwa, para albo data', oninput: () => lista() });
  const ukryteWybor = wybor('Pokaż ukryte', { id: 'por-ukryte', onchange: () => lista() });
  const wyczysc = el('button', { type: 'button', class: 'maly', id: 'odznacz-wszystkie', onclick: () => {
    const przed = { wybrane: [...wybrane], naWykresie: [...naWykresie] };
    wybrane.clear();
    naWykresie.clear();
    zapisz(); lista(); rysuj();
    wymien(stanWyboru, 'Odznaczono wszystkie. ', el('button', { type: 'button', class: 'maly', id: 'cofnij-odznaczenie', onclick: () => {
      for (const k of przed.wybrane) wybrane.add(k);
      for (const [k, v] of przed.naWykresie) naWykresie.set(k, v);
      zapisz(); lista(); rysuj(); szukaj.focus();
    } }, 'Cofnij'));
    document.getElementById('cofnij-odznaczenie').focus();
  } }, 'Odznacz wszystkie');
  const stanWyboru = el('p', { class: 'maly', role: 'status' });

  function lista() {
    const ukryte = ukryteWybor.querySelector('input').checked;
    // what is chosen stays on the list, also when it is hidden or does not match the search
    const pozycje = [...wszystkie].filter(([k, { w, s }]) => wybrane.has(k) || ((ukryte || !w.ukryty) && pasuje(szukaj.value, s.nazwa, w.zakres.pary.join(' '), chwila(w.kiedy), s.werdykt)));
    pozycje.sort(([, a], [, b]) => KOLEJNOSC.find((x) => x[0] === kolejnosc)[2](a, b));
    ukryteWybor.hidden = !wyniki.some((w) => w.ukryty);
    wyczysc.hidden = wybrane.size === 0;
    wymien(stanWyboru, wybrane.size ? `Zaznaczone: ${liczba(wybrane.size)}` : '');
    wymien(listaMiejsce, pozycje.length ? pozycje.map(([k, x]) => wybor([x.s.nazwa, el('span', { class: 'cichy maly druga-linia' }, `${opis(x)} · ${x.s.werdykt}${x.w.dane === 'syntetyczne' && !ctx.stan?.probny ? ` · ${opisDanych(x.w.dane)}` : ''}${x.w.ukryty ? ' · ukryty' : ''}`)], {
      id: `por-${k}`, checked: wybrane.has(k),
      onchange: (e) => {
        if (e.target.checked) { wybrane.add(k); if (naWykresie.size < KOLORY.length) naWykresie.set(k, wolny()); }
        else { wybrane.delete(k); naWykresie.delete(k); }
        zapisz();
        wyczysc.hidden = wybrane.size === 0;
        wymien(stanWyboru, wybrane.size ? `Zaznaczone: ${liczba(wybrane.size)}` : '');
        rysuj();
      },
    })) : el('p', { class: 'cichy' }, 'Nic nie pasuje do wyszukiwania.'));
  }

  const zlePliki = nieczytelne(zle, { co: 'wyniki', jeden: 'Nie wczytano 1 wyniku.', wiele: 'Nie wczytano wyników', uwaga: 'Pozostałe działają.' });
  if (!wyniki.length) {
    wymien(miejsce, el('h1', { tabindex: -1 }, 'Porównanie'), zlePliki, el('p', { class: 'pusto' }, 'Nie ma jeszcze wyników do porównania. ', el('a', { href: '#/test' }, 'Uruchom test'), '.'));
    return {};
  }
  wymien(miejsce, el('h1', { tabindex: -1 }, 'Porównanie'), zlePliki, el('div', { class: 'strategie waska-lista' },
    el('div', { class: 'blok lista-kolumna' },
      pole('Szukaj', szukaj),
      pole('Kolejność', el('select', { id: 'kolejnosc', value: kolejnosc, onchange: (e) => { kolejnosc = e.target.value; zapisz(); lista(); } }, KOLEJNOSC.map(([k, n]) => el('option', { value: k }, n)))),
      ukryteWybor, el('div', { class: 'przyciski' }, stanWyboru, wyczysc),
      el('fieldset', {}, el('legend', { class: 'sr' }, 'Strategie z wyników'), listaMiejsce)),
    el('div', { class: 'blok' }, tabela, razem.wezel, wykres)));
  lista();
  await rysuj();
  return {};
}
