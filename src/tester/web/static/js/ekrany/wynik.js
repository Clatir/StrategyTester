import { pobierz, wyslij, wyslijPlik } from '../api.js';
import { el, wymien, potwierdz, laduje, pole, bladPola, wybor, raz, ogloś } from '../dom.js';
import { liczba, r, okres, chwila, transakcji, prob, dzien, odmien, naLiczbe, doPola, procent, przedzial, DNI_WEJSCIA } from '../format.js';
import { krzywe, slupki, przedzialObraz, osPrzedzialu, zakresOsi, liniaSpreadow } from '../wykresy.js';
import { MIARY, WERDYKTY, znak, opisDanych, miara, zMiary } from '../miary.js';
import { wspomnij, zapamietaj } from '../pamiec.js';
import { nieczytelne, ramkaBledu } from '../bledy.js';
import { poraWejscia } from '../pora.js';
import { pasuje } from '../szukaj.js';
import { listaTransakcji, nazwaGrupy, PODZIALY } from './transakcje.js';
import { otworzWEdytorze } from './strategie.js';
import { powtorz } from './test.js';
import { symulator, dobreRyzyko } from './konto.js';

const ROLE = { kontekst: 'Kontekst', sygnal: 'Sygnał', potwierdzenie: 'Potwierdzenie' };
let widok = null; // what was shown here last: 'lista' or the id of a result
let naLiscie = { przewin: 0, fokus: null };

export async function pokaz(miejsce, [id, nr = '0'], ctx) {
  const teraz = id || 'lista';
  const poprzedni = widok;
  const e = id ? await jeden(miejsce, id, Number(nr), ctx) : await lista(miejsce, ctx);
  widok = teraz;
  // another result opens from its top; coming back to the list finds the place that was left
  if (poprzedni === teraz) return e;
  return { ...e, przewin: id ? 0 : naLiscie.przewin, fokus: id ? null : naLiscie.fokus };
}

// --- the list

const KOLUMNY = [
  ['kiedy', 'Kiedy', ({ w }) => w.kiedy || 0],
  ['nazwa', 'Strategia', ({ s }) => s.nazwa],
  ['werdykt', 'Werdykt', ({ s }) => WERDYKTY.indexOf(s.werdykt)],
  ['transakcji', MIARY.transakcji.nazwa, ({ s }) => MIARY.transakcji.ile(s), 1],
  ['srednia', MIARY.srednia.nazwa, ({ s }) => MIARY.srednia.ile(s), 1],
  ['przedzial', MIARY.przedzial.nazwa, ({ s }) => MIARY.przedzial.ile(s)],
  ['suma', MIARY.suma.nazwa, ({ s }) => MIARY.suma.ile(s), 1],
  ['okres', 'Okres testu', ({ w }) => w.okna[0]],
  ['pary', 'Pary', ({ w }) => w.zakres.pary.length],
];
const paryKrotko = (w) => (w.zakres.pary.length === 5 ? 'wszystkie' : w.zakres.pary.join(', '));

async function lista(miejsce, ctx) {
  let { wyniki, nieczytelne: zle } = await pobierz('/api/wyniki');
  ctx.wstaw();
  const ust = { po: 'kiedy', rosnaco: false, werdykt: '', ukryte: false, ...wspomnij('wyniki') };
  let szukane = '';
  const blad = el('p', { class: 'blad', role: 'alert' });
  const plik = el('input', { type: 'file', accept: '.json,application/json', class: 'sr', tabindex: -1, id: 'plik-wyniku', 'aria-label': 'Plik z wynikiem' });
  plik.addEventListener('change', async () => {
    const f = plik.files[0];
    plik.value = '';
    if (!f) return;
    blad.textContent = '';
    try {
      const o = await wyslijPlik('/api/wyniki/plik', await f.text());
      ctx.idz(`#/wynik/${o.id}/0`);
    } catch (e) { blad.textContent = e.message; }
  });

  const tabela = el('div', { class: 'przewijane' });
  const cofniecie = el('div', { id: 'po-ukryciu', role: 'status' });
  const ile = el('span', { class: 'maly cichy', id: 'ile-wynikow', role: 'status' });
  const ukryteWybor = wybor('', { id: 'pokaz-ukryte', checked: ust.ukryte, onchange: (e) => zmien({ ukryte: e.target.checked }) });
  const zmien = (x) => { Object.assign(ust, x); zapamietaj('wyniki', ust); rysuj(); };

  async function ukryj(w, ukryty) {
    blad.textContent = '';
    try {
      await wyslij(`/api/wyniki/${w.id}/ukryj`, { ukryty });
      wyniki = wyniki.map((x) => (x.id === w.id ? { ...x, ukryty } : x));
      if (!ctx.zywy()) return;
      rysuj();
      const guzik = ukryty ? el('button', { type: 'button', class: 'maly', id: 'cofnij-ukrycie', onclick: raz(() => ukryj(w, false)) }, 'Cofnij') : null;
      wymien(cofniecie, ukryty ? el('p', {}, `Ukryto wynik z ${chwila(w.kiedy)}. Dalej liczy się w liczniku prób i w poprawce Holma. `, guzik) : null);
      (guzik || document.getElementById(`ukryj-${w.id}`))?.focus();
    } catch (e) { blad.textContent = e.message; }
  }

  function rysuj() {
    const fokus = document.activeElement?.id;
    const ukrytych = wyniki.filter((w) => w.ukryty).length;
    wymien(ukryteWybor.querySelector('span'), `Pokaż ukryte (${liczba(ukrytych)})`);
    ukryteWybor.hidden = !ukrytych;
    const wszystkie = wyniki.filter((w) => ust.ukryte || !w.ukryty).flatMap((w) => w.strategie.map((s, i) => ({ w, s, i })));
    const wiersze = wszystkie.filter(({ w, s }) => (!ust.werdykt || s.werdykt === ust.werdykt) && pasuje(szukane, s.nazwa, w.zakres.pary.join(' '), chwila(w.kiedy)));
    const wartosc = (KOLUMNY.find((k) => k[0] === ust.po) || KOLUMNY[0])[2];
    const z = ust.rosnaco ? 1 : -1;
    wiersze.sort((a, b) => {
      const [x, y] = [wartosc(a), wartosc(b)];
      // rows without a value go to the end in both directions
      if (x === null || y === null || x === undefined || y === undefined) return (x === null || x === undefined ? 1 : 0) - (y === null || y === undefined ? 1 : 0);
      return (typeof x === 'string' ? x.localeCompare(y, 'pl') : x - y) * z || b.w.kiedy - a.w.kiedy || a.i - b.i;
    });
    ile.textContent = wiersze.length === wszystkie.length ? `${liczba(wszystkie.length)} ${odmien(wszystkie.length, 'wynik', 'wyniki', 'wyników')}` : `${liczba(wiersze.length)} z ${liczba(wszystkie.length)}`;
    if (!wiersze.length) {
      wymien(tabela, el('p', { class: 'pusto' }, wszystkie.length ? 'Żaden wynik nie pasuje do wyszukiwania.' : 'Wszystkie wyniki są ukryte.'));
      return;
    }
    wymien(tabela, el('table', { id: 'lista-wynikow' },
      el('thead', {}, el('tr', {}, KOLUMNY.map(([k, nazwa, , l]) => el('th', { scope: 'col', class: l ? 'l' : null, 'aria-sort': ust.po === k ? (ust.rosnaco ? 'ascending' : 'descending') : null },
        el('button', { type: 'button', id: `sort-${k}`, onclick: () => zmien({ po: k, rosnaco: ust.po === k ? !ust.rosnaco : k === 'nazwa' || k === 'werdykt' }) }, `${nazwa}${ust.po === k ? (ust.rosnaco ? ' ▲' : ' ▼') : ''}`))),
      el('th', { scope: 'col' }, el('span', { class: 'sr' }, 'Ukrywanie')))),
      el('tbody', {}, wiersze.map(({ w, s, i }) => el('tr', { class: w.ukryty ? 'ukryty' : null },
        el('td', {}, chwila(w.kiedy)),
        el('td', { class: 'nazwa-wyniku' }, el('a', { href: `#/wynik/${w.id}/${i}`, id: `wynik-${w.id}-${i}` }, s.nazwa),
          el('span', { class: 'cichy maly' }, s.warianty > 1 ? ` · ${liczba(s.warianty - 1)} ${odmien(s.warianty - 1, 'wariant', 'warianty', 'wariantów')}` : '', w.dane === 'syntetyczne' && !ctx.stan?.probny ? ' · sztuczne ceny' : '', w.ukryty ? ' · ukryty' : '')),
        el('td', { class: 'bez-lamania' }, znak(s.werdykt), s.werdykt),
        el('td', { class: 'l' }, MIARY.transakcji.pokaz(s)),
        el('td', { class: 'l' }, MIARY.srednia.pokaz(s)),
        el('td', {}, MIARY.przedzial.pokaz(s)),
        el('td', { class: 'l' }, MIARY.suma.pokaz(s)),
        el('td', {}, okres(...w.okna)),
        el('td', {}, paryKrotko(w)),
        // one run can hold several strategies, and they are hidden together
        el('td', { class: 'l' }, w.strategie.length > 1 && wiersze.find((x) => x.w === w).i !== i ? null : el('button', {
          type: 'button', class: 'maly', id: `ukryj-${w.id}`, onclick: raz(() => ukryj(w, !w.ukryty)),
          'aria-label': `${w.ukryty ? 'Pokaż na liście' : 'Ukryj'} wynik z ${chwila(w.kiedy)}`,
          title: w.strategie.length > 1 ? 'Razem z pozostałymi strategiami z tego testu' : null,
        }, w.ukryty ? 'Pokaż' : 'Ukryj')))))));
    if (fokus && !document.activeElement?.id) document.getElementById(fokus)?.focus({ preventScroll: true });
  }

  const szukaj = el('input', { type: 'search', id: 'szukaj-wyniku', placeholder: 'nazwa, para albo data', autocomplete: 'off', oninput: (e) => { szukane = e.target.value; rysuj(); } });
  wymien(miejsce,
    el('h1', { tabindex: -1 }, 'Wyniki'),
    nieczytelne(zle, { co: 'wyniki', jeden: 'Nie wczytano 1 wyniku.', wiele: 'Nie wczytano wyników', uwaga: 'Pozostałe działają. Próby z tych testów zostają w liczniku.' }),
    el('div', { class: 'blok' },
      el('div', { class: 'rzad nad-tabela' },
        wyniki.length ? [pole('Szukaj', szukaj),
          pole('Werdykt', el('select', { id: 'filtr-werdykt', value: ust.werdykt, onchange: (e) => zmien({ werdykt: e.target.value }) }, el('option', { value: '' }, 'każdy'), WERDYKTY.map((x) => el('option', { value: x }, x)))),
          ukryteWybor] : null,
        el('button', { type: 'button', onclick: () => plik.click() }, 'Otwórz wynik z pliku'), plik, wyniki.length ? ile : null),
      blad, cofniecie,
      wyniki.length ? tabela : el('p', { class: 'pusto' }, 'Nie ma jeszcze żadnego wyniku. ', el('a', { href: '#/test' }, 'Uruchom test'), ' albo otwórz wynik z pliku.')));
  if (wyniki.length) rysuj();
  miejsce.addEventListener('click', (e) => {
    const a = e.target.closest('a[id^="wynik-"]');
    if (a) naLiscie = { przewin: window.scrollY, fokus: a.id };
  });
  return {};
}

// --- one result

function zdanieWerdyktu(s) {
  if (s.werdykt === 'Obiecująca' && !s.powody.length) return 'Obiecująca: spełniła wszystkie warunki protokołu. To opis przeszłości, nie obietnica.';
  if (s.werdykt === 'Potwierdzona w sejfie') return 'Potwierdzona w sejfie: wynik z ostatnich trzech lat zmieścił się w przedziale z testu. To nadal nie jest obietnica.';
  // results saved by earlier versions have the unit glued to the number
  return `${s.werdykt}: ${s.powody.join('; ').replace(/(\d)R\b/g, '$1 R')}.`;
}

/** `procenty`: the line that turns R into percent of the account, made where the simulator can hear it. */
function miary(s, w, procenty) {
  const z = (k, klasa) => zMiary(MIARY[k], s, w, klasa);
  return [
    el('dl', { class: 'miary' }, z('srednia', 'glowna'), z('suma'), z('obsuniecie'), s.prog_przerwania && ['Obiecująca', 'Potwierdzona w sejfie'].includes(s.werdykt) ? z('stop') : null, z('losowe'), z('trafnosc', 'mniejsza'),
      s.serie ? [z('straty', 'mniejsza'), z('czekanie', 'mniejsza'), z('tempo', 'mniejsza'), Number.isFinite(s.serie.naraz) ? z('naraz', 'mniejsza') : null] : null),
    ostrozniej(s),
    procenty,
    el('details', { id: 'statystyka' }, el('summary', {}, 'Szczegóły statystyczne'),
      el('dl', { class: 'miary bez-linii' }, z('holm'), z('dsr'), z('prob', 'mniejsza'))),
  ];
}

/** What makes the mean above look better than it should be read. */
function ostrozniej(s) {
  const zdania = [];
  if (Number.isFinite(s.sciagniete)) {
    zdania.push(s.srednia > s.sciagniete
      ? `Najlepsze wyniki są zwykle po części szczęściem. Patrząc na wszystkie badane strategie, rozsądniej spodziewać się ${r(s.sciagniete, 2, 0)} niż ${r(s.srednia, 2, 0)}.`
      : `Po uwzględnieniu wyników pozostałych strategii: ${r(s.sciagniete, 2, 0)}.`);
  }
  if (s.seriami && s.p_holm <= 0.05 && s.seriami.p_holm > 0.05) {
    const widac = s.seriami.dlugosc >= 2 ? 'Dobre i złe tygodnie chodzą tu seriami. ' : '';
    zdania.push(`${widac}Gdy losować tygodnie całymi seriami, przedział to ${przedzial(s.seriami.od, s.seriami.do)}, a wynik nie przechodzi poprawki na liczbę strategii. Traktuj go ostrożniej.`);
  }
  return zdania.length ? el('div', { id: 'ostrozniej', class: 'z-gory' }, zdania.map((t) => el('p', {}, t))) : null;
}

/**
 * R stays the unit. Percent of the account only on request, as a line of small print.
 * `naRyzyko(v)` hears about every good number typed here; `ustaw(v)` takes one typed somewhere else.
 */
function naProcenty(s, naRyzyko) {
  if (!s.n) return null;
  const linia = el('p', { class: 'maly', id: 'na-procenty', role: 'status' });
  const i = el('input', { id: 'ryzyko', class: 'liczba krotkie', inputmode: 'decimal', value: doPola(wspomnij('ryzyko_procent')), autocomplete: 'off' });
  // the fall that another order of weeks could give, but never less than the one that already happened
  const spadek = Math.max(s.obsuniecie, s.obsuniecie_mozliwe?.p95 ?? 0);
  const przelicz = (koniec) => {
    const v = naLiczbe(i.value);
    const pusto = !i.value.trim();
    const dobra = dobreRyzyko(v);
    if (dobra || pusto) bladPola(i, ''); else if (koniec) bladPola(i, 'Wpisz liczbę większą od 0 i nie większą niż 10.');
    if (dobra || pusto) zapamietaj('ryzyko_procent', pusto ? null : v);
    linia.textContent = !dobra ? '' : `Przy ryzyku ${liczba(v, 0, 2)}% konta na transakcję: razem około ${procent(s.suma * v, 1)}, obsunięcie do około ${procent(-spadek * v, 1)}. To samo przeliczenie, bez procentu składanego, a nie obietnica.`;
    return dobra ? v : null;
  };
  i.addEventListener('input', () => { const v = przelicz(false); if (v) naRyzyko(v); });
  i.addEventListener('change', () => przelicz(true));
  przelicz(false);
  return {
    wezel: el('div', { class: 'procenty' }, el('div', { class: 'zmiana' }, el('label', { for: 'ryzyko', class: 'maly cichy' }, 'Przelicz na konto: ryzyko na transakcję'), i, el('span', { class: 'cichy maly' }, '% konta')), linia),
    ustaw(v) { i.value = doPola(v); przelicz(false); },
  };
}

function wklad(s, nazwy) {
  if (!s.wklad.length) return el('p', { class: 'cichy' }, 'Ten wynik nie ma policzonego wkładu klocków.');
  const os = zakresOsi(s.wklad.map((k) => k.roznica));
  const bezKosztow = s.wklad.some((k) => k.roznica_bez_kosztow);
  const roznica = (x) => (x ? [r(x.srednia, 2, 0), el('div', { class: 'cichy maly' }, przedzial(x.od, x.do))] : '–');
  return [
    el('div', { class: 'przewijane' }, el('table', { id: 'wklad' },
      el('thead', {}, el('tr', {},
        el('th', { scope: 'col' }, 'Klocek'),
        el('th', { scope: 'col', class: 'l' }, 'Bez niego'),
        el('th', { scope: 'col', style: 'width:26%;min-width:10rem' }, 'Różnica z przedziałem 95%', osPrzedzialu(os)),
        el('th', { scope: 'col', class: 'l' }, 'Różnica'),
        bezKosztow ? el('th', { scope: 'col', class: 'l' }, 'Różnica bez kosztów') : null,
        el('th', { scope: 'col' }, 'Ocena'))),
      el('tbody', {}, s.wklad.map((k) => el('tr', {},
        el('td', {}, `${ROLE[k.rola] || k.rola} ${k.interwal}: ${nazwy.get(k.klocek) || k.klocek}`,
          k.losowo ? el('div', { class: 'cichy maly' }, 'porównanie z losowymi chwilami wejścia') : null),
        el('td', { class: 'l' }, r(k.bez_srednia), el('div', { class: 'cichy maly' }, transakcji(k.bez_n))),
        el('td', {}, przedzialObraz(k.roznica, os)),
        el('td', { class: 'l' }, roznica(k.roznica)),
        bezKosztow ? el('td', { class: 'l' }, roznica(k.roznica_bez_kosztow)) : null,
        el('td', {}, k.ocena)))))),
    bezKosztow ? el('p', { class: 'maly cichy' }, 'Szerszy SL sam zmniejsza koszt w R. Różnica bez kosztów pokazuje, czy klocek poprawia wejścia, czy tylko odsuwa SL.') : null,
  ];
}

/** The strategy against itself with levels put where the chart gives no reason for them. */
function losowePoziomy(s, nazwy) {
  const p = s.poziomy;
  if (!p || !s.n) return null;
  const naglowek = el('h3', { class: 'z-gory' }, 'Czy akurat te poziomy coś dają');
  const klocki = p.klocki.map((k) => `„${nazwy.get(k) || k}”`).join(', ');
  const dopisek = p.n_prawdziwych < s.n ? ` Liczy się tu ${liczba(p.n_prawdziwych)} z ${liczba(s.n)} transakcji Twojej strategii: tylko te, przy których dało się wylosować inny poziom.` : '';
  const sam = (t) => el('div', { id: 'losowe-poziomy' }, naglowek, el('p', {}, t));
  if (!Number.isFinite(p.lepsza_od)) return sam(`Wersje z poziomami w przypadkowych miejscach (${klocki}) miały średnio ${transakcji(Math.round(p.n))}, a strategia ${liczba(p.n_prawdziwych)}. Z tylu transakcji nie da się ich porównać.${dopisek}`);
  if (Math.max(Math.abs(p.do - p.od), Math.abs(p.srednia - p.srednia_prawdziwych)) < 1e-9) return sam(`Wersje z poziomami w przypadkowych miejscach (${klocki}) wyszły takie same jak strategia, więc porównanie nic nie mówi. Tak jest, gdy strefa jest za szeroka, żeby ją gdzieś przesunąć.`);
  const wniosek = p.lepsza_od >= 95 ? 'Prawie wszystkie wersje losowe wypadły gorzej. Miejsce poziomu może mieć znaczenie, ale tego nie dowodzi: bez żadnej przewagi zdarza się to raz na 10–20 strategii.'
    : p.lepsza_od < 5 ? 'Prawie wszystkie wersje losowe wypadły lepiej. Te poziomy mogą szkodzić, ale tego nie dowodzi: przypadkiem zdarza się to raz na 10–20 strategii.'
      : 'Poziomy w przypadkowych miejscach dają podobny wynik. Nie widać, żeby liczyło się akurat to miejsce.';
  return el('div', { id: 'losowe-poziomy' }, naglowek,
    el('p', {}, wniosek),
    el('dl', { class: 'miary bez-linii' },
      miara('Twoje poziomy', r(p.srednia_prawdziwych, 2, 0), `Średni wynik strategii, ${transakcji(p.n_prawdziwych)}.`, 'mniejsza'),
      miara('Losowe poziomy', r(p.srednia, 2, 0), `Średnio z ${liczba(p.ile)} wersji, w każdej ok. ${transakcji(Math.round(p.n))}. W 90 na 100 wersji ${przedzial(p.od, p.do)}.`, 'mniejsza'),
      miara('Gorsze wersje losowe', `${liczba(p.lepsza_od)}%`, 'Tyle wersji losowych wypadło gorzej niż Twoja strategia. Wersja z większą liczbą transakcji mniej zależy od przypadku i program to uwzględnia.', 'mniejsza')),
    el('p', { class: 'maly cichy' }, `W wersjach losowych zmienia się tylko miejsce poziomu (${klocki}): strona i szerokość zostają, reszta strategii też.${p.klocki.some((k) => ['fibo', 'ote'].includes(k)) ? ' Strefa w innym miejscu ruchu ma inną odległość do SL, więc także inny koszt w R.' : ''} To tylko opis, werdyktu nie zmienia.${dopisek}`));
}

const SKROTY_DNI = { niedziela: 'nd', poniedziałek: 'pn', wtorek: 'wt', środa: 'śr', czwartek: 'czw', piątek: 'pt' };

/** `lista`: the list of trades once it is here; then a bar shows the trades it stands for. */
function podzial(s, lista) {
  if (!s.n) return { tresc: el('p', { class: 'cichy' }, 'Nie było transakcji, więc nie ma czego dzielić.'), odNowa() {} };
  const wykresy = [];
  const th = (n, i) => el('th', { scope: 'col', class: i ? 'l' : null }, n);
  const blok = (k, grupy) => {
    const naglowek = PODZIALY[k] || k;
    const klika = lista?.klikalne.has(k);
    const w = slupki(grupy, {
      opis: `Średni wynik w R: ${naglowek}`, naKlik: klika ? (g) => lista.ustaw(k, g) : null,
      wybrana: () => { const f = lista?.filtr()[k]; return f === '' || f === null ? undefined : f; },
    });
    wykresy.push(w);
    return el('div', { 'data-podzial': k }, el('h3', {}, naglowek), w.wezel,
      el('details', {}, el('summary', { class: 'maly' }, 'Pokaż liczby'), el('div', { class: 'przewijane' }, el('table', {},
        el('thead', {}, el('tr', {}, [naglowek, MIARY.transakcji.nazwa, MIARY.srednia.nazwa, MIARY.suma.nazwa].map(th))),
        el('tbody', {}, grupy.filter((g) => g.n).map((g) => el('tr', {}, el('td', {}, g.etykieta), el('td', { class: 'l' }, liczba(g.n)), el('td', { class: 'l' }, r(g.srednia, 2, 0)), el('td', { class: 'l' }, r(g.suma, 1))))),
        el('tfoot', {}, el('tr', {}, el('th', { scope: 'row' }, 'Razem'), el('td', { class: 'l' }, liczba(s.n)), el('td', { class: 'l' }, r(s.srednia, 2, 0)), el('td', { class: 'l' }, r(s.suma, 1))))))));
  };
  const pora = poraWejscia(s);
  const etykieta = (k, g) => {
    if (k === 'godzina') return { etykieta: nazwaGrupy(k, g, pora), krotka: String(g) };
    // the brackets and units stay in the full name; under a narrow bar there is room for the core only
    const t = nazwaGrupy(k, g, pora);
    if (k === 'dzien') return { etykieta: t, krotka: SKROTY_DNI[t] ?? t };
    return { etykieta: t, krotka: k === 'sesja' ? t.replace(/ \(.*/, '').replace('popołudnie NY', 'popoł. NY') : k === 'sl_spready' ? t.replace(' spreadów', '').replace('ponad ', '> ') : t };
  };
  const grupy = Object.fromEntries(Object.entries(s.podzial).filter(([, g]) => Array.isArray(g) && g.length).map(([k, g]) => [k, g.map((x) => ({ ...x, ...etykieta(k, x.grupa) }))]));
  const kolejne = [...Object.keys(PODZIALY), ...Object.keys(grupy).filter((k) => !(k in PODZIALY))].filter((k) => grupy[k] && k !== 'godzina');
  return {
    tresc: [
      el('p', { class: 'maly cichy' }, `Słupek to średni wynik na transakcję: w górę od zera zysk, w dół strata. Pod słupkiem liczba transakcji. Małe grupy mówią bardzo mało.${lista ? ' Kliknij słupek, a lista transakcji pokaże tylko tę grupę.' : ''}`),
      el('div', { class: 'trzy' }, kolejne.map((k) => blok(k, grupy[k]))),
      grupy.godzina ? blok('godzina', grupy.godzina) : null,
      grupy.godzina ? el('p', { class: 'maly cichy' }, 'Wykres pomija godziny, w których nie było wejścia. Pozycja może zamknąć się później.') : null,
    ],
    odNowa() { for (const w of wykresy) w.odNowa(); },
  };
}

function odpornosc(s) {
  const o = s.odpornosc;
  const reszta = [pozniej(s), jednoUstawienie(s), zmiennosc(s)].filter(Boolean);
  if ((!o || !Object.keys(o).length) && !reszta.length) return null;
  const obok = reszta.length ? el('div', { class: 'trzy z-gory' }, reszta) : null;
  if (!o || !Object.keys(o).length) return obok;
  const polowa = (x, nazwa) => miara(nazwa, r(x.srednia), `${transakcji(x.n)}.`, 'mniejsza');
  return [
    el('p', { class: 'maly cichy' }, 'Te liczby nie zmieniają werdyktu. Pokazują, czy wynik zbierał się równo, czy zrobiło go kilka szczęśliwych chwil.'),
    el('dl', { class: 'miary bez-linii' },
      o.polowy ? [polowa(o.polowy[0], 'Pierwsza połowa okresu'), polowa(o.polowy[1], 'Druga połowa okresu')] : null,
      o.bez_roku ? miara('Bez najlepszego roku', r(o.bez_roku.srednia), `Średnio, po odjęciu roku ${o.bez_roku.grupa}.`, 'mniejsza') : null,
      o.bez_tygodnia ? miara('Bez najlepszego tygodnia', r(o.bez_tygodnia.srednia), 'Średnio, po odjęciu jednego tygodnia.', 'mniejsza') : null,
      'bez_pieciu' in o ? miara('Bez pięciu najlepszych transakcji', r(o.bez_pieciu), 'Średnio z pozostałych.', 'mniejsza') : null,
      Number.isFinite(o.dni) ? miara('Rozłożenie w czasie', `${liczba(o.dni)} ${odmien(o.dni, 'dzień', 'dni', 'dni')}`, `Tyle różnych dni z wejściem, w ${liczba(o.tygodnie)} ${odmien(o.tygodnie, 'tygodniu', 'tygodniach', 'tygodniach')}. Wejścia z jednego dnia zwykle wygrywają albo przegrywają razem.`, 'mniejsza') : null),
    obok,
  ];
}

function zmiennosc(s) {
  if (!s.zmiennosc?.length || !s.n) return null;
  const bezHistorii = s.zmiennosc.some((x) => x.grupa === 'bez historii');
  return el('div', { id: 'zmiennosc', class: 'waskie' }, el('h3', {}, 'Spokojne i nerwowe dni'),
    el('table', {},
      el('thead', {}, el('tr', {}, el('th', { scope: 'col' }, 'Dni'), el('th', { scope: 'col', class: 'l' }, MIARY.srednia.nazwa), el('th', { scope: 'col', class: 'l' }, MIARY.transakcji.nazwa))),
      el('tbody', {}, s.zmiennosc.map((x) => el('tr', {}, el('td', {}, x.grupa),
        el('td', { class: 'l' }, r(x.srednia, 2, 0), x.n ? el('div', { class: 'cichy maly' }, Number.isFinite(x.od) ? przedzial(x.od, x.do) : 'za mało na przedział') : null),
        el('td', { class: 'l' }, liczba(x.n)))))),
    el('p', { class: 'maly cichy' }, `Zmienność pary znana przy wejściu (ATR z 14 dni) na tle jej poprzednich 250 dni. Dolna jedna trzecia to spokojne dni, górna to nerwowe.${s.zmiennosc.some((x) => Number.isFinite(x.od)) ? ' Pod średnią stoi przedział 95%.' : ''}${bezHistorii ? ' „Bez historii” to wejścia, przed którymi było za mało dni do porównania.' : ''}`),
    el('p', { class: 'maly cichy' }, 'To tylko opis. Jedna z trzech grup często wypada dobrze przez przypadek, a wybór samych „dobrych” dni po obejrzeniu wyniku byłby kolejną próbą.'));
}

function pozniej(s) {
  if (!s.pozniej?.length || !s.n) return null;
  const wiersz = (kiedy, x) => el('tr', {}, el('td', {}, kiedy), el('td', { class: 'l' }, r(x.srednia, 2, 0)), el('td', { class: 'l' }, liczba(x.n)));
  return el('div', { id: 'pozniej', class: 'waskie' }, el('h3', {}, 'Gdy wejdziesz później'),
    el('table', {},
      el('thead', {}, el('tr', {}, el('th', { scope: 'col' }, 'Opóźnienie'), el('th', { scope: 'col', class: 'l' }, MIARY.srednia.nazwa), el('th', { scope: 'col', class: 'l' }, MIARY.transakcji.nazwa))),
      el('tbody', {}, wiersz('bez opóźnienia', s), s.pozniej.map((x) => wiersz(`${liczba(x.minuty)} ${odmien(x.minuty, 'minuta', 'minuty', 'minut')}`, x)))),
    el('p', { class: 'maly cichy' }, 'Małe różnice to zwykle przypadek.'));
}

function jednoUstawienie(s) {
  const u = s.ustawienia;
  if (!u) return null;
  const warianty = u.ile > 1 ? [
    u.nad_zerem ? `Nad zerem ${odmien(u.nad_zerem, 'jest', 'są', 'jest')} ${liczba(u.nad_zerem)} z ${liczba(u.ile)} wariantów` : `Nad zerem nie ma żadnego z ${liczba(u.ile)} wariantów`,
    Number.isFinite(u.mediana) ? `, połowa ma co najmniej ${r(u.mediana, 2, 0)}` : '', '.',
    u.bez_transakcji ? ` Bez transakcji: ${liczba(u.bez_transakcji)}.` : ''].join('') : '';
  const wybor = Number.isFinite(u.nauka) && Number.isFinite(u.test);
  if (!warianty && !wybor) return null;
  return el('div', { id: 'ustawienia' }, el('h3', {}, 'Czy wynik zależy od jednego ustawienia'),
    warianty ? el('p', {}, warianty) : null,
    wybor ? [el('p', {}, `W nauce wybrany wariant miał średnio ${r(u.nauka, 2, 0)}, w teście ${r(u.test, 2, 0)}.`),
      el('p', { class: 'maly cichy' }, 'Im większy spadek od nauki do testu, tym więcej wynik nauki zawdzięczał samemu wyborowi.')] : null);
}

/** Without an edge found, the size of the test says how small an edge it could have missed. */
function czegoNieWidac(s) {
  const x = s.wykrywalna;
  if (!Number.isFinite(x) || !['Brak przewagi', 'Za mało danych'].includes(s.werdykt)) return null;
  return el('p', { class: 'cichy', id: 'wykrywalna' }, `Test tej wielkości wykrywa zwykle przewagę od ${liczba(x, 2)} R na transakcję; mniejsza mogła pozostać niezauważona.`);
}

/** The rules above are always those of the base version, while other ones could have played the test. */
function grajace(s) {
  const okna = s.okna.filter((o) => o.n);
  if (okna.every((o) => o.wariant === 0)) return null;
  const wersje = new Map();
  okna.forEach((o) => wersje.set(o.wariant, [...(wersje.get(o.wariant) ?? []), o]));
  const lista = [...wersje].map(([v, x]) => ({ v, x, ile: x.reduce((a, o) => a + o.n, 0) })).sort((a, b) => b.ile - a.ile);
  return el('div', { id: 'grajace' }, el('p', {}, 'To zasady wersji podstawowej. Na każdy okres program wybierał wersję najlepszą wcześniej. W teście grała:'),
    el('ul', {}, lista.map(({ v, x, ile }) => el('li', {}, `${v === 0 ? 'wersja podstawowa' : `wersja ze zmianą: ${x[0].opis}`} (okna: ${x.length} z ${s.okna.length}, transakcje: ${liczba(ile)})`))));
}

function koszty(s) {
  const k = s.koszty;
  const prog = k.prog_spreadu;
  const proguTekst = !prog ? '–' : prog.razy === 0 ? `traci nawet bez spreadu${k.bez > 0 ? ', bo zostają poślizg i swap' : ''}` : prog.wiecej ? `zarabia jeszcze przy × ${liczba(prog.razy, 0, 1)}` : `× ${liczba(prog.razy, 0, 2)} założonego`;
  const sr = k.srednio_w_r;
  return [
    el('dl', { class: 'miary bez-linii' },
      zMiary(MIARY.drozej, s),
      miara('Spread, przy którym przestaje zarabiać', proguTekst, 'Wielokrotność spreadu założonego dla każdej pary.'),
      miara('Bez kosztów (tylko do porównania)', r(k.bez), 'Tego wyniku nie da się osiągnąć na rynku. To osobne liczenie, więc część transakcji może być w nim inna.', 'mniejsza'),
      miara('Koszt jednej transakcji', sr ? `${liczba(sr.spread + sr.poslizg + sr.swap, 2)}\u00a0R` : '–', sr ? `Średnio: spread ${liczba(sr.spread, 2)} R, poślizg ${liczba(sr.poslizg, 2)} R, swap ${liczba(sr.swap, 2)} R.` : 'Nie było transakcji.', 'mniejsza')),
    Number.isFinite(k.sl_najgorzej) ? el('p', { id: 'sl-najgorzej', class: 'z-gory' }, `Gdyby każdy SL wypełnił się po najgorszej cenie swojej minuty, średni wynik wyniósłby ${r(k.sl_najgorzej, 2, 0)}.`) : null,
    k.spready ? [el('h3', { style: 'margin-top:1rem' }, 'Średni wynik przy różnych spreadach'), liniaSpreadow(k.spready, { opis: 'Średni wynik w R przy wielokrotnościach założonego spreadu' })] : null,
  ];
}

function okna(s) {
  const wiele = s.warianty.length > 1;
  const suma = (o) => Object.entries(o).filter(([, v]) => v).map(([k, v]) => `${k}: ${liczba(v)}`).join(', ') || 'nic';
  const th = (n, l) => el('th', { scope: 'col', class: l ? 'l' : null }, n);
  return [
    wiele
      ? [el('p', { class: 'maly cichy' }, 'W każdym oknie program bierze wariant, który był najlepszy wcześniej. Wynik strategii to tylko transakcje z okien testu.'),
        el('div', { class: 'przewijane' }, el('table', {},
          el('thead', {}, el('tr', {}, th('Okno testu'), th('Wybrany wariant'), th('Nauka: transakcji', 1), th('Nauka: średnio', 1), th('Test: transakcji', 1), th('Test: średnio', 1))),
          el('tbody', {}, s.okna.map((o) => el('tr', {}, el('td', {}, okres(o.od, o.do)), el('td', {}, o.opis),
            el('td', { class: 'l' }, liczba(o.nauka_n)), el('td', { class: 'l' }, r(o.nauka_srednia)), el('td', { class: 'l' }, liczba(o.n)), el('td', { class: 'l' }, r(o.srednia)))))))]
      : el('p', {}, 'Strategia bez wariantów: nie było czego wybierać, więc cały zakres jest testem.'),
    el('h3', { style: 'margin-top:1rem' }, wiele ? 'Warianty na całym zakresie' : 'Od sygnału do transakcji'),
    el('div', { class: 'przewijane' }, el('table', {},
      el('thead', {}, el('tr', {}, th('Wariant'), th('Transakcji', 1), th('Średnio', 1), th('Droga od sygnału'), th('Zlecenia, które nie stały się transakcją'))),
      el('tbody', {}, s.warianty.map((v, i) => el('tr', {}, el('td', {}, v.opis, wiele && i === s.koncowy ? el('div', { class: 'cichy maly' }, 'ta wersja poszłaby do sejfu') : null),
        el('td', { class: 'l' }, liczba(v.n)), el('td', { class: 'l' }, r(v.srednia)), el('td', { class: 'maly' }, suma(v.lejek)),
        el('td', { class: 'maly' }, suma(v.odrzucone), v.otwarte ? `, otwarte na końcu danych: ${liczba(v.otwarte)}` : '')))))),
  ];
}

function granicePoziomu({ min, max, poza } = {}) {
  if (!min && !max) return 'brak';
  const pomin = poza === 'pomin';
  if (min === max) return `dokładnie ${liczba(min, 0, 2)} ${min % 1 ? 'pipsa' : odmien(min, 'pips', 'pipsy', 'pipsów')}${pomin ? ', przy innej odległości bez transakcji' : ''}`;
  return `${[min && `od ${liczba(min, 0, 2)}`, max && `do ${liczba(max, 0, 2)}`].filter(Boolean).join(' ')} pipsów, ${pomin ? 'poza nimi bez transakcji' : 'poza nimi przesuwany do granicy'}`;
}

function zarzadzaniePozycja(z) {
  const po = (x) => `po zysku ${liczba(x, 0, 2)} × ryzyko`;
  const w = [
    z?.czesc && `zamknięcie ${liczba(z.czesc.procent)}% ${po(z.czesc.po)}`,
    z?.na_zero && `SL na cenę wejścia ${po(z.na_zero.po)} ${z.na_zero.zapas ? `z zapasem ${liczba(z.na_zero.zapas, 0, 2)} ${z.na_zero.zapas === 1 || z.na_zero.zapas % 1 ? 'pipsa' : 'pipsów'}` : 'bez zapasu'}`,
    z?.kroczacy && (z.kroczacy.typ === 'swing' ? 'SL za ostatnim swingiem' : `SL podąża za ceną w odległości ${liczba(z.kroczacy.razy, 0, 2)} × ryzyko`),
  ].filter(Boolean);
  return w.length ? w.map((x) => el('div', {}, x)) : 'brak';
}

function koniecPozycji(t) {
  if (!t) return 'najpóźniej piątek 16:00 NY';
  const dni = `najdłużej ${liczba(t.dni)} ${odmien(t.dni, 'dzień', 'dni', 'dni')}`;
  return t.weekend ? `${dni}, także przez weekend` : `${dni}, najpóźniej piątek 16:00 NY`;
}

const godzinyWejscia = ({ godziny: g }) => (g?.length ? g.map((x) => x.join('–')).join(' i ') : 'cała doba');
const dniWejscia = ({ dni }) => (dni?.length ? DNI_WEJSCIA.filter(([kod]) => dni.includes(kod)).map(([, n]) => n.toLowerCase()).join(', ') : 'wszystkie');

/** A rule of the versions that played the test: once when it is common, otherwise each with its windows. */
function zasadaTestu({ okna, warianty }, opisz) {
  const grane = okna.some((o) => o.n) ? okna.filter((o) => o.n) : okna;
  const rozne = new Map();
  for (const { wariant } of grane) {
    const opis = opisz(warianty[wariant].definicja);
    const klucz = [opis].flat().map((x) => x.textContent ?? x).join('\n');
    rozne.set(klucz, { opis, ile: (rozne.get(klucz)?.ile ?? 0) + 1 });
  }
  const x = [...rozne.values()];
  return x.length === 1 ? x[0].opis : x.map(({ opis, ile }) => el('div', {}, opis, el('span', { class: 'cichy maly' }, ` (okna testu: ${ile} z ${grane.length})`)));
}

function zalozenia(w, s) {
  const k = w.koszty;
  const zasada = (opisz) => zasadaTestu(s, opisz);
  const poz = (t, d) => el('div', {}, el('dt', {}, t), el('dd', {}, d));
  return el('aside', { class: 'blok zalozenia', 'aria-label': 'Założenia' },
    el('h2', {}, 'Założenia'),
    el('dl', {},
      poz('Dane', opisDanych(w.dane)),
      poz('Zakres danych', okres(w.zakres.od, w.zakres.do)),
      poz('Okres testu', okres(w.okna[0][0], w.okna.at(-1)[1])),
      poz('Pary', w.zakres.pary.join(', ')),
      poz('Spread, pipsy', w.zakres.pary.map((p) => `${p} ${liczba(k.spread[p], 0, 2)}`).join(', ')),
      poz('Poślizg i swap', `poślizg ${liczba(k.poslizg, 0, 2)} pipsa, swap ${liczba(k.swap, 0, 2)} pipsa za noc (w środę × 3)`),
      poz('Około 17:00 NY', `bez wejść, spread × ${liczba(k.mnoznik_1700, 0, 1)}`),
      poz('Ceny ze świec M1', k.wykres === 'mid' ? 'środek widełek (mid)' : 'bid'),
      poz('SL i TP w jednej świecy M1', 'liczone jako strata'),
      poz('Godziny wejścia (NY)', zasada(godzinyWejscia)),
      poz('Dni wejścia (NY)', zasada(dniWejscia)),
      poz('Granice SL', zasada((d) => granicePoziomu(d.sl))),
      poz('Granice TP', zasada((d) => granicePoziomu(d.tp))),
      poz('Zarządzanie pozycją', zasada((d) => zarzadzaniePozycja(d.zarzadzanie))),
      poz('Koniec pozycji', zasada((d) => koniecPozycji(d.trzymanie))),
      poz('Policzono', `${chwila(w.kiedy)}, ziarno ${w.ziarno}, wersja zasad ${w.kod}`)),
    el('p', { class: 'maly cichy' }, 'Koszty to założenia, a nie dane brokera. Wynik z przeszłości niczego nie obiecuje.'));
}

/** The same content whatever the order of keys. */
const slad = (x) => JSON.stringify(x, (_, v) => (v && typeof v === 'object' && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : 1))) : v));
const zasady = ({ warianty, ...d }) => slad(d);

/** The short form that the editor uses: only what a variant changes. */
function zmianyWariantu(baza, w) {
  const z = {};
  for (const rola of ['kontekst', 'sygnal', 'potwierdzenie']) {
    [w[rola]].flat().forEach((x, i) => {
      const droga = rola === 'sygnal' ? rola : `${rola}.${i}`;
      const b = rola === 'sygnal' ? baza.sygnal : baza[rola][i];
      for (const [k, v] of Object.entries(x.ustawienia)) if (slad(v) !== slad(b.ustawienia[k])) z[`${droga}.ustawienia.${k}`] = v;
      if (x.interwal !== b.interwal) z[`${droga}.interwal`] = x.interwal;
    });
  }
  for (const k of ['swiece', 'interwal']) if (w.waznosc[k] !== baza.waznosc[k]) z[`waznosc.${k}`] = w.waznosc[k];
  for (const k of ['godziny', 'sl', 'tp']) if (slad(w[k]) !== slad(baza[k])) z[k] = w[k];
  if (slad(w.dni) !== slad(baza.dni)) z.dni = w.dni || [];
  if (slad(w.trzymanie) !== slad(baza.trzymanie)) z.trzymanie = w.trzymanie || null;
  if (slad(w.zarzadzanie) !== slad(baza.zarzadzanie)) z.zarzadzanie = w.zarzadzanie || null;
  return z;
}

async function jeden(miejsce, id, nr, ctx) {
  const [w, katalog, strategie] = await Promise.all([pobierz(`/api/wyniki/${encodeURIComponent(id)}`), pobierz('/api/klocki'), pobierz('/api/strategie')]);
  const s = w.strategie[nr];
  if (!s) throw new Error('Nie ma takiej strategii w tym wyniku.');
  ctx.wstaw();
  const nazwy = new Map(katalog.klocki.map((k) => [k.id, k.nazwa]));
  const adres = `/api/wyniki/${encodeURIComponent(id)}/${nr}`;
  const transakcjeMiejsce = el('div', {}, laduje('transakcje'));
  const krzywaMiejsce = el('div', {}, laduje('krzywą'));
  const podzialMiejsce = el('div', {});
  const filtrLinia = el('div', { class: 'zmiana linia-filtra', id: 'linia-filtra', role: 'status' });
  const bladSejfu = el('p', { class: 'blad', role: 'alert' });
  let sejfOd = null;

  const naLiscieStrategii = (x) => strategie.find((y) => y.definicja && zasady(y.definicja) === zasady(x.definicja));

  const sejf = () => {
    if (s.sejf) {
      const x = s.sejf;
      return el('section', { class: 'blok', id: 'sejf', 'aria-label': 'Sejf' }, el('h2', {}, 'Wynik z sejfu'),
        el('p', {}, `${okres(w.sejf.od, w.sejf.do)}: dane, których test wcześniej nie widział.`),
        el('dl', { class: 'miary' }, miara(MIARY.transakcji.nazwa, liczba(x.n), 'W sejfie.'), miara(MIARY.srednia.nazwa, r(x.srednia, 2, 0), `Przedział 95%: ${przedzial(x.od, x.do)}.`),
          miara(MIARY.suma.nazwa, r(x.suma, 1), 'Razem w sejfie.'), miara(MIARY.obsuniecie.nazwa, r(-x.obsuniecie, 1), 'Spadek od szczytu w sejfie.')));
    }
    if (s.werdykt !== 'Obiecująca') return el('p', { class: 'maly cichy', id: 'brak-sejfu' }, 'Sejf z ostatnimi trzema latami cen otwiera się tylko dla werdyktu „Obiecująca”.');
    const szansa = s.szansa_w_sejfie;
    const powod = w.dane === 'syntetyczne' ? 'Sejf jest tylko dla wyników na prawdziwych cenach. Tego wyniku nie da się w nim sprawdzić.'
      : w.bez_sejfu || '';
    const guzik = powod ? null : el('button', {
      type: 'button', class: 'glowny', id: 'otworz-sejf',
      onclick: raz(async () => {
        if (!await potwierdz('Otworzyć sejf?', 'Sejf to ostatnie trzy lata cen, których żaden test nie widział. Otwiera się go tylko raz, dla wszystkich obiecujących strategii z tego wyniku naraz. Potem niczego nie da się poprawić i sprawdzić jeszcze raz.', 'Otwórz sejf, tylko raz')) return;
        bladSejfu.textContent = '';
        try { sejfOd = (await wyslij(`/api/wyniki/${encodeURIComponent(id)}/sejf`)).od; await ctx.odswiez(); }
        catch (e) { bladSejfu.textContent = e.message; }
      }),
    }, 'Otwórz sejf');
    return el('section', { class: 'blok', id: 'sejf', 'aria-label': 'Sejf' }, el('h2', {}, 'Sejf'),
      el('p', {}, powod || 'Strategia przeszła test. Ostatnie sprawdzenie to ostatnie trzy lata cen, zamknięte do tej pory. Można to zrobić tylko raz.'),
      !powod && szansa ? el('p', { id: 'szansa-w-sejfie' }, `Jeśli przewaga jest prawdziwa i się nie zmieniła, sejf potwierdzi ją w ${liczba(100 * szansa.przewaga)} przypadkach na 100. Strategia bez przewagi przeszłaby w ${liczba(100 * szansa.bez_przewagi)} na 100.`) : null,
      guzik, bladSejfu);
  };

  function doEdytora() {
    const jest = naLiscieStrategii(s);
    if (jest) { ctx.idz(`#/strategie/${jest.id}`); return; }
    otworzWEdytorze({ ...s.definicja, warianty: s.warianty.slice(1).map((v) => zmianyWariantu(s.warianty[0].definicja, v.definicja)) }, `wczytano zasady z wyniku z ${chwila(w.kiedy)}`);
  }
  function jeszczeRaz() {
    const znane = w.strategie.map((x) => [x, naLiscieStrategii(x)]);
    const brak = znane.filter(([, x]) => !x).map(([x]) => `„${x.nazwa}”`);
    powtorz({
      strategie: znane.filter(([, x]) => x).map(([, x]) => x.id), pary: w.zakres.pary, wszystkiePary: Object.keys(w.koszty.spread),
      od: dzien(w.zakres.od).split('.').reverse().join('-'), do_: dzien(w.zakres.do).split('.').reverse().join('-'),
      koszty: { spread: w.koszty.spread, poslizg: w.koszty.poslizg, swap: w.koszty.swap }, warianty: w.strategie.some((x) => x.warianty.length > 1),
      uwaga: `Ustawienia z wyniku z ${chwila(w.kiedy)}.${brak.length ? ` Pominięto ${brak.join(', ')}: na liście strategii nie ma już takich samych zasad.` : ''}`,
    });
  }
  const powtorka = w.strategie.some(naLiscieStrategii);
  // `kod` moves with every file of the program, `metoda` only with what can change a number
  const zmienioneZasady = ctx.stan && (ctx.stan.metoda ? w.metoda !== ctx.stan.metoda : w.kod !== ctx.stan.kod);

  const skocz = (nazwa, cel) => el('button', { type: 'button', class: 'maly', onclick: () => { const x = document.getElementById(cel); x.scrollIntoView({ block: 'start' }); x.focus({ preventScroll: true }); } }, nazwa);
  const sekcja = (sid, tytul, ...tresc) => el('section', { class: 'blok', id: sid, tabindex: -1, 'aria-label': tytul }, el('h2', {}, tytul), tresc);
  const odp = odpornosc(s);
  const procenty = naProcenty(s, (v) => konto.ustawRyzyko(v));
  const konto = symulator({ adres, s, ctx, naRyzyko: (v) => procenty?.ustaw(v) });

  wymien(miejsce, el('div', { class: 'wynik-uklad' },
    el('div', { class: 'wynik-glowne' },
      el('p', { class: 'maly' }, el('a', { href: '#/wynik' }, 'Wszystkie wyniki'), ' · ', el('a', { href: '#/porownanie' }, 'Porównaj')),
      el('h1', { tabindex: -1 }, s.nazwa),
      w.strategie.length > 1 ? el('nav', { class: 'skoki', 'aria-label': 'Strategie w tym wyniku' }, w.strategie.map((x, i) => el('a', { class: `przycisk maly${i === nr ? ' obecny' : ''}`, id: `w-wyniku-${i}`, href: `#/wynik/${id}/${i}`, 'aria-current': i === nr ? 'page' : null }, x.nazwa))) : null,
      el('div', { class: 'blok' },
        el('p', { class: 'werdykt', id: 'werdykt' }, znak(s.werdykt), zdanieWerdyktu(s)),
        czegoNieWidac(s),
        s.na_granicy ? el('p', { class: 'cichy', id: 'na-granicy' }, 'Wartość p po poprawce leży na granicy 5%: inne losowanie próbek mogłoby zmienić werdykt.') : null,
        el('p', { class: 'cichy', id: 'ile' }, `${transakcji(s.n)} · ${prob(w.proby)} w liczniku w chwili testu · ${opisDanych(w.dane)}`),
        w.szukanie ? el('p', { class: 'cichy', id: 'z-szukania' }, `Wybrana z ${liczba(w.szukanie.konfiguracji)} konfiguracji na wcześniejszych latach. Lat tego testu do wyboru nie używano. `, w.z_pliku ? null : el('a', { href: `#/automat/${w.szukanie.id}` }, 'Zobacz przeszukiwanie')) : null,
        zmienioneZasady ? el('p', { class: 'maly', id: 'stare-zasady' }, 'Policzone wcześniejszą wersją zasad. Ten sam test w tej wersji może dać inne liczby.') : null,
        miary(s, w, procenty?.wezel),
        el('details', {}, el('summary', {}, 'Zasady tej strategii'), el('p', {}, s.opis), grajace(s))),
      el('div', { class: 'przyciski dalej' },
        el('button', { type: 'button', id: 'do-edytora', onclick: doEdytora }, 'Otwórz w edytorze'),
        el('button', { type: 'button', id: 'powtorz', disabled: !powtorka, 'aria-describedby': powtorka ? null : 'powod-powtorki', onclick: jeszczeRaz }, 'Powtórz z tymi ustawieniami'),
        powtorka ? null : el('span', { class: 'maly cichy', id: 'powod-powtorki' }, 'Tych zasad nie ma już na liście strategii. Otwórz je w edytorze i zapisz.')),
      sejf(),
      el('div', { class: 'skoki' }, skocz('Krzywa', 'krzywa'), skocz('Konto', 'konto'), odp ? skocz('Skąd pochodzi wynik', 'odpornosc') : null, skocz('Klocki', 'klocki'), skocz('Podział', 'podzial'), skocz('Koszty', 'koszty'), skocz('Okna i warianty', 'okna'), skocz('Transakcje', 'transakcje')),
      sekcja('krzywa', 'Krzywa wyniku i obsunięcie', krzywaMiejsce),
      sekcja('konto', 'Symulator konta', konto.wezel),
      odp ? sekcja('odpornosc', 'Skąd pochodzi wynik', odp) : null,
      sekcja('klocki', 'Co daje każdy klocek', el('p', { class: 'maly cichy' }, 'Różnica to średni wynik z klockiem minus średni wynik bez niego. Gdy przedział przecina zero, nie widać, żeby klocek coś zmieniał.'), wklad(s, nazwy), losowePoziomy(s, nazwy)),
      sekcja('podzial', 'Wynik w podziale', filtrLinia, podzialMiejsce),
      sekcja('koszty', 'Koszty', koszty(s)),
      sekcja('okna', 'Okna testu i warianty', okna(s)),
      sekcja('transakcje', 'Transakcje', transakcjeMiejsce),
      sekcja('eksport', 'Zapisz na dysk', el('div', { class: 'przyciski' },
        el('a', { class: 'przycisk', href: `${adres}/transakcje.csv`, download: true }, 'Transakcje (CSV)'),
        el('a', { class: 'przycisk', href: `${adres}/strategia.json`, download: true }, 'Plik ustawień strategii'),
        el('a', { class: 'przycisk', href: `/api/wyniki/${encodeURIComponent(id)}/plik`, download: true }, 'Cały wynik')))),
    zalozenia(w, s)));
  wymien(podzialMiejsce, podzial(s, null).tresc);

  ctx.naStan((p) => {
    if (!sejfOd || p.od !== sejfOd) return;
    if (p.stan === 'gotowe') { sejfOd = null; ctx.odNowa(); }
    else if (p.stan === 'blad') { sejfOd = null; bladSejfu.textContent = p.komunikat; }
  });

  const zaladuj = async () => {
    let t;
    try { t = await pobierz(`${adres}/transakcje`); } catch (e) {
      if (!ctx.zywy()) return;
      for (const x of [krzywaMiejsce, transakcjeMiejsce]) wymien(x, ramkaBledu(e, { ponow: zaladuj }));
      return;
    }
    if (!ctx.zywy()) return;
    wymien(krzywaMiejsce, krzywe([{ nazwa: s.nazwa, kolor: 'var(--seria1)', t: t.wyjscie_t || [], r: t.r || [] }], { opis: 'Wynik narastająco w R i obsunięcie po czasie zamknięcia transakcji.' }),
      el('p', { class: 'maly cichy' }, 'Oś pozioma to czas zamknięcia transakcji. Pod spodem, ile brakowało do poprzedniego szczytu.'));
    let podzielone = null;
    const opisFiltra = (f) => {
      const co = Object.entries(f).filter(([, v]) => v !== '' && v !== null && v !== undefined).map(([k, v]) => (k === 'wynik' ? v : `${(PODZIALY[k] || k).replace(/^.(?=[a-ząćęłńóśźż])/, (x) => x.toLowerCase())}: ${nazwaGrupy(k, v, poraWejscia(s))}`));
      wymien(filtrLinia, co.length ? [el('span', {}, `Lista transakcji pokazuje teraz tylko: ${co.join(', ')}.`),
        el('button', { type: 'button', class: 'maly', id: 'do-listy', onclick: () => { const x = document.getElementById('transakcje'); x.scrollIntoView({ block: 'start' }); x.focus({ preventScroll: true }); } }, 'Pokaż listę'),
        el('button', { type: 'button', class: 'maly', id: 'wszystkie-transakcje', onclick: () => { lista.wyczysc(); ogloś('Lista pokazuje znowu wszystkie transakcje.'); } }, 'Pokaż wszystkie transakcje')] : null);
    };
    const lista = listaTransakcji(t, { adres, klucz: `${id}/${nr}`, podzial: s.podzial, pora: poraWejscia(s), zasady: (i) => s.warianty[t.wariant[i]].definicja, naFiltr: (f) => { opisFiltra(f); podzielone?.odNowa(); } });
    wymien(transakcjeMiejsce, lista.wezel);
    if (!lista.filtr) return;
    podzielone = podzial(s, lista);
    wymien(podzialMiejsce, podzielone.tresc);
    opisFiltra(lista.filtr());
  };
  zaladuj();
  return {};
}
