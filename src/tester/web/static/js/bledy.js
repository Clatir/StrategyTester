// Everything about failures: a frame with a way out, the folder button, and errors of the page itself.
import { wyslij, BladApi } from './api.js';
import { el, wymien, raz, dialog, ogloś } from './dom.js';

let program = 'wersja nieznana';
export const ustawProgram = (t) => { program = t; };

const opis = (e) => [
  `Tester strategii, ${program}`,
  `Ekran: ${location.hash || '#/strategie'}`,
  `Kiedy: ${new Date().toLocaleString('pl-PL')}`,
  `Błąd: ${e?.message || e}`,
  e?.status ? `Kod odpowiedzi: ${e.status}` : '',
  e instanceof BladApi || !e?.stack ? '' : e.stack,
  navigator.userAgent,
].filter(Boolean).join('\n');

export async function kopiuj(tekst, przycisk) {
  try {
    await navigator.clipboard.writeText(tekst);
    const napis = przycisk.textContent;
    przycisk.textContent = 'Skopiowano';
    ogloś('Skopiowano.');
    setTimeout(() => { przycisk.textContent = napis; }, 2000);
  } catch {
    // the browser can refuse the clipboard; the text is still there to take by hand
    const pole = el('textarea', { rows: 10, readonly: true, 'aria-label': 'Szczegóły do skopiowania', value: tekst });
    const d = dialog({ tytul: 'Skopiuj ręcznie', tresc: [el('p', {}, 'Przeglądarka nie pozwoliła skopiować. Zaznacz tekst i naciśnij Ctrl+C.'), pole], przyciski: (z) => el('button', { type: 'button', onclick: z }, 'Zamknij') });
    pole.select();
    return d;
  }
  return null;
}

/** Opens one of the program's own folders. Where that is impossible, the path itself is the answer. */
export function guzikFolderu(co, napis = 'Otwórz folder') {
  const sciezka = el('span', { class: 'maly sciezka', role: 'status' });
  return el('span', { class: 'folder' }, el('button', {
    type: 'button', class: 'maly', onclick: raz(async () => {
      sciezka.textContent = '';
      try { sciezka.textContent = (await wyslij('/api/otworz-folder', { co })).sciezka; } catch (e) { sciezka.textContent = e.message; }
    }),
  }, napis), sciezka);
}

/** The reason in plain words and what can be done about it. */
export function ramkaBledu(e, { ponow, wstep, folder = 'dziennik' } = {}) {
  const brakProgramu = e?.status === 0;
  zglosBlad(e);
  return el('div', { class: 'ramka-bledu', role: 'alert' },
    wstep ? el('p', {}, wstep) : null,
    // the words of the browser are for the log and for „Kopiuj szczegóły”, not for the reader
    e instanceof BladApi ? el('p', { class: 'blad' }, e.message)
      : [el('p', { class: 'blad' }, 'Błąd jest w samym programie, nie w Twoich ustawieniach.'), el('p', { class: 'maly cichy' }, 'W dzienniku: ', el('code', {}, e?.message || String(e)))],
    el('div', { class: 'przyciski' },
      ponow ? el('button', { type: 'button', onclick: raz(ponow) }, 'Spróbuj ponownie') : null,
      el('button', { type: 'button', class: 'maly', onclick: (z) => kopiuj(opis(e), z.currentTarget) }, 'Kopiuj szczegóły'),
      brakProgramu ? null : guzikFolderu(folder, folder === 'dziennik' ? 'Otwórz folder z dziennikiem' : 'Otwórz folder')));
}

/** Files that could not be read: each with its reason, and the folder they lie in. */
export function nieczytelne(lista, { co, jeden, wiele, uwaga }) {
  if (!lista?.length) return null;
  return el('div', { class: 'ramka-bledu', 'data-nieczytelne': co },
    el('p', {}, el('strong', {}, lista.length === 1 ? jeden : `${wiele}: ${lista.length}.`), uwaga ? ` ${uwaga}` : ''),
    el('ul', { class: 'maly' }, lista.map((x) => el('li', {}, el('code', {}, x.plik || x.folder), `: ${x.powod}`))),
    guzikFolderu(co));
}

const wyslane = new Map();
function doDziennika(tekst, gdzie) {
  const kiedy = wyslane.get(tekst) || 0;
  if (Date.now() - kiedy < 60000) return;
  wyslane.set(tekst, Date.now());
  wyslij('/api/blad-strony', { tekst: tekst.slice(0, 4000), gdzie }).catch(() => {});
}

/** An error of the page itself, not an answer of the program. */
export function zglosBlad(e) {
  if (e instanceof BladApi) return;
  doDziennika(String(e?.stack || e?.message || e), location.hash);
}

export function pilnujBledow(miejsce, odNowa) {
  const pokaz = (e) => {
    if (e instanceof BladApi && e.status === 0) return; // the bar about the missing program says it already
    zglosBlad(e);
    miejsce.hidden = false;
    wymien(miejsce, ramkaBledu(e, {
      wstep: 'Ten ekran napotkał błąd. Wyniki i strategie na dysku są nienaruszone.',
      ponow: () => { miejsce.hidden = true; wymien(miejsce); return odNowa(); },
    }));
  };
  window.addEventListener('error', (z) => {
    // browsers report this one when a chart is resized; nothing is broken
    if (/ResizeObserver/.test(z.message || '')) return;
    pokaz(z.error || new Error(z.message));
  });
  window.addEventListener('unhandledrejection', (z) => pokaz(z.reason instanceof Error ? z.reason : new Error(String(z.reason))));
}
