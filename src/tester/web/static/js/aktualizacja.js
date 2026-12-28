import { pobierz, wyslij } from './api.js';
import { el, wymien, dialog, raz } from './dom.js';
import { wspomnij, zapamietaj } from './pamiec.js';

const OPISY = {
  brak: () => 'Jeszcze nie sprawdzano, czy jest nowa wersja.',
  sprawdzam: () => 'Sprawdzam na GitHubie…',
  aktualna: () => 'Masz najnowszą wersję.',
  pobieram: (a) => `Pobieram wersję ${a.wersja}: ${a.procent ?? 0}%.`,
  gotowa: (a) => (a.nieudana
    ? `Wersja ${a.wersja} nie zainstalowała się. Spróbuj jeszcze raz albo pobierz instalator z GitHuba.`
    : a.samo ? `Wersja ${a.wersja} jest pobrana. Zainstaluje się, gdy zamkniesz program.` : `Wersja ${a.wersja} jest pobrana i czeka.`),
  nowa: (a) => `Jest nowa wersja ${a.wersja}. Tę kopię programu wymienia się ręcznie.`,
  blad: (a) => a.blad,
};
const opis = (a) => (OPISY[a.faza] || OPISY.brak)(a);
const link = (a) => el('a', { href: a.strona, target: '_blank', rel: 'noreferrer' }, 'Pobierz z GitHuba');

/** One line under the bar, only when there is something to do, until it is put away. */
export function linia(miejsce, a, zainstaluj) {
  const widac = (a.faza === 'gotowa' || a.faza === 'nowa') && wspomnij('schowana_aktualizacja') !== klucz(a);
  const znak = widac ? klucz(a) + a.samo : '';
  if (miejsce.dataset.znak === znak) return;
  miejsce.dataset.znak = znak;
  miejsce.hidden = !widac;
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
const klucz = (a) => `${a.wersja}${a.nieudana ? ' nieudana' : ''}`;

/** The part of the window with the version number; `odswiez` keeps it in step while it is open. */
export function sekcja(stan, zainstaluj) {
  const tekst = el('p', { id: 'stan-aktualizacji', role: 'status' });
  const guziki = el('p', { class: 'przyciski' });
  const samo = el('input', { type: 'checkbox', id: 'samo-aktualizuj', onchange: () => zapamietaj('bez_aktualizacji', samo.checked ? null : true) });
  samo.checked = !wspomnij('bez_aktualizacji');
  let pokazane = '';
  const odswiez = (a) => {
    const napis = opis({ ...a, samo: samo.checked });
    if (tekst.textContent !== napis) tekst.textContent = napis;
    const znak = `${a.faza}${a.nieudana}`;
    if (znak === pokazane) return;
    pokazane = znak;
    const trwa = a.faza === 'sprawdzam' || a.faza === 'pobieram';
    wymien(guziki,
      a.faza === 'gotowa' ? el('button', { type: 'button', onclick: raz(zainstaluj) }, 'Zainstaluj teraz')
        : el('button', { type: 'button', id: 'sprawdz-aktualizacje', disabled: trwa, onclick: raz(async () => { odswiez(await wyslij('/api/aktualizacja/sprawdz')); sledz(); }) }, 'Sprawdź teraz'),
      a.faza === 'nowa' || a.nieudana ? link(a) : null);
  };
  const sledz = async () => {
    if (!tekst.isConnected) return;
    try {
      const { aktualizacja: a } = await pobierz('/api/stan');
      odswiez(a);
      if (a.faza !== 'sprawdzam' && a.faza !== 'pobieram') return;
    } catch { return; }
    setTimeout(sledz, 500);
  };
  odswiez(stan);
  return el('section', {}, el('h3', {}, 'Aktualizacje'), tekst, guziki,
    el('label', { class: 'wybor' }, samo, ' Sprawdzaj i instaluj nowe wersje'),
    el('p', { class: 'maly' }, 'Program pyta GitHuba chwilę po starcie i potem co 6 godzin. Nowa wersja instaluje się przy zamknięciu. Ceny, wyniki, strategie, klucz i licznik prób zostają.'));
}

export function zapowiedz(wersja) {
  return el('p', { class: 'koniec', role: 'status' }, `Instaluję wersję ${wersja}. Program otworzy się w nowej karcie, zwykle w ciągu minuty. Tę kartę możesz zamknąć.`);
}

export const odmowa = (e) => dialog({ tytul: 'Nowa wersja poczeka', tresc: el('p', {}, e.message), przyciski: (z) => el('button', { type: 'button', autofocus: true, onclick: z }, 'Zamknij okno') });
