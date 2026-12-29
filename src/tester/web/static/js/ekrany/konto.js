// The account simulator on the screen of a result: how often its trades reach the target of an account before
// they break one of its limits. The server counts; here are the rules to choose from and the words of the answer.
import { wyslij, BladApi } from '../api.js';
import { el, wymien, pole, bladPola, ogloś } from '../dom.js';
import { liczba, r, transakcji, odmien, naLiczbe, doPola, BRAK } from '../format.js';
import { wspomnij, zapamietaj } from '../pamiec.js';
import { ramkaBledu } from '../bledy.js';

const PO_ZMIANIE = 400; // ms: a number is counted once it is typed, not digit by digit
const CICHO = 300; // ms: a quicker answer comes without „Liczę…” flashing before it
const ZAPAS = '300px 0px'; // counted a little before it is seen, so that the owner rarely waits

const zestaw = (nazwa, cel, dzienny, calkowity, podaza, dni_handlu, doba) => ({ nazwa, zasady: { cel, dzienny, calkowity, podaza, dni_handlu, termin: null, doba } });
// Where the numbers come from, and when they were read: docs/moduly/web.md. No names of firms on the screen.
const ZESTAWY = new Map([
  ['dwa-1', zestaw('Dwa etapy: etap 1', 10, 5, 10, false, 4, 'polska')],
  ['dwa-2', zestaw('Dwa etapy: etap 2', 5, 5, 10, false, 4, 'polska')],
  ['jeden-podaza', zestaw('Jeden etap, limit podąża za saldem', 10, 3, 10, true, 0, 'polska')],
  ['jeden-ciasny', zestaw('Jeden etap, ciasny limit', 10, 3, 6, false, 2, 'nowy_jork')],
]);
const DOMYSLNY = 'dwa-1';
const WLASNE = 'wlasne';
const ODKAD = [['nie', 'kapitału początkowego'], ['tak', 'najwyższego salda z końca dnia']];
const DOBY = [['polska', 'o północy w Polsce'], ['nowy_jork', 'o 17:00 w Nowym Jorku']];

export const dobreRyzyko = (v) => v > 0 && v <= 10;

const proc = (x) => (Number.isFinite(x) ? `${liczba(x, 0, 4)}%` : BRAK);
const ZERO = '0\u00a0R';
const dni = (n) => `${liczba(n)} ${odmien(n, 'dzień', 'dni', 'dni')}`;
/** Of a hundred. Never 0 or 100: a drawn sample is no reason to call anything impossible or certain. */
const naSto = (p) => (100 * p < 0.5 ? 'mniej niż 1' : 100 * p >= 99.5 ? 'ponad 99' : liczba(Math.round(100 * p)));

/** What the field says. A text that is no number goes to the program as it is, so that it is not taken for an empty field. */
function wartosc(okienko) {
  const t = okienko.value.trim();
  const v = naLiczbe(t);
  return !t ? null : Number.isFinite(v) ? v : t;
}

function zdanieZasad(z) {
  const dzienny = z.dzienny === null ? 'bez limitu dziennego' : `limit dzienny ${proc(z.dzienny)}`;
  const handel = z.dni_handlu ? `co najmniej ${Number.isFinite(z.dni_handlu) ? `${liczba(z.dni_handlu, 0, 2)} ${odmien(z.dni_handlu, 'dzień', 'dni', 'dni')}` : BRAK} handlu` : 'bez wymaganej liczby dni handlu';
  const termin = z.termin === null ? 'bez terminu' : `termin ${Number.isFinite(z.termin) ? dni(z.termin) : BRAK}`;
  return `Cel ${proc(z.cel)}, ${dzienny}, limit całkowity ${proc(z.calkowity)} od ${ODKAD[Number(z.podaza)][1]}, ${handel}, ${termin}.`;
}

/** The answer in one sentence: about the risk that the owner chose, and never without what luck alone gives. */
function zdanieGlowne(o) {
  if (o.tryb === 'brak') return `Symulacja potrzebuje co najmniej 30 transakcji, a ten wynik ${o.n ? `ma ${liczba(o.n)}` : 'nie ma żadnej'}.`;
  const w = o.wiersze.find((x) => x.twoje);
  const przy = `Przy ryzyku ${proc(w.ryzyko)}`;
  const zero = naSto(w.zero.cel);
  if (o.tryb === 'malo') return `${transakcji(o.n)} to za mało, żeby mówić o szansach tej strategii. Tabela pokazuje, ile daje samo szczęście przy jej tempie gry i średnim wyniku ${ZERO}. ${przy} do celu dochodzi ${zero} na 100 podejść.`;
  const test = naSto(w.test.cel);
  if (o.tryb === 'sejf') return `Sejf nie potwierdził przewagi z testu, więc na nią nie licz. ${przy} gra ze średnim wynikiem ${ZERO} dochodzi do celu w ${zero} na 100 podejść. Tylko gdyby wrócił wynik z testu, byłoby to ${test}.`;
  if (o.tryb === 'przewaga') return `${przy} do celu dochodzi ${test} na 100 podejść, jeśli przewaga jest taka jak w teście. Przy dolnej granicy przedziału 95% dochodzi ${naSto(w.dol)}, przy górnej ${naSto(w.gora)}, a bez żadnej przewagi ${zero}.`;
  if (o.tryb === 'strata') return `Ta strategia w teście traciła. ${przy} dochodzi do celu w ${test} na 100 podejść, a gra ze średnim wynikiem ${ZERO} w ${zero}.`;
  return `Test nie wykazał przewagi, więc o przejściu decyduje tu głównie szczęście. ${przy} gra ze średnim wynikiem ${ZERO} dochodzi do celu w ${zero} na 100 podejść, a ta strategia w ${test}, jeśli jej średni wynik z testu się utrzyma.`;
}

const pod = (tekst) => el('div', { class: 'cichy maly' }, tekst);

function zakres(w) {
  if (!Number.isFinite(w.dol) || !Number.isFinite(w.gora)) return null;
  const [a, b] = [Math.min(w.dol, w.gora), Math.max(w.dol, w.gora)].map(naSto);
  return pod(a === b && a === naSto(w.test.cel) ? 'w całym zakresie' : `od ${a} do ${b}`);
}

/** Half of the attempts that got there needed less; under it the middle half of them, in the same unit. */
function czasDoCelu(kwartyle) {
  if (!kwartyle) return BRAK;
  const wDniach = kwartyle[1] <= 45;
  const t = (x) => (wDniach ? liczba(Math.round(x)) : liczba(x / 30.4, 1));
  const [a, b, c] = kwartyle;
  return [wDniach ? dni(Math.round(b)) : `${t(b)} mies.`, pod(`od ${t(a)} do ${t(c)}`)];
}

function tabelka(o, z) {
  // too few trades to speak of the strategy: the only chance shown is the one that luck gives, and it is called so
  const samoSzczescie = o.tryb === 'malo';
  const kolumny = [
    [samoSzczescie ? 'Dojdzie do celu bez przewagi' : 'Dojdzie do celu', (x, w) => [`${naSto(x.cel)} na 100`, samoSzczescie ? null : zakres(w)]],
    samoSzczescie ? null : ['Bez przewagi', (x, w) => `${naSto(w.zero.cel)} na 100`],
    z.dzienny === null ? null : ['Złamie limit dzienny', (x) => naSto(x.dzienny)],
    ['Złamie limit całkowity', (x) => naSto(x.calkowity)],
    [`Bez rozstrzygnięcia w ${z.termin === null ? '2 lata' : dni(o.dni_najdalej)}`, (x) => naSto(x.nic)],
    ['Czas do celu', (x) => czasDoCelu(x.dni)],
  ].filter(Boolean);
  return el('table', {},
    el('thead', {}, el('tr', {}, el('th', { scope: 'col' }, 'Ryzyko'), kolumny.map(([n]) => el('th', { scope: 'col', class: 'l lamany' }, n)))),
    el('tbody', {}, o.wiersze.map((w) => el('tr', { class: w.twoje ? 'twoje' : null },
      el('th', { scope: 'row' }, proc(w.ryzyko), w.twoje ? el('div', { class: 'maly' }, 'Twoje') : null, w.mniej_dokladne ? pod('mniej dokładne') : null),
      kolumny.map(([, tresc]) => el('td', { class: 'l' }, tresc(samoSzczescie ? w.zero : w.test, w)))))));
}

function uwagiPodTabela(o, z) {
  const dzienny = z.dzienny !== null;
  return [
    `Liczą się tylko zamknięte transakcje. Firmy patrzą też na otwarte pozycje, więc limit ${dzienny ? 'dzienny ' : ''}bywa złamany częściej, niż pokazuje tabela.`,
    o.wiersze.some((w) => w.mniej_dokladne) ? [
      'W wierszach z dopiskiem „mniej dokładne” kilka otwartych pozycji albo jedna duża strata może sama przesądzić o limicie.',
      dzienny ? ' Szansa złamania limitu dziennego jest tam zwykle większa, czasem o 20 na 100.' : '',
      o.naraz > 1 ? ` W tym wyniku bywało otwartych do ${liczba(o.naraz)} pozycji naraz.` : ''] : null,
    'To transakcje z przeszłości ułożone na nowo, a nie prognoza.',
  ].filter(Boolean).map((t) => el('p', { class: 'maly cichy' }, t));
}

function jakLiczymy(s, podejsc) {
  return [
    'Program losuje tygodnie z testu, po kilka kolejnych. Zostają więc serie strat i dni, w których traciło kilka par naraz.',
    `Podejście to jeden start od kapitału początkowego do celu albo do złamania limitu. Program robi ich ${liczba(podejsc)}. Ryzyko to stały procent kapitału początkowego.`,
    `Bez przewagi: te same transakcje i te same straty, a zyski zmienione tak, żeby średni wynik był równy ${ZERO}.${s.losowe?.srednia < 0 ? ` Losowe wejścia miały w tym teście średnio ${r(s.losowe.srednia, 2, 0)}, więc wypadłyby jeszcze gorzej.` : ''}`,
    'Strata dzienna liczy się od salda z początku doby, w dniu zamknięcia transakcji. Dotknięcie limitu to złamanie. Gdy cel i limit wypadają tego samego dnia, liczy się limit.',
    'Dni handlu to dni, w których strategia wchodzi. Gdy cel przychodzi wcześniej, podejście kończy się dopiero wtedy, gdy uzbiera się ich dość, i po drodze nic już nie traci. Jeśli dograsz je najmniejszą pozycją, skończysz szybciej.',
    'Zakres pod szansą: tyle podejść doszłoby do celu, gdyby prawdziwy średni wynik leżał na dolnej albo górnej granicy przedziału 95%.',
    'Zakres pod czasem do celu: tyle trwała środkowa połowa podejść, które do niego doszły.',
    'Nie liczymy zasady najlepszego dnia, zakazu gry przy wiadomościach ani innych warunków z regulaminu.',
    'Zestawy sprawdziliśmy w regulaminach dwóch firm 28.12.2026. Firmy zmieniają zasady, więc porównaj liczby ze swoim regulaminem.',
    'Symulacja nie jest nową próbą i nie zmienia werdyktu.',
  ].map((t) => el('li', {}, t));
}

/** `naRyzyko`: hears about the risk typed here, because the field at the top of the result means the same. */
export function symulator({ adres, s, ctx, naRyzyko }) {
  const zapisane = wspomnij('konto') ?? {};
  let wybrany = zapisane.zestaw === WLASNE || ZESTAWY.has(zapisane.zestaw) ? zapisane.zestaw : DOMYSLNY;
  let wlasne = zapisane.wlasne ?? null;
  let numer = 0; // of the newest question; an answer to an older one is dropped
  let zegar = 0;
  let widziany = false;

  const okienko = (k, atrybuty) => el('input', { id: `konto-${k}`, class: 'liczba krotkie', inputmode: 'decimal', autocomplete: 'off', ...atrybuty });
  const lista = (k, opcje, naZmiane) => el('select', { id: `konto-${k}`, onchange: naZmiane }, opcje.map(([v, n]) => el('option', { value: v }, n)));
  const zasada = (e) => { bladPola(e.target, ''); naWlasne(); };
  const pola = {
    cel: okienko('cel', { oninput: zasada }), dzienny: okienko('dzienny', { oninput: zasada, placeholder: 'brak' }), calkowity: okienko('calkowity', { oninput: zasada }),
    podaza: lista('podaza', ODKAD, zasada), dni_handlu: okienko('dni_handlu', { oninput: zasada, inputmode: 'numeric' }), termin: okienko('termin', { oninput: zasada, inputmode: 'numeric', placeholder: 'brak' }),
    doba: lista('doba', DOBY, zasada),
  };
  const ryzyko = okienko('ryzyko', { value: doPola(wspomnij('ryzyko_procent') ?? 1), oninput: () => {
    bladPola(ryzyko, '');
    const v = wartosc(ryzyko);
    if (dobreRyzyko(v)) { zapamietaj('ryzyko_procent', v); naRyzyko(v); }
    odNowa();
  } });
  const zestawy = lista('zestaw', [...[...ZESTAWY].map(([k, z]) => [k, z.nazwa]), [WLASNE, 'Własne']], () => {
    wybrany = zestawy.value;
    if (wybrany !== WLASNE) wypelnij(ZESTAWY.get(wybrany).zasady);
    else {
      // chosen for the first time, there is nothing to bring back: the numbers in the fields are the start
      if (wlasne) wypelnij(wlasne); else wlasne = zasady();
      zmien.open = true;
    }
    zapisz();
    odNowa();
  });

  const linia = el('p', { id: 'konto-zasady' });
  const zmien = el('details', { id: 'konto-zmien' }, el('summary', {}, 'Zmień zasady'), el('div', { class: 'rzad od-gory' },
    pole('Cel zysku (%)', pola.cel), pole('Limit straty dziennej (%)', pola.dzienny), pole('Limit straty całkowitej (%)', pola.calkowity),
    pole([el('span', { class: 'sr' }, 'Limit straty całkowitej: '), 'Liczony od'], pola.podaza), pole('Najmniej dni handlu', pola.dni_handlu), pole('Termin w dniach', pola.termin), pole('Doba zaczyna się', pola.doba)));
  const ustawienia = el('div', {}, el('div', { class: 'rzad od-gory' }, pole('Zasady konta', zestawy), pole('Ryzyko na transakcję', ryzyko, el('span', { class: 'cichy' }, '% konta'))), linia, zmien);
  const zdanie = el('p', { id: 'konto-zdanie', role: 'status' });
  const tabela = el('div', { id: 'konto-tabela', class: 'przewijane' }, el('p', { class: 'laduje' }, 'Liczę…'));
  const uwagi = el('div', { id: 'konto-uwagi' });
  const lekcja = el('ul', {});
  const jak = el('details', { id: 'konto-jak', hidden: true }, el('summary', {}, 'Jak to liczymy'), lekcja);

  const zasady = () => ({ ...Object.fromEntries(['cel', 'dzienny', 'calkowity', 'dni_handlu', 'termin'].map((k) => [k, wartosc(pola[k])])), podaza: pola.podaza.value === 'tak', doba: pola.doba.value });
  const zapisz = () => zapamietaj('konto', { zestaw: wybrany, wlasne });

  function wypelnij(z) {
    for (const [k, p] of Object.entries(pola)) {
      const v = z[k] ?? null;
      p.value = k === 'podaza' ? (v ? 'tak' : 'nie') : k === 'doba' ? v ?? 'polska' : doPola(v);
      bladPola(p, '');
    }
  }

  function naWlasne() {
    zestawy.value = wybrany = WLASNE;
    wlasne = zasady();
    zapisz();
    odNowa();
  }

  function odNowa() {
    linia.textContent = zdanieZasad(zasady());
    numer++;
    clearTimeout(zegar);
    if (!widziany) return;
    tabela.setAttribute('aria-busy', 'true');
    zegar = setTimeout(licz, PO_ZMIANIE);
  }

  async function licz() {
    if (!ctx.zywy()) return;
    const moj = ++numer;
    const pytanie = { ryzyko: wartosc(ryzyko), ...zasady() };
    const aktualne = () => moj === numer && ctx.zywy();
    const powoli = setTimeout(() => {
      if (!aktualne() || !tabela.hasAttribute('aria-busy')) return;
      // the place of the sentence is kept, so that the table under it does not jump
      zdanie.style.minHeight = `${zdanie.offsetHeight}px`;
      zdanie.textContent = 'Liczę…';
    }, CICHO);
    try {
      const o = await wyslij(`${adres}/konto`, pytanie);
      if (aktualne()) pokaz(o, pytanie);
    } catch (e) {
      if (aktualne()) odmowa(e);
    } finally { clearTimeout(powoli); }
  }

  function czysto(zly = null, tekst = '') {
    tabela.removeAttribute('aria-busy');
    zdanie.style.minHeight = '';
    for (const p of [ryzyko, ...Object.values(pola)]) bladPola(p, p === zly ? tekst : '');
  }

  function pokaz(o, pytanie) {
    const brak = o.tryb === 'brak';
    const tresc = brak ? [null, null] : [tabelka(o, pytanie), uwagiPodTabela(o, pytanie)];
    czysto();
    zdanie.textContent = zdanieGlowne(o);
    wymien(tabela, tresc[0]);
    wymien(uwagi, tresc[1]);
    wymien(lekcja, jakLiczymy(s, o.podejsc));
    ustawienia.hidden = jak.hidden = brak;
  }

  function odmowa(e) {
    const zly = e instanceof BladApi && e.status === 422 ? (e.pole === 'ryzyko' ? ryzyko : pola[e.pole]) : null;
    czysto(zly, e.message);
    zdanie.textContent = '';
    wymien(uwagi);
    if (!zly) { wymien(tabela, ramkaBledu(e, { ponow: jeszczeRaz })); return; }
    wymien(tabela);
    if (zmien.contains(zly)) zmien.open = true;
    ogloś(e.message); // the owner is still in the field, so a reader would not come across the text under it
  }

  async function jeszczeRaz() {
    await licz();
    // the button is gone with its frame, and the focus with it
    if (document.activeElement === document.body) tabela.closest('section')?.focus({ preventScroll: true });
  }

  zestawy.value = wybrany;
  wypelnij(wybrany === WLASNE ? wlasne ?? ZESTAWY.get(DOMYSLNY).zasady : ZESTAWY.get(wybrany).zasady);
  odNowa();
  const wezel = el('div', {},
    el('p', { class: 'maly cichy' }, 'Program układa transakcje z testu w nowe kolejności, całymi tygodniami, i sprawdza, jak często konto dochodzi do celu, zanim złamie limit.'),
    ustawienia, zdanie, tabela, uwagi, jak);
  const oko = new IntersectionObserver((x) => {
    if (!x.some((y) => y.isIntersecting)) return;
    oko.disconnect();
    widziany = true;
    licz();
  }, { rootMargin: ZAPAS });
  oko.observe(wezel);
  return {
    wezel,
    ustawRyzyko(v) {
      if (wartosc(ryzyko) === v) return;
      ryzyko.value = doPola(v);
      bladPola(ryzyko, '');
      odNowa();
    },
  };
}
