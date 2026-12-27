import { pobierz, wyslij } from '../api.js';
import { el, pole, wybor, wymien, laduje } from '../dom.js';
import { liczba, czas, naLiczbe, doPola, dzienIso, odmien } from '../format.js';

// what was chosen stays when the user looks at another screen and comes back
const pamiec = { strategie: new Set(), pary: null, od: null, do: null, koszty: null, warianty: false };

export async function pokaz(miejsce, [wskazana], ctx) {
  wymien(miejsce, laduje('ustawienia testu'));
  const [ust, lista] = await Promise.all([pobierz('/api/test'), pobierz('/api/strategie')]);
  const dobre = lista.filter((s) => !s.blad);
  const probny = ctx.stan?.probny;

  if (wskazana) pamiec.strategie = new Set([wskazana]);
  pamiec.pary ??= new Set(ust.pary.filter((p) => p.sa_dane).map((p) => p.para));
  pamiec.od ??= ust.zakres.od;
  pamiec.do ??= ust.zakres.do;
  pamiec.koszty ??= structuredClone(ust.koszty);

  const blad = el('p', { class: 'blad', role: 'alert' });
  const postep = el('div', { 'aria-live': 'polite' });
  const podsumowanie = el('p', { class: 'maly cichy' });
  const start = el('button', { type: 'button', class: 'glowny', id: 'start', onclick: rozpocznij }, 'Uruchom test');
  let moja = null;

  const wybrane = () => dobre.filter((s) => pamiec.strategie.has(s.id));

  function licz() {
    const w = wybrane();
    const zWariantami = w.some((s) => s.definicja.warianty.length);
    const przelacznik = document.getElementById('warianty');
    if (przelacznik) przelacznik.disabled = !zWariantami;
    const n = w.reduce((a, s) => a + 1 + (pamiec.warianty ? s.definicja.warianty.length : 0), 0);
    podsumowanie.textContent = w.length
      ? `Uruchomisz ${liczba(n)} ${odmien(n, 'wariant', 'warianty', 'wariantów')} (${liczba(w.length)} ${odmien(w.length, 'strategię', 'strategie', 'strategii')}) na ${liczba(pamiec.pary.size)} ${pamiec.pary.size === 1 ? 'parze' : 'parach'}. Program policzy też wersje kontrolne.`
      : 'Zaznacz co najmniej jedną strategię.';
  }

  const kosztPole = (etykieta, id, wartosc, ustaw) => pole(etykieta,
    el('input', { id, class: 'liczba', inputmode: 'decimal', value: doPola(wartosc), oninput: (e) => { const v = naLiczbe(e.target.value); ustaw(Number.isNaN(v) ? e.target.value : v); } }),
    el('span', { class: 'cichy' }, 'pips'));
  const kosztyMiejsce = el('div', {});
  function koszty() {
    const k = pamiec.koszty;
    wymien(kosztyMiejsce, el('div', { class: 'rzad' }, Object.entries(k.spread).map(([p, v]) => kosztPole(`Spread ${p}`, `spread-${p}`, v, (x) => { k.spread[p] = x; }))),
      el('div', { class: 'rzad', style: 'margin-top:.6rem' },
        kosztPole('Poślizg', 'poslizg', k.poslizg, (x) => { k.poslizg = x; }),
        kosztPole('Swap za noc', 'swap', k.swap, (x) => { k.swap = x; })));
  }
  koszty();

  function data(co, etykieta) {
    return pole(etykieta, el('input', {
      type: 'date', id: `data-${co}`, value: pamiec[co], min: ust.zakres.min, max: ust.zakres.maks,
      onchange: (e) => { pamiec[co] = e.target.value; },
    }));
  }
  const wyjasnienie = probny
    ? `Tryb próbny ma sztuczne ceny tylko od ${dzienIso(ust.zakres.min)} do ${dzienIso(ust.zakres.maks)}.`
    : `Zakres kończy się domyślnie ${dzienIso(ust.zakres.do)}, bo od ${dzienIso(ust.zakres.skazone_od)} ceny u dostawcy mają błędy, a ostatnie trzy lata (po ${dzienIso(ust.zakres.maks)}) są zamknięte w sejfie na końcowe sprawdzenie.`;

  async function rozpocznij() {
    blad.textContent = '';
    start.disabled = true;
    try {
      const k = pamiec.koszty;
      const p = await wyslij('/api/test', {
        strategie: wybrane().map((s) => s.definicja), pary: [...pamiec.pary], od: pamiec.od, do: pamiec.do,
        koszty: k, warianty: pamiec.warianty && wybrane().some((s) => s.definicja.warianty.length),
      });
      moja = p.od;
      await ctx.odswiez();
    } catch (e) {
      blad.textContent = e.message;
      start.disabled = false;
    }
  }

  ctx.naStan((p) => {
    const trwa = p.stan === 'trwa';
    start.disabled = trwa;
    if (moja && p.od === moja && p.stan === 'gotowe') { location.hash = `#/wynik/${p.wynik}/0`; return; }
    if (trwa) {
      wymien(postep, el('p', {}, el('strong', {}, p.rodzaj === 'test' ? 'Test trwa. ' : `Trwa inna praca: ${p.opis}. `),
        `${p.etap} · ${liczba(Math.round(p.udzial * 100))}% · ${czas(p.sekundy)}`),
      el('button', { type: 'button', id: 'przerwij-test', onclick: (e) => { e.target.disabled = true; wyslij('/api/praca/przerwij').catch((x) => { blad.textContent = x.message; }); } }, 'Przerwij'));
    } else if (moja && p.od === moja) {
      wymien(postep, el('p', { class: p.stan === 'blad' ? 'blad' : '' }, p.stan === 'przerwane' ? 'Test przerwany. Policzone próby zostały w liczniku.' : p.komunikat));
    } else wymien(postep);
  });

  const bezDanych = ust.pary.filter((p) => !p.sa_dane);
  wymien(miejsce,
    el('h1', {}, 'Test'),
    dobre.length ? null : el('p', { class: 'pusto' }, 'Nie ma jeszcze żadnej strategii. ', el('a', { href: '#/strategie/nowa' }, 'Ułóż pierwszą na ekranie „Strategie”'), '.'),
    el('div', { class: 'dwie' },
      el('div', { class: 'blok' },
        el('fieldset', {}, el('legend', {}, 'Strategie'),
          dobre.map((s) => wybor([s.definicja.nazwa, el('span', { class: 'cichy maly' }, s.definicja.warianty.length ? ` · wariantów: ${s.definicja.warianty.length}` : ' · bez wariantów')], {
            id: `strategia-${s.id}`, checked: pamiec.strategie.has(s.id),
            onchange: (e) => { if (e.target.checked) pamiec.strategie.add(s.id); else pamiec.strategie.delete(s.id); licz(); },
          }))),
        el('fieldset', {}, el('legend', {}, 'Warianty'),
          wybor('Sprawdź też warianty', { id: 'warianty', checked: pamiec.warianty, onchange: (e) => { pamiec.warianty = e.target.checked; licz(); } }),
          el('p', { class: 'maly cichy' }, `Pierwsze ${ust.lata_nauki} lata służą wtedy tylko do nauki: na nich program wybiera wariant, a wynik liczy od następnego roku.`)),
        el('fieldset', {}, el('legend', {}, 'Pary'),
          el('div', { class: 'formacje' }, ust.pary.map((p) => wybor(p.sa_dane ? p.para : `${p.para} (brak danych)`, {
            id: `para-${p.para}`, checked: pamiec.pary.has(p.para), disabled: !p.sa_dane,
            onchange: (e) => { if (e.target.checked) pamiec.pary.add(p.para); else pamiec.pary.delete(p.para); licz(); },
          }))),
          bezDanych.length ? el('p', {}, 'Dla części par nie ma jeszcze cen. ', el('a', { href: '#/dane' }, 'Pobierz je na ekranie „Dane”'), '.') : null),
        el('fieldset', {}, el('legend', {}, 'Zakres dat'),
          el('div', { class: 'rzad' }, data('od', 'Od'), data('do', 'Do'),
            el('button', { type: 'button', class: 'maly', onclick: () => { pamiec.od = ust.zakres.od; pamiec.do = ust.zakres.do; document.getElementById('data-od').value = pamiec.od; document.getElementById('data-do').value = pamiec.do; } }, 'Cały zakres')),
          el('p', { class: 'maly cichy' }, wyjasnienie))),
      el('div', {},
        el('div', { class: 'blok' },
          el('h2', {}, 'Koszty'),
          el('p', { class: 'maly cichy' }, 'To założenia, a nie dane Twojego brokera. Koszty są zawsze włączone.'),
          kosztyMiejsce,
          el('p', {}, el('button', { type: 'button', class: 'maly', onclick: () => { pamiec.koszty = structuredClone(ust.koszty); koszty(); } }, 'Przywróć domyślne'))),
        el('div', { class: 'blok' },
          el('h2', {}, 'Start'),
          podsumowanie,
          el('p', {}, 'Każdy uruchomiony wariant zostaje w liczniku prób na zawsze, także gdy przerwiesz test.'),
          start, blad, postep))));
  licz();
  if (ctx.stan?.praca) for (const f of ctx.sluchacze) f(ctx.stan.praca, false);
}
