'use strict';
// What every pass needs: a program of its own in a temporary folder, a page that remembers its errors.
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const net = require('node:net');
const os = require('node:os');
const path = require('node:path');

const KORZEN = path.resolve(__dirname, '..', '..');
const argument = (nazwa) => { const i = process.argv.indexOf(nazwa); return i > 0 ? process.argv[i + 1] : undefined; };
const ZRZUTY = path.resolve(argument('--zrzuty') || path.join(os.tmpdir(), 'tester-zrzuty'));
const TEST_MS = 420000; // a loaded machine counts slowly
const bledy = [];
let ostatni = 'start'; // where an error of the page came from: it has no place in the test of its own
const serwery = new Set();

function warunek(prawda, co) {
  if (!prawda) throw new Error(`Niespełniony warunek: ${co}`);
  console.log(`ok  ${co}`);
  ostatni = co;
}

const wolnyPort = () => new Promise((tak, nie) => {
  const s = net.createServer();
  s.on('error', nie);
  s.listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => tak(port)); });
});

function zabij(proces, sygnal = 'SIGTERM') {
  if (proces.exitCode !== null) return;
  // the server has worker processes of its own, so the whole group goes
  try { process.kill(-proces.pid, sygnal); } catch { proces.kill(); }
}
function zatrzymajWszystko() {
  for (const s of serwery) {
    zabij(s.proces);
    // on Windows a process that is just closing still holds its files; that is no reason to fail
    try { fs.rmSync(s.folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 500 }); } catch { /* a temporary folder */ }
  }
  serwery.clear();
}
process.on('exit', zatrzymajWszystko);
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => { zatrzymajWszystko(); process.exit(1); });

/** Starts the program. `probny: false` is the real one, with an empty folder for prices. */
async function uruchom({ probny = true, srodowisko = {} } = {}) {
  // TESTER_PROGRAM: the built .exe instead of the sources
  const gotowy = process.env.TESTER_PROGRAM;
  const python = process.env.PYTHON || path.join(KORZEN, '.venv', 'bin', 'python');
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'tester-e2e-'));
  const port = await wolnyPort();
  const proces = spawn(gotowy || python, [...(gotowy ? [] : ['-m', 'tester.cli']), 'serwer', ...(probny ? ['--probny'] : []), '--bez-przegladarki', '--port', String(port), '--procesy', '1'], {
    cwd: KORZEN,
    detached: process.platform !== 'win32',
    env: {
      ...process.env,
      ...(gotowy ? {} : { PYTHONPATH: path.join(KORZEN, 'src') }),
      TESTER_WYNIKI: path.join(folder, 'wyniki'),
      TESTER_DANE: path.join(folder, 'dane'),
      TESTER_STRATEGIE: path.join(folder, 'strategie'),
      ...srodowisko,
    },
  });
  const s = { proces, folder, adres: `http://127.0.0.1:${port}`, dziennik: '' };
  serwery.add(s);
  proces.on('error', (e) => { s.dziennik += e.message; });
  for (const x of [proces.stdout, proces.stderr]) x.on('data', (d) => { s.dziennik += d; });
  s.api = async (adres, cialo, metoda) => {
    const o = await fetch(`${s.adres}/api/${adres}`, cialo === undefined && !metoda ? {} : { method: metoda || 'POST', headers: { 'X-Tester': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(cialo ?? {}) });
    return o.json();
  };
  for (let i = 0; i < 240; i++) {
    if (proces.exitCode !== null) break;
    try { if ((await fetch(`${s.adres}/api/stan`)).ok) return s; } catch { /* not listening yet */ }
    await new Promise((t) => setTimeout(t, 500));
  }
  throw new Error(`Serwer nie wystartował.\n${s.dziennik}`);
}

/** A page whose errors fail the pass. `cisza(true)` for the moments when an error is what we want to see. */
async function nowaStrona(przegladarka, opcje = {}) {
  const kontekst = await przegladarka.newContext({ viewport: { width: 1366, height: 768 }, colorScheme: 'light', permissions: ['clipboard-read', 'clipboard-write'], ...opcje });
  const strona = await kontekst.newPage();
  let cicho = false;
  // a refusal (4xx) is an answer that the page shows; the browser writes it down as an error all the same
  strona.on('console', (m) => { if (m.type() === 'error' && !cicho && !/status of 4\d\d/.test(m.text())) bledy.push(`konsola: ${m.text()} (${m.location().url}), po „${ostatni}”`); });
  strona.on('pageerror', (e) => { if (!cicho) bledy.push(`błąd strony: ${e.stack}`); });
  strona.on('response', (o) => { if ((o.status() >= 500 || (o.status() === 404 && !o.url().includes('/api/'))) && !cicho) bledy.push(`${o.status()} ${o.url()}`); });
  strona.on('dialog', (d) => { bledy.push(`okno przeglądarki: ${d.message()}`); d.dismiss(); });
  const dokad = strona.goto.bind(strona);
  strona.goto = async (adres) => { await dokad(adres); if (adres.startsWith('http')) await gotowe(strona); };
  strona.cisza = (tak) => { cicho = tak; };
  // the page asks for the state of the program all the time, and closing cuts such a question short
  const zamknij = kontekst.close.bind(kontekst);
  kontekst.close = (...x) => { cicho = true; return zamknij(...x); };
  return strona;
}

async function zrzut(strona, nazwa, calosc = false) {
  fs.mkdirSync(ZRZUTY, { recursive: true });
  await strona.screenshot({ path: path.join(ZRZUTY, `${nazwa}.png`), fullPage: calosc });
}

/** Holds back or replaces the answers of one address, `ile` times. Only to pretend a failure or a slow disk. */
async function zaklocaj(strona, metoda, koncowka, co, ile = 1) {
  let zostalo = ile;
  const wzor = (u) => u.pathname === koncowka;
  const obsluga = async (droga) => {
    if (droga.request().method() !== metoda || zostalo <= 0) { await droga.fallback(); return; }
    zostalo--;
    await co(droga);
  };
  await strona.route(wzor, obsluga);
  return () => strona.unroute(wzor, obsluga);
}
const spoznij = (ms) => async (droga) => { await new Promise((t) => setTimeout(t, ms)); await droga.continue().catch(() => {}); };

/** After a click that opens another view: the old one stays until the new one is ready. */
const gotowe = async (strona, adres) => {
  if (adres) await strona.waitForURL(adres);
  await strona.evaluate(() => new Promise((t) => { setTimeout(t, 50); })); // the page hears about a new address a moment later
  await strona.locator('main:not([aria-busy])').waitFor();
};
const fokusNa = (strona) => strona.evaluate(() => document.activeElement?.id || document.activeElement?.tagName);

/** Two years of one pair: enough trades to look at, and soon counted. */
async function ustawKrotkiTest(strona, pary = ['EURUSD']) {
  for (const p of ['EURUSD', 'AUDUSD', 'EURAUD', 'EURGBP', 'USDCHF']) await strona.setChecked(`#para-${p}`, pary.includes(p));
  await strona.fill('#data-od', '01.01.2015');
  await strona.fill('#data-do', '31.12.2016');
}

/** A result to look at, made without the screens. `co`: names of the files or whole definitions. Returns the address of the first one. */
async function policz({ api }, ...co) {
  const znane = await api('strategie');
  const strategie = co.map((x) => (typeof x === 'string' ? znane.find((s) => s.id === x).definicja : x));
  await api('test', { strategie, pary: ['EURUSD'], od: '2015-01-01', do: '2017-01-01', warianty: false });
  for (let i = 0; i < TEST_MS / 1000; i++) {
    const { praca } = await api('stan');
    if (praca.stan === 'gotowe') return `/wynik/${praca.wynik}/0`;
    if (praca.stan !== 'trwa') throw new Error(`Test nie skończył się wynikiem: ${praca.komunikat || praca.stan}`);
    await new Promise((t) => setTimeout(t, 1000));
  }
  throw new Error('Test trwa za długo.');
}

module.exports = { policz, KORZEN, ZRZUTY, TEST_MS, argument, bledy, warunek, uruchom, zabij, zatrzymajWszystko, nowaStrona, zrzut, zaklocaj, spoznij, gotowe, fokusNa, ustawKrotkiTest };
