'use strict';
// End-to-end pass over the interface on made-up prices: node tests/e2e/przebieg.cjs --zrzuty <folder>
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const net = require('node:net');
const os = require('node:os');
const path = require('node:path');
const { isDeepStrictEqual } = require('node:util');
const { chromium } = require('playwright');

const KORZEN = path.resolve(__dirname, '..', '..');
const argument = process.argv.indexOf('--zrzuty');
const tymczasowy = fs.mkdtempSync(path.join(os.tmpdir(), 'tester-e2e-'));
const ZRZUTY = path.resolve(argument > 0 && process.argv[argument + 1] ? process.argv[argument + 1] : path.join(os.tmpdir(), 'tester-zrzuty'));
const NAZWA = '5.1 od zera';
const PARY_POZA = ['EURAUD', 'EURGBP', 'USDCHF'];
const bledy = [];

function warunek(prawda, co) {
  if (!prawda) throw new Error(`Niespełniony warunek: ${co}`);
  console.log(`ok  ${co}`);
}

const wolnyPort = () => new Promise((tak, nie) => {
  const s = net.createServer();
  s.on('error', nie);
  s.listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => tak(port)); });
});

let serwer = null;
let dziennik = '';
function zatrzymaj() {
  if (!serwer || serwer.exitCode !== null) return;
  // the server has worker processes of its own, so the whole group goes
  try { process.kill(-serwer.pid, 'SIGTERM'); } catch { serwer.kill(); }
}
process.on('exit', zatrzymaj);
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => { zatrzymaj(); process.exit(1); });

async function uruchom() {
  const python = process.env.PYTHON || path.join(KORZEN, '.venv', 'bin', 'python');
  const port = await wolnyPort();
  serwer = spawn(python, ['-m', 'tester.cli', 'serwer', '--probny', '--bez-przegladarki', '--port', String(port), '--procesy', '1'], {
    cwd: KORZEN,
    detached: process.platform !== 'win32',
    env: {
      ...process.env,
      PYTHONPATH: path.join(KORZEN, 'src'),
      TESTER_WYNIKI: path.join(tymczasowy, 'wyniki'),
      TESTER_DANE: path.join(tymczasowy, 'dane'),
      TESTER_STRATEGIE: path.join(tymczasowy, 'strategie'),
    },
  });
  serwer.on('error', (e) => { dziennik += e.message; });
  for (const s of [serwer.stdout, serwer.stderr]) s.on('data', (d) => { dziennik += d; });
  const adres = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 120; i++) {
    if (serwer.exitCode !== null) break;
    try { if ((await fetch(`${adres}/api/stan`)).ok) return adres; } catch { /* not listening yet */ }
    await new Promise((t) => setTimeout(t, 500));
  }
  throw new Error(`Serwer nie wystartował.\n${dziennik}`);
}

async function zrzut(strona, nazwa, calosc = true) {
  await strona.screenshot({ path: path.join(ZRZUTY, `${nazwa}.png`), fullPage: calosc });
}

async function bezPrzewijania(strona, gdzie) {
  const [s, k] = await strona.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
  warunek(s <= k, `brak poziomego przewijania strony: ${gdzie} (${s} z ${k})`);
}

async function zbudujStrategie(strona, adres) {
  await strona.goto(`${adres}/#/strategie`);
  await strona.click('#nowa');
  await strona.fill('#nazwa', NAZWA);
  await strona.fill('#uzasadnienie', 'Formacja wskazuje miejsce zwrotu, a Fibo pokazuje, że zwrot się zaczął.');
  await strona.selectOption('#w-sygnal-0-klocek', 'harmoniczne');
  await strona.selectOption('#w-sygnal-0-interwal', 'H4');
  await strona.click('#dodaj-potwierdzenie');
  await strona.selectOption('#w-potwierdzenie-0-klocek', 'fibo');
  await strona.selectOption('#w-potwierdzenie-0-interwal', 'H1');
  await strona.selectOption('#w-potwierdzenie-0-pomiar', 'odbicie');
  await strona.fill('#waznosc-swiece', '12');
  await strona.selectOption('#waznosc-interwal', 'H1');
  await strona.click('#g-0');
  await strona.click('#g-1');
  await strona.selectOption('#sl-typ', 'sygnal');
  await strona.selectOption('#tp-typ', 'sygnal');
  await strona.locator('.opis-calosci', { hasText: '02:00–04:40 i 07:00–10:00 czasu' }).waitFor();
  await strona.click('#zapisz');
  await strona.getByText('Zapisane', { exact: true }).waitFor();

  const lista = await (await fetch(`${adres}/api/strategie`)).json();
  const reguly = (d) => { const { nazwa, uzasadnienie, warianty, ...reszta } = d; return reszta; };
  const moja = lista.find((s) => s.definicja?.nazwa === NAZWA);
  const wzor = lista.find((s) => s.id.startsWith('5.1-'));
  warunek(moja && wzor, 'strategia zapisana na liście obok wbudowanej 5.1');
  warunek(isDeepStrictEqual(reguly(moja.definicja), reguly(wzor.definicja)), 'reguły z edytora są takie same jak w strategie/5.1-harmoniczna-fibo.json');
  return moja.id;
}

async function przetestuj(strona, zdjecie) {
  for (const p of PARY_POZA) await strona.uncheck(`#para-${p}`);
  await strona.click('#start');
  if (zdjecie) {
    await strona.locator('#przerwij-test').waitFor();
    await zrzut(strona, zdjecie, false);
  }
  await strona.waitForURL(/#\/wynik\/[^/]+\/0$/, { timeout: 420000 });
  await strona.locator('#werdykt').waitFor();
}

async function main() {
  fs.mkdirSync(ZRZUTY, { recursive: true });
  const adres = await uruchom();
  const przegladarka = await chromium.launch();
  try {
    const strona = await przegladarka.newPage({ viewport: { width: 1440, height: 900 }, colorScheme: 'light' });
    let zamykanie = false;
    strona.on('console', (m) => { if (m.type() === 'error' && !zamykanie) bledy.push(`konsola: ${m.text()}`); });
    strona.on('pageerror', (e) => bledy.push(`błąd strony: ${e.message}`));
    strona.on('response', (o) => { if (o.status() >= 500) bledy.push(`${o.status()} ${o.url()}`); });

    const id = await zbudujStrategie(strona, adres);
    await strona.click('#przetestuj');
    await strona.waitForURL(`**/#/test/${id}`);
    warunek(await strona.isChecked(`[id="strategia-${id}"]`), 'Test otwiera się z zaznaczoną strategią');
    await przetestuj(strona, 'test-w-trakcie');
    const werdykt = await strona.textContent('#werdykt');
    warunek(/^(Za mało danych|Brak przewagi|Obiecująca):/.test(werdykt.trim()), `werdykt 5.1: ${werdykt.trim()}`);
    await strona.locator('.wirtualna, #bez-transakcji').first().waitFor();
    warunek(true, 'jest lista transakcji 5.1 albo wyjaśnienie, że ich nie ma');
    await zrzut(strona, 'wynik-5.1');

    // 5.1 trades rarely on made-up prices, so the chart is checked on 5.4
    await strona.goto(`${adres}/#/test/5.4-przeciecie-srednich`);
    await strona.locator('#start').waitFor();
    await przetestuj(strona);
    await strona.locator('.wirtualna tbody td button').first().waitFor();
    const wynik = strona.url().split('#')[1];
    await zrzut(strona, 'wynik-5.4');
    await strona.locator('.wirtualna tbody td button').first().click();
    const okno = strona.locator('dialog');
    await okno.locator('svg path').first().waitFor();
    for (const napis of ['wyjście', 'Sygnał H1 znany']) await okno.locator('svg text', { hasText: napis }).first().waitFor();
    warunek(true, 'wykres transakcji ma wyjście i chwilę poznania sygnału');
    await zrzut(strona, 'transakcja', false);
    await strona.keyboard.press('ArrowRight');
    await okno.getByText('Transakcja 2:').waitFor();
    await okno.locator('[data-transakcja="1"]').waitFor();
    warunek(true, 'strzałka w prawo pokazuje następną transakcję');
    await strona.selectOption('#interwal-wykresu', 'M15');
    await okno.locator('svg[aria-label^="Świece M15"]').waitFor();
    warunek(true, 'wybór interwału wykresu działa');
    await strona.keyboard.press('Escape');
    await okno.waitFor({ state: 'detached' });

    const ekrany = [
      ['strategie', `#/strategie/${id}`, '#nazwa'],
      ['test', '#/test', '#start'],
      ['wynik', `#${wynik}`, '.wirtualna tbody td button'],
      ['porownanie', '#/porownanie', 'input[id^="por-"]'],
      ['dane', '#/dane', '#dane-probne'],
    ];
    const widoki = [['1440-jasny', 1440, 'light'], ['1440-ciemny', 1440, 'dark'], ['1280', 1280, 'light'], ['800', 800, 'light']];
    for (const [widok, szerokosc, schemat] of widoki) {
      await strona.setViewportSize({ width: szerokosc, height: 900 });
      await strona.emulateMedia({ colorScheme: schemat });
      for (const [nazwa, gdzie, czekaj] of ekrany) {
        await strona.goto(`${adres}/${gdzie}`);
        await strona.locator(czekaj).first().waitFor();
        if (nazwa === 'porownanie') {
          for (const pole of await strona.locator('input[id^="por-"]').all()) await pole.check();
          await strona.locator('#tabela-porownania').waitFor();
        }
        await strona.waitForTimeout(400);
        await zrzut(strona, `${nazwa}-${widok}`);
        await bezPrzewijania(strona, `${nazwa}, ${widok}`);
      }
    }

    await strona.click('#zamknij');
    zamykanie = true;
    await strona.locator('dialog button.glowny').click();
    await strona.getByText('Program zamknięty. Możesz zamknąć tę kartę.').waitFor();
    warunek(true, 'program zamyka się z przeglądarki');
  } finally {
    await przegladarka.close();
  }
}

main()
  .catch((e) => { bledy.push(e.stack || e.message); })
  .finally(() => {
    zatrzymaj();
    fs.rmSync(tymczasowy, { recursive: true, force: true, maxRetries: 5, retryDelay: 500 });
    for (const b of bledy) console.error(`BŁĄD  ${b}`);
    console.log(bledy.length ? 'Przebieg nieudany.' : `Przebieg udany. Zrzuty: ${ZRZUTY}`);
    process.exit(bledy.length ? 1 : 0);
  });
