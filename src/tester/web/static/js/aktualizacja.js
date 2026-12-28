import { pobierz, wyslij } from './api.js';
import { el, wymien, dialog, raz, ogloś } from './dom.js';
import { wspomnij, zapamietaj } from './pamiec.js';

const OPISY = {
  brak: () => 'Jeszcze nie sprawdzano, czy jest nowa wersja.',
  sprawdzam: () => 'Sprawdzam na GitHubie…',
  aktualna: () => 'Masz najnowszą wersję.',
  pobieram: (a) => `Pobieram wersję ${a.wersja}.`,
  instaluje: (a) => `Właśnie instaluje się wersja ${a.wersja}. Program zamknie się na chwilę i otworzy ponownie.`,
  gotowa: (a) => (a.nieudana
    ? `Wersja ${a.wersja} nie zainstalowała się. Spróbuj jeszcze raz albo pobierz instalator z GitHuba.`
    : a.samo ? `Wersja ${a.wersja} jest pobrana. Zainstaluje się, gdy zamkniesz program.` : `Wersja ${a.wersja} jest pobrana i czeka.`),
  nowa: (a) => (a.nieudana
    ? `Wersja ${a.wersja} nie zainstaluje się sama, bo pobrany plik znika z dysku. Często robi to program antywirusowy. Zainstaluj ją ręcznie.`
    : `Jest nowa wersja ${a.wersja}. Tę kopię programu wymienia się ręcznie.`),
  blad: (a) => a.blad,
};
const opis = (a) => (OPISY[a.faza] || OPISY.brak)(a);
const link = (a) => el('a', { href: a.strona, target: '_blank', rel: 'noreferrer' }, 'Pobierz z GitHuba');

/** One line under the bar, only when there is something to do, until it is put away. */
export function linia(miejsce, a, zainstaluj) {
  const widac = ['gotowa', 'nowa', 'instaluje'].includes(a.faza) && wspomnij('schowana_aktualizacja') !== klucz(a);
  const znak = widac ? klucz(a) + a.faza + a.samo : '';
  if (miejsce.dataset.znak === znak) return;
  miejsce.dataset.znak = znak;
  miejsce.hidden = !widac;
  if (widac) ogloś(opis(a));
  wymien(miejsce, ...(widac ? [
    el('span', {}, opis(a)),
    el('span', { class: 'przyciski' },
      a.faza === 'gotowa' ? el('button', { type: 'button', class: 'maly', id: 'zainstaluj', onclick: raz(zainstaluj) }, 'Zainstaluj teraz') : null,
      a.faza === 'nowa' || a.nieudana ? link(a) : null,
      el('button', { type: 'button', class: 'maly', 'aria-label': 'Ukryj wiadomość o nowej wersji', onclick: () => {
        zapamietaj('schowana_aktualizacja', klucz(a));
        miejsce.hidden = true;
        document.getElementById('tresc').focus({ preventScroll: true });
      } }, '×')),
  ] : []));
}
const klucz = (a) => `${a.wersja}${a.nieudana ? ' nieudana' : ''}${a.faza === 'instaluje' ? ' instaluje' : ''}`;

/** The part of the window with the version number. It follows the program for as long as it is open. */
export function sekcja(stan, zainstaluj) {
  let ostatni = stan;
  const tekst = el('p', { id: 'stan-aktualizacji', role: 'status', tabindex: -1 });
  const procent = el('progress', { max: 100, 'aria-label': 'Pobieranie nowej wersji' }); // apart, so that nobody hears every percent
  const samo = el('input', { type: 'checkbox', id: 'samo-aktualizuj', onchange: () => { zapamietaj('bez_aktualizacji', samo.checked ? null : true); pokaz(ostatni); } });
  samo.checked = !wspomnij('bez_aktualizacji');
  const instaluj = el('button', { type: 'button', onclick: raz(zainstaluj) }, 'Zainstaluj teraz');
  const sprawdz = el('button', { type: 'button', id: 'sprawdz-aktualizacje', onclick: raz(async () => { pokaz(await wyslij('/api/aktualizacja/sprawdz')); }) }, 'Sprawdź teraz');
  const reczna = link(stan);
  const pokaz = (a) => {
    ostatni = a;
    const napis = opis({ ...a, samo: samo.checked });
    if (tekst.textContent !== napis) tekst.textContent = napis;
    const fokus = document.activeElement;
    const trwa = ['sprawdzam', 'pobieram', 'instaluje'].includes(a.faza);
    procent.hidden = a.faza !== 'pobieram';
    procent.value = a.procent ?? 0;
    instaluj.hidden = a.faza !== 'gotowa';
    sprawdz.hidden = trwa || a.faza === 'gotowa';
    reczna.hidden = !(a.faza === 'nowa' || a.nieudana);
    if (fokus && fokus !== tekst && fokus.hidden) tekst.focus();
  };
  const sledz = async () => {
    if (!tekst.isConnected) return;
    try { pokaz((await pobierz('/api/stan')).aktualizacja); } catch { /* the page says that the program does not answer */ }
    setTimeout(sledz, 700);
  };
  setTimeout(sledz, 700);
  pokaz(stan);
  return el('section', {}, el('h3', {}, 'Aktualizacje'), tekst, procent, el('p', { class: 'przyciski' }, instaluj, sprawdz, reczna),
    el('label', { class: 'wybor' }, samo, ' Sprawdzaj i instaluj nowe wersje'),
    el('p', { class: 'maly' }, 'Program pyta GitHuba chwilę po starcie i potem co 6 godzin. Nowa wersja instaluje się przy zamknięciu. Ceny, wyniki, strategie, klucz i licznik prób zostają.'));
}

export function zapowiedz(wersja) {
  return el('p', { class: 'koniec', role: 'status' }, `Instaluję wersję ${wersja}. Program otworzy się w nowej karcie, zwykle w ciągu minuty. Tę kartę możesz zamknąć.`);
}

export const odmowa = (e) => dialog({ tytul: 'Nowa wersja poczeka', tresc: el('p', {}, e.message), przyciski: (z) => el('button', { type: 'button', autofocus: true, onclick: z }, 'Zamknij okno') });
