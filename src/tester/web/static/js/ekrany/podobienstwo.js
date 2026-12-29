// Under the comparison: which of the chosen strategies earn and lose together. The server counts, here are the words.
import { wyslij } from '../api.js';
import { el, wymien } from '../dom.js';
import { chwila, liczba, odmien, procent, strategii, BRAK } from '../format.js';
import { ramkaBledu } from '../bledy.js';
import { graneRazem } from './razem.js';

const CICHO = 300; // ms: a quicker answer comes without „Liczę…” flashing before it
const NA_POCZATEK = 10; // pairs; twelve strategies make 66 of them
const NAZWANE = 3; // left out strategies listed by name; a longer list would hide the sentence

const SLOWA = { prawie: 'prawie to samo', podobne: 'podobne', rozne: 'różne', odwrotne: 'odwrotne' };
const GRANE_RAZEM = new Set(['prawie', 'podobne']); // what the table is read for
const O_DWOCH = {
  prawie: 'to prawie to samo.',
  podobne: 'są podobne: ich lepsze i gorsze tygodnie często wypadają razem.',
  rozne: 'są różne: ich dobre i złe tygodnie nie idą w parze.',
  odwrotne: 'są odwrotne: lepsze tygodnie jednej częściej wypadają w gorszych tygodniach drugiej.',
};
const POWODY = {
  okres: () => 'nie mają wspólnego okresu testu',
  malo: (p, o) => `tygodni, w których grały obie: ${liczba(p.razem)}, potrzeba ${liczba(o.min_tygodni)}`,
  stale: () => 'jedna z nich miała w każdym tygodniu ten sam wynik',
};

const zachowuja = (n) => `${odmien(n, 'zachowuje', 'zachowują', 'zachowuje')} się`;

const policzonePary = (o) => o.pary.filter((p) => o.policzone.includes(p.a) && o.policzone.includes(p.b));

/** One decimal where it matters: four copies and a different one give 1.5, which is neither one nor two. */
function niezaleznych(ile) {
  const k = ile < 3 ? Math.round(ile * 10) / 10 : Math.round(ile);
  return `jak ok. ${liczba(k, 0, 1)} ${k % 1 ? 'niezależnej strategii' : odmien(k, 'niezależna strategia', 'niezależne strategie', 'niezależnych strategii')}`;
}

/** The answer in one sentence. */
function zdanieGlowne(o) {
  if (o.roznych === null) return `Za mało danych, żeby porównać te ${strategii(o.strategii)}.`;
  const n = o.policzone.length;
  const kto = n === o.strategii ? `Te ${strategii(n)}` : `${liczba(n)} z ${liczba(o.strategii)} strategii`;
  if (n === 2) return `${kto} ${O_DWOCH[policzonePary(o)[0].jak]}`;
  return `${kto} ${zachowuja(n)} ${policzonePary(o).every((p) => p.jak === 'prawie') ? 'prawie jak jedna' : niezaleznych(o.roznych)}.`;
}

/** What the number in the sentence does not say on its own. */
function dopiski(o, nazwy) {
  if (o.roznych === null) return [];
  const lista = (x) => (x.length <= NAZWANE ? `: ${x.map((i) => `„${nazwy[i]}”`).join(', ')}` : '');
  const pominiete = nazwy.map((_, i) => i).filter((i) => !o.policzone.includes(i));
  const pary = policzonePary(o);
  const osobne = o.policzone.filter((i) => pary.every((p) => !GRANE_RAZEM.has(p.jak) || (p.a !== i && p.b !== i)));
  const razemObok = o.pary.some((p) => GRANE_RAZEM.has(p.jak) && !pary.includes(p));
  return [
    o.policzone.length > 2 && osobne.length && osobne.length < o.policzone.length ? `${osobne.length === 1 ? 'Różni się od wszystkich pozostałych' : 'Różnią się od wszystkich pozostałych'}${osobne.length <= NAZWANE ? lista(osobne) : `: ${strategii(osobne.length)}`}.` : null,
    o.policzone.length > 2 && pary.some((p) => p.jak === 'odwrotne') ? 'Są wśród nich pary odwrotne: lepsze tygodnie jednej częściej wypadają w gorszych tygodniach drugiej.' : null,
    pominiete.length ? `${pominiete.length === 1 ? 'Pozostała ma' : 'Pozostałe mają'} z nimi za mało wspólnych danych${lista(pominiete)}.${razemObok ? ' Podobne pary z ich udziałem pokazuje tabela.' : ''}` : null,
  ].filter(Boolean);
}

function jakLiczymy(o) {
  return [
    'Program sumuje wynik każdej strategii w R w każdym tygodniu wspólnego okresu testu i sprawdza, czy dobre i złe tygodnie idą w parze. Tydzień bez transakcji liczy się jako 0, a transakcja należy do tygodnia, w którym się zaczęła.',
    'Liczba obok słowa to korelacja tych tygodni: 1 znaczy, że idą razem, 0, że nie mają związku, a −1, że idą przeciwnie. „Prawie to samo” zaczyna się od 0,7, „podobne” od 0,3, a „odwrotne” od −0,3 w dół.',
    'Wspólne wejście ma odpowiednik w drugiej strategii: ta sama para walut, ten sam kierunek i ta sama doba od 17:00 w Nowym Jorku. Procent liczy się ze wszystkich wejść obu strategii.',
    `Potrzeba co najmniej ${liczba(o.min_tygodni)} tygodni, w których grały obie. Im krótszy wspólny okres, tym więcej w tej liczbie przypadku.`,
    '„Ok. 2 niezależne strategie” znaczy, że te strategie grane razem, po równo, wahają się tak jak 2 strategie bez żadnego związku. Wiele słabych podobieństw też zmniejsza tę liczbę, a przy krótkim teście także przypadek. Pary odwrotne jej nie zwiększają.',
    'Porównanie nie jest nową próbą i nie zmienia werdyktu.',
  ].map((t) => el('li', {}, t));
}

function wiersz(p, o, nazwa) {
  const jak = p.powod
    ? ['za mało danych', el('div', { class: 'cichy maly' }, POWODY[p.powod](p, o))]
    : [el(GRANE_RAZEM.has(p.jak) ? 'strong' : 'span', { class: 'slowo' }, SLOWA[p.jak]), ' ', el('span', { class: 'bez-lamania' }, liczba(p.korelacja, 2))];
  return el('tr', { 'data-jak': p.jak ?? 'brak' },
    el('th', { scope: 'row' }, nazwa(p.a)), el('th', { scope: 'row' }, nazwa(p.b)), el('td', {}, jak),
    el('td', { class: 'l' }, p.wspolne === null ? BRAK : procent(100 * p.wspolne)), el('td', { class: 'l' }, liczba(p.tygodni)));
}

const powtorzona = (lista, x) => lista.filter((y) => y.nazwa === x.nazwa).length > 1;
const podpisy = (lista) => lista.map((x) => (powtorzona(lista, x) ? `${x.nazwa} (${chwila(x.kiedy)})` : x.nazwa));

/** `pokaz(lista)`: strategies in the order of the screen, each with `wynik`, `nr`, `nazwa` and `kiedy`. */
export function podobienstwo(ctx) {
  let numer = 0; // of the newest question; an answer to an older one is dropped
  let policzone = null; // what the section shows now: the same choice drawn again asks nothing
  let wszystkie = false;
  const tytul = el('h2', { id: 'podobienstwo-tytul', tabindex: -1 }, 'Czy to różne strategie?');
  const zdanie = el('p', { id: 'podobienstwo-zdanie', role: 'status' });
  const obok = el('div', {});
  const tresc = el('div', { id: 'podobienstwo-tresc' });
  const wezel = el('section', { id: 'podobienstwo', 'aria-labelledby': 'podobienstwo-tytul', hidden: true }, tytul, zdanie, obok,
    el('p', { class: 'maly cichy' }, 'Podobne strategie grane naraz to większe ryzyko na jednym zakładzie, a dodatni wynik kilku podobnych to jedno potwierdzenie.'), tresc);

  function tabela(o, lista) {
    // the same strategy may come from two tests, and then only the date tells them apart
    const nazwa = (i) => [lista[i].nazwa, powtorzona(lista, lista[i]) ? el('div', { class: 'cichy maly' }, chwila(lista[i].kiedy)) : null];
    const wiersze = o.pary.map((p) => wiersz(p, o, nazwa));
    const nadmiar = wiersze.slice(NA_POCZATEK);
    const th = (n, klasa) => el('th', { scope: 'col', class: klasa }, n);
    const ukladaj = () => {
      for (const w of nadmiar) w.hidden = !wszystkie;
      guzik.textContent = wszystkie ? `Pokaż tylko ${NA_POCZATEK} najbardziej podobnych` : `Pokaż wszystkie pary (${liczba(wiersze.length)})`;
      guzik.setAttribute('aria-expanded', String(wszystkie));
    };
    const guzik = el('button', { type: 'button', class: 'maly', id: 'wszystkie-pary', 'aria-controls': 'tabela-podobienstwa', onclick: () => {
      wszystkie = !wszystkie;
      ukladaj();
      // the button moves away with the end of the table: reading goes on from the first new row
      if (wszystkie) nadmiar[0].querySelector('th').focus({ preventScroll: true });
      else guzik.scrollIntoView({ block: 'nearest' });
    } });
    ukladaj();
    nadmiar[0]?.querySelector('th').setAttribute('tabindex', '-1');
    return [
      el('div', { class: 'przewijane' }, el('table', { id: 'tabela-podobienstwa' },
        el('caption', { class: 'sr' }, 'Pary strategii, od najbardziej podobnych'),
        el('thead', {}, el('tr', {}, th('Strategia'), th('Druga strategia'), th('Podobieństwo'), th('Wspólne wejścia', 'l lamany'), th('Wspólnych tygodni', 'l lamany'))),
        el('tbody', {}, wiersze))),
      nadmiar.length ? guzik : null,
    ];
  }

  function wstaw(tekst, poZdaniu, tresci) {
    tresc.removeAttribute('aria-busy');
    zdanie.textContent = tekst;
    wymien(obok, poZdaniu.map((t) => el('p', { class: 'maly' }, t)));
    wymien(tresc, tresci);
  }

  async function licz(lista) {
    const moj = ++numer;
    const aktualne = () => moj === numer && ctx.zywy();
    tresc.setAttribute('aria-busy', 'true');
    const powoli = setTimeout(() => { if (aktualne()) { zdanie.textContent = 'Liczę…'; wymien(obok); } }, CICHO);
    try {
      const o = await wyslij('/api/wyniki/podobienstwo', { strategie: lista.map(({ wynik, nr }) => ({ wynik, nr })) });
      if (!aktualne()) return;
      const jak = tresc.querySelector('details')?.open; // it may have been opened while the server was counting
      wstaw(zdanieGlowne(o), dopiski(o, podpisy(lista)),
        [tabela(o, lista), el('details', { open: jak }, el('summary', {}, 'Jak to liczymy'), el('ul', {}, jakLiczymy(o))), graneRazem(o.razem, podpisy(lista))]);
    } catch (e) {
      if (!aktualne()) return;
      policzone = null;
      // too many strategies at once is an answer, not a failure: the same question would end the same way
      if (e.pole === 'strategie') wstaw(e.message, [], []);
      else wstaw('', [], ramkaBledu(e, { ponow: () => jeszczeRaz(lista) }));
    } finally { clearTimeout(powoli); }
  }

  async function jeszczeRaz(lista) {
    await licz(lista);
    // the button is gone with its frame, and the focus with it
    if (document.activeElement === document.body) tytul.focus({ preventScroll: true });
  }

  return {
    wezel,
    pokaz(lista) {
      wezel.hidden = lista.length < 2;
      if (wezel.hidden) { numer++; policzone = null; wstaw('', [], []); return; }
      const klucz = lista.map((x) => `${x.wynik}/${x.nr}`).join();
      if (klucz === policzone) return;
      policzone = klucz;
      licz(lista);
    },
  };
}
