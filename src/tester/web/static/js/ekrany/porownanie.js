import { pobierz } from '../api.js';
import { el, wybor, wymien, laduje } from '../dom.js';
import { liczba, r, procent, przedzial, chwila } from '../format.js';
import { krzywe, legenda, przedzialObraz, osPrzedzialu, zakresOsi } from '../wykresy.js';
import { znak, opisDanych } from './wynik.js';

const KOLORY = ['var(--seria1)', 'var(--seria2)', 'var(--seria3)'];
const wybrane = new Set();
const naWykresie = new Map(); // key -> colour slot; a strategy keeps its colour while it is drawn

export async function pokaz(miejsce) {
  wymien(miejsce, laduje('wyniki do porównania'));
  const wyniki = await pobierz('/api/wyniki');
  const wszystkie = new Map(wyniki.flatMap((w) => w.strategie.map((s, nr) => [`${w.id}/${nr}`, { w, s, nr }])));
  for (const k of wybrane) if (!wszystkie.has(k)) { wybrane.delete(k); naWykresie.delete(k); }
  const pelne = new Map();
  const tabela = el('div', {});
  const wykres = el('div', {});
  let pytanie = 0;

  const wolny = () => [0, 1, 2].find((i) => ![...naWykresie.values()].includes(i));

  async function rysuj(fokus) {
    const moje = ++pytanie;
    if (!wybrane.size) {
      wymien(tabela, el('p', { class: 'pusto' }, 'Zaznacz co najmniej jedną strategię z listy po lewej, najlepiej dwie lub więcej.'));
      wymien(wykres);
      return;
    }
    const klucze = [...wszystkie.keys()].filter((k) => wybrane.has(k));
    try {
      await Promise.all(klucze.map(async (k) => {
        if (pelne.has(k)) return;
        const { w, nr } = wszystkie.get(k);
        const [x, t] = await Promise.all([pobierz(`/api/wyniki/${w.id}`), pobierz(`/api/wyniki/${w.id}/${nr}/transakcje`)]);
        pelne.set(k, { x, s: x.strategie[nr], t });
      }));
    } catch (e) {
      if (moje === pytanie) wymien(tabela, el('p', { class: 'blad', role: 'alert' }, e.message));
      return;
    }
    if (moje !== pytanie) return;
    const os = zakresOsi(klucze.map((k) => pelne.get(k).s.przedzial));
    const th = (n, l, a) => el('th', { scope: 'col', class: l ? 'l' : null, ...a }, n);
    const rozneDane = new Set(klucze.map((k) => { const { x } = pelne.get(k); return `${x.dane}|${x.zakres.od}|${x.zakres.do}|${x.zakres.pary}|${JSON.stringify(x.koszty)}`; })).size > 1;
    wymien(tabela,
      rozneDane ? el('p', { class: 'maly' }, el('strong', {}, 'Uwaga: '), 'te wyniki różnią się zakresem, parami, kosztami albo danymi, więc nie porównują się jeden do jednego.') : null,
      el('div', { class: 'przewijane' }, el('table', { id: 'tabela-porownania' },
        el('thead', {}, el('tr', {}, th('Strategia'), th('Werdykt'), th('Transakcji', 1), th('Średnio', 1),
          th(['Przedział 95%', osPrzedzialu(os)], 0, { style: 'width:22%;min-width:10rem' }),
          th('Suma', 1), th('Obsunięcie', 1), th('Losowe gorsze', 1), th('p Holma', 1), th('Prób', 1), th('Na wykresie'))),
        el('tbody', {}, klucze.map((k) => {
          const { s, x } = pelne.get(k);
          const { w, nr } = wszystkie.get(k);
          return el('tr', {},
            el('td', { style: 'min-width:10rem;overflow-wrap:anywhere' }, el('a', { href: `#/wynik/${w.id}/${nr}` }, s.nazwa), el('div', { class: 'cichy maly' }, `${chwila(w.kiedy)} · ${x.zakres.pary.length === 5 ? 'wszystkie pary' : x.zakres.pary.join(', ')}`)),
            el('td', { style: 'white-space:nowrap' }, znak(s.werdykt), s.werdykt),
            el('td', { class: 'l' }, liczba(s.n)),
            el('td', { class: 'l' }, r(s.srednia)),
            el('td', { title: przedzial(s.przedzial.od, s.przedzial.do) }, przedzialObraz(s.przedzial, os)),
            el('td', { class: 'l' }, r(s.suma, 1)),
            el('td', { class: 'l' }, r(s.n ? -s.obsuniecie : null, 1)),
            el('td', { class: 'l' }, procent(s.losowe.lepsza_od)),
            el('td', { class: 'l' }, s.n ? liczba(s.p_holm, 3) : '–'),
            el('td', { class: 'l' }, liczba(x.proby)),
            el('td', {}, el('input', {
              type: 'checkbox', id: `wykres-${k}`, 'aria-label': `Pokaż na wykresie: ${s.nazwa}, ${chwila(w.kiedy)}`, checked: naWykresie.has(k),
              disabled: !naWykresie.has(k) && naWykresie.size >= 3,
              onchange: (e) => { if (e.target.checked) naWykresie.set(k, wolny()); else naWykresie.delete(k); rysuj(e.target.id); },
            })));
        })))));
    const serie = klucze.filter((k) => naWykresie.has(k)).map((k) => {
      const { s, t } = pelne.get(k);
      return { nazwa: `${s.nazwa} (${chwila(wszystkie.get(k).w.kiedy)})`, kolor: KOLORY[naWykresie.get(k)], t: t.wyjscie_t || [], r: t.r || [] };
    });
    wymien(wykres, el('h2', { style: 'margin-top:1rem' }, 'Krzywe wyniku'), el('p', { class: 'maly cichy' }, 'Najwyżej trzy naraz. Wybór w kolumnie „Na wykresie”.'),
      serie.length ? [legenda(serie), krzywe(serie, { opis: 'Porównanie wyniku narastająco w R.' })] : el('p', { class: 'pusto' }, 'Zaznacz strategię w kolumnie „Na wykresie”.'));
    if (fokus) document.getElementById(fokus)?.focus();
  }

  if (!wyniki.length) {
    wymien(miejsce, el('h1', {}, 'Porównanie'), el('p', { class: 'pusto' }, 'Nie ma jeszcze wyników do porównania. ', el('a', { href: '#/test' }, 'Uruchom test'), '.'));
    return {};
  }
  wymien(miejsce, el('h1', {}, 'Porównanie'), el('div', { class: 'strategie' },
    el('fieldset', { class: 'blok lista-kolumna' }, el('legend', { class: 'sr' }, 'Strategie z wyników'),
      [...wszystkie].map(([k, { w, s }]) => wybor([s.nazwa, el('span', { class: 'cichy maly', style: 'display:block' }, `${chwila(w.kiedy)} · ${s.werdykt} · ${opisDanych(w.dane)}`)], {
        id: `por-${k}`, checked: wybrane.has(k),
        onchange: (e) => {
          if (e.target.checked) { wybrane.add(k); if (naWykresie.size < 3) naWykresie.set(k, wolny()); }
          else { wybrane.delete(k); naWykresie.delete(k); }
          rysuj();
        },
      }))),
    el('div', { class: 'blok' }, tabela, wykres)));
  rysuj();
  return {};
}
