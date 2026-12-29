import { pobierz, wyslij } from './api.js';
import { el, wymien, potwierdz, ogloś, dialog, laduje, raz } from './dom.js';
import { liczba, prob, odmien } from './format.js';
import { wczytajPamiec, dokonczPamiec, wspomnij, zapamietaj, zagrozonySzkic } from './pamiec.js';
import { pilnujBledow, ramkaBledu, zglosBlad, ustawProgram } from './bledy.js';
import { panelPostepu, wstawPanel, ileProcent } from './postep.js';
import * as aktualizacja from './aktualizacja.js';
import * as strategie from './ekrany/strategie.js';
import * as test from './ekrany/test.js';
import * as automat from './ekrany/automat.js';
import * as wynik from './ekrany/wynik.js';
import * as porownanie from './ekrany/porownanie.js';
import * as dane from './ekrany/dane.js';

const EKRANY = {
  strategie: [strategie, 'Strategie'], test: [test, 'Test'], automat: [automat, 'Automat'], wynik: [wynik, 'Wynik'], porownanie: [porownanie, 'Porównanie'], dane: [dane, 'Dane'],
};
const PO_SEKUNDZIE = 1000; // a shorter wait is not worth a message that flashes
const $ = (id) => document.getElementById(id);

/** Thrown inside a screen that was left before its data came; nobody has to see it. */
class Porzucony extends Error {}

let stan = null;
let ekran = {};
let nazwaEkranu = '';
let biezacyHash = '';
let offline = false;
let zamkniety = false;
let pamietam = false; // what was put away before is known only once the memory has been read
let zegar = 0;
let schowana = Number(sessionStorage.getItem('schowana-praca')) || 0;
const sluchacze = new Set();

function kontekst(moj, miejsce, wstaw) {
  const zywy = () => moj === ekran && !zamkniety;
  return {
    get stan() { return stan; },
    zywy,
    /** Call it once the data is here: it puts the new screen in place of the old one. */
    wstaw() { if (!zywy()) throw new Porzucony(); wstaw(); },
    // Screens add listeners; they are dropped when the screen is left.
    naStan(f) { if (zywy()) { sluchacze.add(f); if (stan?.praca) f(stan.praca, false); } },
    odswiez: () => odpytaj(),
    /** The owner has already seen how this job ended, or put the message away. */
    obejrzana: (p) => p.od === schowana,
    // A new address for the screen that is already shown, without drawing it again.
    zastap(hash) { if (!zywy()) return; history.replaceState(null, '', hash); biezacyHash = hash; },
    idz(hash) { if (zywy()) location.hash = hash; },
    odNowa() { if (zywy()) odNowa(); },
  };
}

function odNowa() {
  biezacyHash = '';
  return pokaz();
}

async function pokaz() {
  if (zamkniety) return;
  const hash = location.hash || '#/strategie';
  if (hash === biezacyHash) return;
  const [, nazwa = 'strategie', ...parametry] = hash.split('/');
  const znany = nazwa in EKRANY ? nazwa : 'strategie';
  const [modul, tytul] = EKRANY[znany];
  const pierwszy = !biezacyHash && !nazwaEkranu;
  const tenSam = nazwaEkranu === znany;
  biezacyHash = hash;
  nazwaEkranu = znany;
  for (const a of document.querySelectorAll('header nav a')) {
    if (a.dataset.ekran === znany) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  }
  const stary = ekran;
  ekran = {};
  const moj = ekran;
  sluchacze.clear();
  stary.zamknij?.();
  for (const d of document.querySelectorAll('dialog')) d.close();
  $('blad-strony').hidden = true;
  tytulKarty();

  // The old view stays until the data of the new one is here, so the page neither blinks nor loses its place.
  const tresc = $('tresc');
  const przewiniecie = tenSam ? window.scrollY : 0;
  const fokus = tenSam ? document.activeElement?.id : null;
  const miejsce = el('div', {});
  tresc.setAttribute('aria-busy', 'true');
  tresc.inert = true; // what is typed now would go into the view that is just leaving
  const czekam = setTimeout(() => { if (moj === ekran) wymien(tresc, laduje('ekran')); }, PO_SEKUNDZIE);
  const wstaw = () => {
    clearTimeout(czekam);
    tresc.removeAttribute('aria-busy');
    tresc.inert = false;
    wymien(tresc, miejsce);
  };
  try {
    Object.assign(moj, await modul.pokaz(miejsce, parametry.map(decodeURIComponent), kontekst(moj, miejsce, wstaw)));
  } catch (e) {
    if (moj !== ekran || e instanceof Porzucony) return;
    zglosBlad(e);
    wstaw();
    moj.blad = true;
    wymien(miejsce, el('h1', { tabindex: -1 }, tytul), ramkaBledu(e, { ponow: odNowa, wstep: 'Nie udało się pokazać tego ekranu. Wyniki i strategie na dysku są nienaruszone.' }));
  } finally {
    clearTimeout(czekam);
  }
  if (moj !== ekran) return;
  // `przewin`: a screen that shows something else than a moment ago says where to start and what to focus
  const zostaje = tenSam && moj.przewin === undefined;
  window.scrollTo(0, zostaje ? przewiniecie : moj.przewin || 0);
  if (pierwszy || miejsce.contains(document.activeElement)) return;
  const cel = document.getElementById(zostaje ? fokus : moj.fokus) || (zostaje ? null : miejsce.querySelector('h1'));
  cel?.focus({ preventScroll: true });
}

// --- the job that runs in the background

const panel = panelPostepu({ krotki: true });
// The screen of one search has no buttons for the queue, so there the bar keeps its own.
const widacKolejke = () => nazwaEkranu === 'automat' && Boolean($('kolejka'));
const swojPanel = (p) => (p.rodzaj === 'test' && nazwaEkranu === 'test') || (p.rodzaj === 'dane' && nazwaEkranu === 'dane') || (p.rodzaj === 'szukanie' && widacKolejke());
const adresWyniku = (p) => (p.rodzaj === 'szukanie' ? `#/automat/${p.wynik}` : `#/wynik/${p.wynik}/0`);
// a search that stopped is shown by its own queue
const obejrzany = (p) => (p.stan === 'gotowe' ? p.wynik && biezacyHash.startsWith(adresWyniku(p).replace(/\/0$/, '')) : p.rodzaj === 'szukanie' && p.stan !== 'trwa' && widacKolejke());
let pokazanaPraca = '';

function tytulKarty() {
  const p = stan?.praca;
  const przed = p?.stan === 'trwa' ? `${ileProcent(p)}% · ` : p?.stan === 'gotowe' && widacPrace(p) ? 'Gotowe · ' : '';
  document.title = `${przed}${EKRANY[nazwaEkranu]?.[1] || 'Strategie'} · Tester strategii`;
}

const widacPrace = (p) => Boolean(p) && p.stan !== 'brak' && p.od !== schowana;

function schowajPrace(od) {
  schowana = od;
  sessionStorage.setItem('schowana-praca', String(od));
  pasekPracy(stan.praca);
  tytulKarty();
}

function pasekPracy(p) {
  const miejsce = $('praca');
  if (obejrzany(p) && p.od !== schowana) { schowajPrace(p.od); return; }
  miejsce.hidden = !widacPrace(p);
  const klucz = `${p.od}-${p.stan}`;
  const nowa = pokazanaPraca !== klucz;
  pokazanaPraca = klucz;
  if (miejsce.hidden) { wymien(miejsce); return; }
  if (p.stan === 'trwa') {
    wstawPanel(miejsce, panel);
    panel.pokaz(p, swojPanel(p));
    if (nowa) ogloś(`Zaczęto: ${p.opis}`);
    return;
  }
  if (!nowa && miejsce.firstChild) return;
  const szukanie = p.rodzaj === 'szukanie';
  const fokus = miejsce.contains(document.activeElement); // on the button that has just stopped the job
  const tekst = p.stan === 'gotowe' ? 'Gotowe.' : p.stan === 'przerwane' ? (szukanie ? 'Wstrzymano przeszukiwanie.' : 'Przerwano.') : `Nie udało się: ${p.komunikat}`;
  wymien(miejsce, el('span', { class: p.stan === 'blad' ? 'opis-pracy blad' : 'opis-pracy', title: `${p.opis}. ${tekst}` }, tekst),
    p.stan === 'gotowe' && p.wynik ? el('a', { href: adresWyniku(p) }, 'Zobacz wynik') : szukanie ? el('a', { href: '#/automat' }, 'Pokaż kolejkę') : null,
    el('button', { type: 'button', class: 'maly', 'aria-label': 'Ukryj wiadomość o pracy', onclick: () => schowajPrace(p.od) }, '×'));
  if (fokus) miejsce.querySelector('a, button').focus();
  if (nowa) ogloś(`${p.opis}. ${tekst}`);
}

function pasek(s) {
  $('probny').hidden = !s.probny;
  if (s.proby !== undefined && s.proby !== null) {
    $('licznik').textContent = `Licznik prób: ${liczba(s.proby)}`;
    wymien($('licznik-opis'),
      el('p', {}, el('strong', {}, `${prob(s.proby)}, ${liczba(s.przebiegi)} ${odmien(s.przebiegi, 'uruchomienie', 'uruchomienia', 'uruchomień')}.`)),
      el('p', {}, 'Próba to każdy inny zestaw zasad, zakresu i wersji programu, który choć raz policzono. Im więcej prób, tym łatwiej o dobry wynik przez przypadek, dlatego werdykt bierze ich liczbę pod uwagę.'),
      el('p', {}, 'Licznika nie da się wyzerować.', s.probny ? ' Tryb próbny ma własny licznik.' : ''));
  }
  if (s.blad_licznika) {
    $('licznik').textContent = 'Licznik prób: błąd';
    wymien($('licznik-opis'), el('p', {}, s.blad_licznika));
  }
  $('wersja').textContent = `Wersja ${s.wersja}`;
  $('wersja').setAttribute('aria-label', `Wersja ${s.wersja}: pokaż, co nowego`);
  $('wersja-zasad').textContent = `zasady ${s.kod}`;
  if (pamietam) aktualizacja.linia($('aktualizacja'), s.aktualizacja, zainstaluj);
  ustawProgram(`wersja ${s.wersja}, zasady ${s.kod}${s.probny ? ', tryb próbny' : ''}`);
}

function komunikatProgramu(tekst) {
  const b = $('brak-serwera');
  b.hidden = !tekst;
  // the same sentence written again would be read out every two seconds
  if (b.textContent !== (tekst || '')) b.textContent = tekst || '';
}

async function odpytaj() {
  if (zamkniety) return;
  clearTimeout(zegar);
  let za = 5000;
  try {
    const s = await pobierz('/api/stan');
    if (zamkniety) return;
    const poprzednia = stan?.praca;
    const bezStanu = !stan && nazwaEkranu; // drawn without knowing even the mode of the program
    stan = s;
    pasek(s);
    pasekPracy(s.praca);
    tytulKarty();
    komunikatProgramu(s.blad_licznika);
    if (offline || bezStanu) {
      offline = false;
      if (ekran.blad || bezStanu) odNowa();
    }
    const koniec = poprzednia?.stan === 'trwa' && s.praca.stan !== 'trwa';
    for (const f of sluchacze) f(s.praca, koniec);
    if (s.praca.stan === 'trwa') za = 1000;
  } catch (e) {
    if (zamkniety) return;
    za = 2000;
    if (e.status > 0) {
      // the program runs and says what is wrong; „start it again” would be false advice
      offline = false;
      za = 5000;
      komunikatProgramu(e.message);
    } else if (e.status === 0) {
      offline = true;
      komunikatProgramu('Program nie odpowiada. Uruchom go ponownie, jeśli został zamknięty. Próbuję połączyć się co 2 sekundy.');
    } else throw e;
  } finally {
    if (!zamkniety) zegar = setTimeout(odpytaj, za);
  }
}

window.addEventListener('brak-serwera', () => { if (!offline && stan) { offline = true; clearTimeout(zegar); zegar = setTimeout(odpytaj, 200); } });
window.addEventListener('hashchange', async () => { await pokaz(); if (stan) { pasekPracy(stan.praca); tytulKarty(); } });
window.addEventListener('beforeunload', (e) => { if (zagrozonySzkic() && !zamkniety) e.preventDefault(); });
pilnujBledow($('blad-strony'), odNowa);

// --- frame

$('pomin').addEventListener('click', (e) => { e.preventDefault(); $('tresc').focus(); });
$('licznik').addEventListener('click', () => {
  const o = $('licznik-opis');
  o.hidden = !o.hidden;
  $('licznik').setAttribute('aria-expanded', String(!o.hidden));
});
function schowajLicznik() {
  $('licznik-opis').hidden = true;
  $('licznik').setAttribute('aria-expanded', 'false');
}
document.addEventListener('click', (e) => { if (!e.target.closest('.licznik')) schowajLicznik(); });

const pisze = (e) => e.target.closest?.('textarea, select, input:not([type="checkbox"], [type="radio"], [type="file"])');
const SKROTY = [
  ['Ctrl + S', 'zapisz strategię'],
  ['Ctrl + Z', 'cofnij ostatnią zmianę w strategii (w polu tekstowym cofa pisanie)'],
  ['Ctrl + Enter', 'uruchom test albo przeszukiwanie, na ekranach „Test” i „Automat”'],
  ['↑ i ↓', 'zmień liczbę w polu albo przejdź po liście transakcji'],
  ['← i →', 'poprzednia i następna transakcja na wykresie; celownik na krzywej'],
  ['Shift + ← i →', 'przewiń wykres transakcji'],
  ['+ i −', 'przybliż i oddal wykres transakcji, 0 wraca do całej transakcji'],
  ['?', 'ta lista'],
];
function pokazSkroty() {
  dialog({
    tytul: 'Skróty klawiszowe',
    tresc: el('table', {}, el('tbody', {}, SKROTY.map(([k, co]) => el('tr', {}, el('th', { scope: 'row', style: 'white-space:nowrap' }, k), el('td', {}, co))))),
    przyciski: (z) => el('button', { type: 'button', autofocus: true, onclick: z }, 'Zamknij'),
  });
}
$('skroty').addEventListener('click', pokazSkroty);

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') schowajLicznik();
  // a key held down repeats itself, and every repeat would save or start the same thing again
  if (e.repeat && e.key === 'Enter' && e.target.closest('button')) e.preventDefault();
  if (e.defaultPrevented || document.querySelector('dialog[open]')) return;
  const ctrl = (e.ctrlKey || e.metaKey) && !e.altKey;
  const k = e.key.toLowerCase();
  if (ctrl && k === 's' && ekran.zapisz) { e.preventDefault(); if (!e.repeat) ekran.zapisz(); }
  else if (ctrl && k === 'z' && !e.shiftKey && ekran.cofnij && !pisze(e)) { e.preventDefault(); ekran.cofnij(); }
  else if (ctrl && k === 'enter' && ekran.uruchom) { e.preventDefault(); if (!e.repeat) ekran.uruchom(); }
  else if (e.key === '?' && !ctrl && !pisze(e)) { e.preventDefault(); pokazSkroty(); }
});

function motyw(m) {
  if (m) document.documentElement.dataset.motyw = m;
  else delete document.documentElement.dataset.motyw;
  $('motyw').value = m || '';
  try { if (m) localStorage.setItem('motyw', m); else localStorage.removeItem('motyw'); } catch { /* kept by the program anyway */ }
}
$('motyw').addEventListener('change', (e) => { motyw(e.target.value); zapamietaj('motyw', e.target.value); });

// --- what is new

const listaNowosci = (n) => (n.tekst.length ? el('ul', {}, n.tekst.map((x) => el('li', {}, x))) : el('p', {}, 'Ta wersja nie ma jeszcze opisu zmian.'));
$('wersja').addEventListener('click', raz(async () => {
  let tresc;
  try { tresc = listaNowosci(await pobierz('/api/nowosci')); } catch (e) { tresc = el('p', { class: 'blad' }, e.message); }
  if (stan) tresc = el('div', {}, tresc, aktualizacja.sekcja(stan.aktualizacja, zainstaluj));
  dialog({ tytul: `Co nowego w wersji ${stan?.wersja || ''}`, tresc, przyciski: (z) => el('button', { type: 'button', autofocus: true, onclick: z }, 'Zamknij') });
  zapamietajWersje();
}));
function zapamietajWersje() {
  $('nowosci').hidden = true;
  if (stan) zapamietaj('widziana_wersja', stan.wersja);
}
async function pokazNowosci() {
  const widziana = wspomnij('widziana_wersja');
  if (!stan || widziana === stan.wersja) return;
  if (!widziana) { zapamietajWersje(); return; } // the first run: nothing is new to someone who has just come
  const n = await pobierz('/api/nowosci').catch(() => null);
  if (!n?.tekst?.length) { zapamietajWersje(); return; }
  $('nowosci').hidden = false;
  wymien($('nowosci'), el('details', {}, el('summary', {}, `Co nowego w wersji ${stan.wersja}`), listaNowosci(n)),
    el('button', { type: 'button', class: 'maly', 'aria-label': 'Ukryj „Co nowego”', onclick: () => { zapamietajWersje(); $('tresc').focus({ preventScroll: true }); } }, '×'));
}

// How much of the top the bar takes; below 900 px it scrolls away with the page.
new ResizeObserver(() => {
  const stoi = getComputedStyle($('pasek')).position === 'sticky';
  document.documentElement.style.setProperty('--pasek', stoi ? `${$('pasek').offsetHeight}px` : '0px');
}).observe($('pasek'));

// --- closing

function pozegnaj(tytul, tresc) {
  zamkniety = true;
  clearTimeout(zegar);
  ekran.zamknij?.();
  for (const d of document.querySelectorAll('dialog')) d.close();
  $('pasek').hidden = $('stopka').hidden = $('nowosci').hidden = $('aktualizacja').hidden = $('blad-strony').hidden = true;
  document.title = `${tytul} · Tester strategii`;
  wymien($('tresc'), tresc);
}

async function zainstaluj() {
  try {
    await dokonczPamiec();
    await wyslij('/api/aktualizacja/zainstaluj');
    pozegnaj('Aktualizacja', aktualizacja.zapowiedz(stan.aktualizacja.wersja));
  } catch (e) { aktualizacja.odmowa(e); }
}

$('zamknij').addEventListener('click', raz(async () => {
  // a long count cannot be brought back, so this is asked only while one is running
  const p = stan?.praca;
  if (p?.stan === 'trwa' && !await (p.rodzaj === 'szukanie'
    ? potwierdz('Zamknąć program w trakcie przeszukiwania?', `${p.opis} jeszcze trwa. To, co policzone, zostaje: po otwarciu programu przeszukiwanie ruszy samo od tego miejsca.`, 'Zamknij program')
    : potwierdz('Przerwać pracę i zamknąć program?', `${p.opis} jeszcze trwa. Policzone próby zostaną w liczniku, a wyniku nie będzie.`, 'Przerwij i zamknij'))) return;
  try {
    await dokonczPamiec();
    const o = await wyslij('/api/zamknij');
    if (!o.zamykam) throw new Error('Tego programu nie da się zamknąć z przeglądarki. Zamknij jego okno.');
    pozegnaj('Program zamknięty', el('p', { class: 'koniec', role: 'status' }, o.instaluje
      ? `Program zamknięty. W tle instaluje się wersja ${o.instaluje}, zwykle do minuty. Tę kartę możesz zamknąć.`
      : 'Program zamknięty. Możesz zamknąć tę kartę.'));
  } catch (e) {
    dialog({ tytul: 'Program działa dalej', tresc: el('p', {}, e.message), przyciski: (z) => el('button', { type: 'button', autofocus: true, onclick: z }, 'Zamknij okno') });
  }
}));

// Listening before the first answers: an error in them must already have somewhere to go.
await Promise.all([odpytaj(), wczytajPamiec()]);
pamietam = true;
if (stan) pasek(stan);
motyw(wspomnij('motyw') ?? document.documentElement.dataset.motyw ?? '');
await pokaz();
if (stan) { pasekPracy(stan.praca); tytulKarty(); }
await pokazNowosci();
