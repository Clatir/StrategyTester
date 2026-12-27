// What the screens remember: the last choices, drafts, the chart interval. The server keeps it, because
// the port of the program, and with it the browser's own storage, can change between runs.
import { pobierz, zamien } from './api.js';

const SESJA = 'tester-niewyslane';
let stan = {};
let czeka = {}; // not confirmed by the server yet
let zegar = 0;
let trwa = false;
let nieudany = false;

function doSesji() {
  // written at once, so that a reload that overtakes the request loses nothing
  try {
    if (Object.keys(czeka).length) sessionStorage.setItem(SESJA, JSON.stringify(czeka));
    else sessionStorage.removeItem(SESJA);
  } catch { /* storage full or switched off: the request below still goes */ }
}

export async function wczytajPamiec() {
  try { czeka = JSON.parse(sessionStorage.getItem(SESJA)) || {}; } catch { czeka = {}; }
  let zapisane = null;
  try { zapisane = await pobierz('/api/ustawienia'); } catch { /* the program works without its memory */ }
  stan = { ...(zapisane && typeof zapisane === 'object' ? zapisane : {}), ...czeka };
  if (Object.keys(czeka).length) zaplanuj(0);
}

export const wspomnij = (klucz) => stan[klucz] ?? null;
export const pasujace = (poczatek) => Object.keys(stan).filter((k) => k.startsWith(poczatek) && stan[k] !== null);

export function zapamietaj(klucz, wartosc) {
  if (JSON.stringify(stan[klucz] ?? null) === JSON.stringify(wartosc)) return;
  stan[klucz] = czeka[klucz] = structuredClone(wartosc);
  doSesji();
  zaplanuj(800);
}

function zaplanuj(za) {
  clearTimeout(zegar);
  zegar = setTimeout(wyslijTeraz, za);
}

async function wyslijTeraz() {
  if (trwa) { zaplanuj(300); return; }
  const paczka = { ...czeka };
  if (!Object.keys(paczka).length) return;
  trwa = true;
  try {
    await zamien('/api/ustawienia', paczka);
    nieudany = false;
    for (const k of Object.keys(paczka)) if (czeka[k] === paczka[k]) delete czeka[k];
    doSesji();
  } catch (e) {
    nieudany = true;
    if (e.status === 0) zaplanuj(5000);
  }
  trwa = false;
}

/** Waits until everything that is remembered has reached the program; before it is closed. */
export async function dokonczPamiec() {
  clearTimeout(zegar);
  for (let i = 0; i < 20 && trwa; i++) await new Promise((x) => { setTimeout(x, 100); });
  await wyslijTeraz();
}

window.addEventListener('pagehide', () => {
  if (Object.keys(czeka).length) zamien('/api/ustawienia', czeka, true).catch(() => {});
});

/** A draft that nobody has stored: closing the tab would lose it. */
export const zagrozonySzkic = () => nieudany && Object.entries(czeka).some(([k, v]) => k.startsWith('szkic:') && v !== null);
