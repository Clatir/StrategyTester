import { pobierz, wyslij } from '../api.js';
import { el, pole, wybor, wymien, raz, bladPola, wWidoku } from '../dom.js';
import { liczba, naLiczbe, naDate, doPola, dzienIso, przesunDzien, odmien, strategii, wariantow, dlugo } from '../format.js';
import { wspomnij, zapamietaj } from '../pamiec.js';
import { panelPostepu, wstawPanel } from '../postep.js';
import { pasuje, wedlugNurtu } from '../szukaj.js';

const NAJWYZSZY_KOSZT = 50;
const NAJMNIEJSZY_SPREAD = 0.1;
const zlyKoszt = (od) => `Wpisz liczbę od ${doPola(od)} do ${NAJWYZSZY_KOSZT}, np. 1,2.`;
const dobryKoszt = (v, od) => typeof v === 'number' && Number.isFinite(v) && v >= od && v <= NAJWYZSZY_KOSZT;
let moja = 0; // start time of the job that this screen has started; it outlives a visit to another screen
let powtorka = '';

/** Fills the screen with the settings of an old result. */
export function powtorz({ strategie, pary, wszystkiePary, od, do_, koszty, warianty, uwaga }) {
  zapamietaj('test', { strategie, odznaczone: wszystkiePary.filter((p) => !pary.includes(p)), od, do: do_, koszty, warianty });
  powtorka = uwaga;
  location.hash = '#/test';
}

export async function pokaz(miejsce, [wskazana], ctx) {
  const [ust, lista, katalog] = await Promise.all([pobierz('/api/test'), pobierz('/api/strategie'), pobierz('/api/klocki')]);
  const najwyzej = katalog.limity?.strategie ?? Infinity;
  ctx.wstaw();
  const dobre = lista.filter((s) => s.definicja);
  const probny = !ust.zakres.skazone_od; // the bar with the state of the program can be late or broken
  const domyslne = { od: ust.zakres.od, do: ust.zakres.do, koszty: ust.koszty };

  const z = wspomnij('test') || {};
  // Pairs are remembered as the ones taken off: a pair whose prices come later is then chosen by itself.
  const odznaczone = new Set(z.odznaczone || []);
  const ostatnia = wspomnij('ostatnia_strategia');
  const w = {
    strategie: new Set((wskazana ? [wskazana] : z.strategie || (ostatnia ? [ostatnia] : [])).filter((x) => dobre.some((s) => s.id === x))),
    od: z.od || domyslne.od, do: z.do || domyslne.do,
    koszty: { ...structuredClone(domyslne.koszty), ...structuredClone(z.koszty || {}) },
    warianty: Boolean(z.warianty),
  };
  w.koszty.spread = { ...domyslne.koszty.spread, ...w.koszty.spread };

  const wybrane = () => dobre.filter((s) => w.strategie.has(s.id));
  const pary = () => ust.pary.filter((p) => p.sa_dane && !odznaczone.has(p.para)).map((p) => p.para);
  const zWariantami = () => wybrane().some((s) => s.definicja.warianty.length);
  const zlecenie = () => ({
    strategie: wybrane().map((s) => s.definicja), pary: pary(), od: w.od, do: w.do, koszty: w.koszty, warianty: w.warianty && zWariantami(),
  });

  const blad = el('p', { class: 'blad', role: 'alert' });
  const postep = el('div', { id: 'postep-testu' });
  const podsumowanie = el('div', { id: 'podsumowanie', 'aria-live': 'polite' });
  const powod = el('p', { class: 'maly cichy', id: 'powod-startu' });
  const start = el('button', { type: 'button', class: 'glowny', id: 'start', title: 'Ctrl+Enter', 'aria-describedby': 'powod-startu', onclick: raz(rozpocznij) }, 'Uruchom test');
  const formularz = el('div', {});
  let zegar = 0;
  let pytanie = 0;
  let trwa = false;
  let zServera = ''; // a reason that only the program knows

  // --- what is wrong, and what the test will do

  function powodStartu() {
    if (trwa) return 'Poczekaj, aż skończy się trwająca praca, albo ją przerwij.';
    if (!ust.pary.some((p) => p.sa_dane)) return 'Najpierw pobierz ceny na ekranie „Dane”.';
    if (!dobre.length) return 'Najpierw ułóż strategię.';
    if (!wybrane().length) return 'Zaznacz co najmniej jedną strategię.';
    if (wybrane().length > najwyzej) return `Zaznaczono ${liczba(wybrane().length)} strategii, a jeden test przyjmie najwyżej ${liczba(najwyzej)}.`;
    if (!pary().length) return 'Zaznacz co najmniej jedną parę.';
    if (formularz.querySelector('[aria-invalid]')) return 'Popraw zaznaczone pola.';
    return zServera;
  }

  function stanStartu() {
    const t = powodStartu();
    start.disabled = Boolean(t);
    powod.textContent = t;
  }

  function zmieniono() {
    zapamietaj('test', {
      strategie: [...w.strategie], odznaczone: [...odznaczone], warianty: w.warianty,
      od: w.od === domyslne.od ? null : w.od, do: w.do === domyslne.do ? null : w.do,
      koszty: JSON.stringify(w.koszty) === JSON.stringify(domyslne.koszty) ? null : w.koszty,
    });
    const bez = !zWariantami();
    ileWybranych.textContent = `zaznaczone: ${liczba(wybrane().length)}`;
    warianty.disabled = bez;
    warianty.checked = w.warianty && !bez;
    powodWariantow.textContent = !wybrane().length ? 'Najpierw zaznacz strategię.' : bez ? 'Zaznaczone strategie nie mają wariantów.' : '';
    zServera = '';
    blad.textContent = '';
    stanStartu();
    clearTimeout(zegar);
    pytanie++;
    if (powodStartu() && !trwa) wymien(podsumowanie);
    else zegar = setTimeout(podglad, 250);
  }

  async function podglad() {
    const moje = ++pytanie;
    let o;
    try { o = await wyslij('/api/test/podglad', zlecenie()); } catch (e) {
      if (moje !== pytanie || !ctx.zywy()) return;
      wymien(podsumowanie);
      if (e.status > 0) { przyPolu(e); stanStartu(); }
      return;
    }
    if (moje !== pytanie || !ctx.zywy()) return;
    const teraz = ctx.stan?.proby;
    const dokladnie = o.najmniej === undefined || o.najmniej === o.nowe_proby;
    const ile = o.nowe_proby
      ? `Licznik prób wzrośnie ${dokladnie ? `o ${liczba(o.nowe_proby)}` : `najwyżej o ${liczba(o.nowe_proby)}, a co najmniej o ${liczba(o.najmniej)}`}${Number.isFinite(teraz) ? ` (teraz ${liczba(teraz)})` : ''} i już nie spadnie, także gdy przerwiesz test.`
      : 'Licznik prób się nie zmieni: to wszystko było już liczone.';
    start.textContent = o.juz_liczony ? 'Policz jeszcze raz' : 'Uruchom test';
    wymien(podsumowanie,
      el('p', {}, el('strong', {}, ile)),
      el('p', { id: 'ile-potrwa' }, `Szacowany czas: ${dlugo(o.sekund)}`.replace(/\.?$/, '.'),
        o.pierwszy_szacunek ? el('span', { class: 'cichy' }, ' To pierwszy szacunek na tym komputerze i może się mocno różnić. Po pierwszym dłuższym teście będzie dokładniejszy.') : null),
      (o.uwagi || []).map((x) => el('p', { class: 'uwaga', 'data-uwaga': '' }, x)),
      o.juz_liczony ? el('p', {}, 'Ten sam test ma już wynik. ', el('a', { href: `#/wynik/${o.juz_liczony}/0`, id: 'gotowy-wynik' }, 'Otwórz go')) : null,
      el('p', { class: 'maly cichy' }, `${strategii(o.strategie ?? wybrane().length)}, ${liczba(pary().length)} ${odmien(pary().length, 'para', 'pary', 'par')}. Próby to także wersje kontrolne, na przykład bez jednego z klocków.${dokladnie ? '' : ' Ile dokładnie, zależy od tego, które warianty okażą się najlepsze.'}`));
  }

  function przyPolu(e) {
    const k = e.pole && formularz.querySelector(`[data-droga="${CSS.escape(e.pole)}"]`);
    if (k) bladPola(k, e.message);
    else zServera = e.message;
    return k;
  }

  // --- fields

  const kosztPole = (etykieta, id, droga, wartosc, domyslny, ustaw, od = 0) => {
    const uwaga = el('p', { class: 'pomoc' });
    const opisz = (v) => { uwaga.textContent = v === domyslny ? '' : `domyślnie ${doPola(domyslny)}`; };
    const i = el('input', {
      id, class: 'liczba', inputmode: 'decimal', value: doPola(wartosc), 'data-droga': droga,
      oninput: () => {
        const v = naLiczbe(i.value);
        ustaw(Number.isNaN(v) ? i.value : v);
        opisz(v);
        // while a number is being written the frame only goes away; it comes when the field is left
        if (dobryKoszt(v, od)) bladPola(i, '');
        else if (!i.value.trim()) bladPola(i, zlyKoszt(od));
        zmieniono();
      },
      onchange: () => { bladPola(i, dobryKoszt(naLiczbe(i.value), od) ? '' : zlyKoszt(od)); zmieniono(); },
    });
    opisz(wartosc);
    const p = pole(etykieta, i, el('span', { class: 'cichy' }, 'pips'));
    p.append(uwaga);
    if (!dobryKoszt(wartosc, od)) bladPola(i, zlyKoszt(od));
    return p;
  };
  const kosztyMiejsce = el('div', {});
  function koszty() {
    const k = w.koszty;
    const dk = domyslne.koszty;
    wymien(kosztyMiejsce,
      el('div', { class: 'rzad od-gory' }, Object.keys(dk.spread).map((p) => kosztPole(`Spread ${p}`, `spread-${p}`, `koszty.spread.${p}`, k.spread[p], dk.spread[p], (x) => { k.spread[p] = x; }, NAJMNIEJSZY_SPREAD))),
      el('div', { class: 'rzad od-gory', style: 'margin-top:.6rem' },
        kosztPole('Poślizg', 'poslizg', 'koszty.poslizg', k.poslizg, dk.poslizg, (x) => { k.poslizg = x; }),
        kosztPole('Swap za noc', 'swap', 'koszty.swap', k.swap, dk.swap, (x) => { k.swap = x; })));
  }

  // The program counts up to midnight before `do`; on the screen „Do” is the last day that is counted.
  const naEkran = (co) => (naDate(w[co]) ? dzienIso(co === 'do' ? przesunDzien(w.do, -1) : w.od) : w[co]);
  const granice = { od: ust.zakres.min, do: przesunDzien(ust.zakres.maks, -1) };
  const pola = {};
  function sprawdzDaty() {
    const d = { od: naDate(pola.od.value), do: naDate(pola.do.value) };
    const powody = {};
    for (const [co, nazwa] of [['od', 'Od'], ['do', 'Do']]) {
      if (!pola[co].value.trim()) powody[co] = `Podaj datę „${nazwa}”.`;
      else if (!d[co]) powody[co] = `Wpisz datę w postaci ${dzienIso(granice[co])}.`;
      else if (d[co] < granice.od) powody[co] = `Najwcześniej ${dzienIso(granice.od)}.`;
      else if (d[co] > granice.do) powody[co] = `Najpóźniej ${dzienIso(granice.do)}.${probny ? '' : ' Późniejsze lata są w sejfie.'}`;
    }
    if (!powody.od && !powody.do && d.od > d.do) powody.do = 'Data „Do” jest wcześniejsza niż „Od”.';
    for (const co of ['od', 'do']) bladPola(pola[co], powody[co] || '');
    w.od = d.od || pola.od.value;
    w.do = d.do ? przesunDzien(d.do, 1) : pola.do.value;
  }
  function data(co, etykieta) {
    pola[co] = el('input', {
      id: `data-${co}`, class: 'data', value: naEkran(co), placeholder: 'DD.MM.RRRR', maxlength: 10, inputmode: 'numeric', autocomplete: 'off', 'data-droga': co,
      oninput: () => {
        // an unfinished date is not a mistake yet, an empty field is
        if (naDate(pola[co].value) || !pola[co].value.trim() || pola[co].getAttribute('aria-invalid')) sprawdzDaty();
        else w[co] = pola[co].value;
        zmieniono();
      },
      onchange: () => { sprawdzDaty(); pola[co].value = naEkran(co); zmieniono(); },
    });
    return pole(etykieta, pola[co]);
  }
  function calyZakres() {
    w.od = domyslne.od;
    w.do = domyslne.do;
    for (const co of ['od', 'do']) pola[co].value = naEkran(co);
    sprawdzDaty();
    zmieniono();
  }
  const wyjasnienie = probny
    ? `Tryb próbny ma sztuczne ceny tylko od ${dzienIso(granice.od)} do ${dzienIso(granice.do)}.`
    : `Zakres kończy się domyślnie ${dzienIso(przesunDzien(ust.zakres.do, -1))}, bo od ${dzienIso(ust.zakres.skazone_od)} ceny u dostawcy mają błędy, a ostatnie trzy lata (po ${dzienIso(granice.do)}) są zamknięte w sejfie na końcowe sprawdzenie.`;

  const powodWariantow = el('p', { class: 'maly cichy', id: 'powod-wariantow' });
  const warianty = el('input', { type: 'checkbox', id: 'warianty', 'aria-describedby': 'powod-wariantow', onchange: (e) => { w.warianty = e.target.checked; zmieniono(); } });

  // --- running

  async function rozpocznij() {
    blad.textContent = '';
    if (powodStartu()) return;
    wymien(postep); // what the last test left here would look like the answer to this one
    try {
      const p = await wyslij('/api/test', zlecenie());
      moja = p.od;
      await ctx.odswiez();
    } catch (e) {
      const k = przyPolu(e);
      if (k) (k.matches('input') ? k : k.querySelector('input'))?.focus();
      else blad.textContent = e.message;
      zServera = '';
      stanStartu();
    }
  }

  const panel = panelPostepu({ id: 'przerwij-test' });
  const naglowek = el('p', {});
  let pokazane = '';

  function stanPracy(p, koniec) {
    trwa = p.stan === 'trwa';
    stanStartu();
    const klucz = `${p.od}-${p.stan}`;
    if (trwa) {
      if (pokazane !== klucz) wymien(naglowek, el('strong', {}, p.rodzaj === 'test' ? 'Test trwa' : 'Trwa inna praca'), `: ${p.opis.replace(/^Test: /, '')}`);
      wstawPanel(postep, panel, naglowek);
      panel.pokaz(p);
    } else if (pokazane !== klucz) {
      const fokus = postep.contains(document.activeElement);
      const swoja = p.rodzaj === 'test' && p.od === moja && !ctx.obejrzana(p);
      if (!swoja) wymien(postep);
      else if (p.stan === 'gotowe') {
        const link = el('a', { class: 'przycisk glowny', href: `#/wynik/${p.wynik}/0`, id: 'zobacz-wynik' }, 'Zobacz wynik');
        wymien(postep, el('p', {}, el('strong', {}, 'Test gotowy.')), link);
        if (fokus) link.focus();
      } else wymien(postep, el('p', { class: p.stan === 'blad' ? 'blad' : '' }, p.stan === 'przerwane' ? 'Test przerwany. Próby zostały w liczniku, a policzone części są zachowane: ten sam test ruszy od nich dalej.' : p.komunikat));
      if (fokus && p.stan !== 'gotowe') start.focus();
    }
    pokazane = klucz;
    if (koniec) zmieniono();
  }

  const szukaj = el('input', { type: 'search', id: 'szukaj-strategii', autocomplete: 'off', placeholder: 'nazwa albo słowo z opisu', oninput: () => rysujStrategie() });
  const ileWybranych = el('span', { class: 'maly cichy', role: 'status', id: 'ile-wybranych' });
  const listaStrategii = el('div', { class: dobre.length > 10 ? 'wybor-strategii' : null });
  function rysujStrategie() {
    // chosen ones stay in view whatever is being looked for
    const widoczne = dobre.filter((s) => w.strategie.has(s.id) || pasuje(szukaj.value, s.definicja.nazwa, s.opis));
    wymien(listaStrategii, wedlugNurtu(widoczne, katalog.klocki).map(([nurt, x]) => [el('h3', {}, nurt), x.map((s) => wybor([s.definicja.nazwa, el('span', { class: 'cichy maly' }, ` · ${wariantow(s.definicja.warianty.length)}`)], {
      id: `strategia-${s.id}`, checked: w.strategie.has(s.id),
      onchange: (e) => { if (e.target.checked) w.strategie.add(s.id); else w.strategie.delete(s.id); zmieniono(); },
    }))]));
  }
  rysujStrategie();

  const bezDanych = ust.pary.filter((p) => !p.sa_dane);
  wymien(formularz,
    el('div', { class: 'dwie' },
      el('div', { class: 'blok' },
        el('fieldset', { 'data-droga': 'strategie' }, el('legend', {}, 'Strategie'),
          dobre.length > 10 ? el('div', { class: 'rzad' }, pole('Szukaj strategii', szukaj), ileWybranych) : null, listaStrategii,
          el('p', { class: 'maly cichy' }, 'Godziny i dni wejścia należą do strategii. Zmienisz je na ekranie „', el('a', { href: '#/strategie' }, 'Strategie'), '”.')),
        el('fieldset', {}, el('legend', {}, 'Warianty'),
          el('label', { class: 'wybor' }, warianty, el('span', {}, 'Sprawdź też warianty')), powodWariantow,
          el('p', { class: 'maly cichy' }, `Program liczy wtedy wersję podstawową i każdy wariant. Pierwsze ${liczba(ust.lata_nauki)} ${odmien(ust.lata_nauki, 'rok służy', 'lata służą', 'lat służy')} tylko do nauki: na nich program wybiera wariant, a wynik liczy od następnego roku.`)),
        el('fieldset', { 'data-droga': 'pary', id: 'pary' }, el('legend', {}, 'Pary'),
          el('div', { class: 'formacje' }, ust.pary.map((p) => wybor(p.sa_dane ? p.para : `${p.para} (brak danych)`, {
            id: `para-${p.para}`, checked: p.sa_dane && !odznaczone.has(p.para), disabled: !p.sa_dane,
            onchange: (e) => { if (e.target.checked) odznaczone.delete(p.para); else odznaczone.add(p.para); bladPola(document.getElementById('pary'), ''); zmieniono(); },
          }))),
          bezDanych.length ? el('p', {}, 'Dla części par nie ma jeszcze cen. ', el('a', { href: '#/dane' }, 'Pobierz je na ekranie „Dane”'), '. Po pobraniu zaznaczą się same.') : null),
        el('fieldset', {}, el('legend', {}, 'Zakres dat'),
          el('div', { class: 'rzad od-gory' }, data('od', 'Od'), data('do', 'Do'),
            el('button', { type: 'button', class: 'maly do-pola', onclick: calyZakres }, 'Cały zakres')),
          el('p', { class: 'maly cichy' }, wyjasnienie),
          el('p', { class: 'maly cichy', id: 'polnoc-utc' }, 'Dni testu liczą się od północy UTC, czyli od 1:00 w Polsce, a latem od 2:00. Lista transakcji podaje czas nowojorski.'))),
      el('div', {},
        el('div', { class: 'blok' },
          el('h2', {}, 'Koszty'),
          el('p', { class: 'maly cichy' }, 'To założenia, a nie dane Twojego brokera. Koszty są zawsze włączone. Broker bierze prowizję? Dolicz ją do spreadu.'),
          kosztyMiejsce,
          el('p', {}, el('button', { type: 'button', class: 'maly', id: 'koszty-domyslne', onclick: () => { w.koszty = structuredClone(domyslne.koszty); koszty(); zmieniono(); } }, 'Przywróć domyślne'))),
        el('div', { class: 'blok' },
          el('h2', {}, 'Start'),
          podsumowanie,
          el('div', { class: 'przyciski' }, start, powod), blad, postep))));
  koszty();

  wymien(miejsce,
    el('h1', { tabindex: -1 }, 'Test'),
    powtorka ? el('p', { class: 'uwaga', role: 'status', id: 'z-wyniku' }, powtorka) : null,
    dobre.length ? null : el('p', { class: 'pusto' }, 'Nie ma jeszcze żadnej strategii. ', el('a', { href: '#/strategie/nowa' }, 'Ułóż pierwszą na ekranie „Strategie”'), '.'),
    formularz);
  powtorka = '';
  sprawdzDaty();
  zmieniono();
  wWidoku(listaStrategii, listaStrategii.querySelector('input:checked'));
  ctx.naStan(stanPracy);
  return { uruchom: () => start.click(), zamknij: () => clearTimeout(zegar) };
}
