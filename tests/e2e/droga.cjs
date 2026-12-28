'use strict';
// The way through the whole program: build a strategy, test it, read the result and the trades.
const { isDeepStrictEqual } = require('node:util');
const { TEST_MS, warunek, nowaStrona, zrzut, gotowe, fokusNa, zaklocaj, ustawKrotkiTest } = require('./wspolne.cjs');

const NAZWA = '5.1 od zera';

async function zbudujStrategie(strona, { adres, api }) {
  await strona.goto(`${adres}/#/strategie`);
  await strona.click('#nowa');
  await gotowe(strona, '**/#/strategie/nowa');
  await strona.fill('#nazwa', NAZWA);
  await strona.fill('#uzasadnienie', 'Formacja wskazuje miejsce zwrotu, a Fibo pokazuje, że zwrot się zaczął.');
  await strona.selectOption('#w-sygnal-0-klocek', 'harmoniczne');
  await strona.selectOption('#w-sygnal-0-interwal', 'H4');
  await strona.click('#dodaj-potwierdzenie');
  // the search over all blocks, instead of the drop-down list
  await strona.click('#w-potwierdzenie-0-szukaj');
  await strona.fill('#szukaj-klocka', 'fibo');
  await strona.keyboard.press('Enter');
  await strona.locator('dialog').waitFor({ state: 'detached' });
  warunek(await strona.inputValue('#w-potwierdzenie-0-klocek') === 'fibo', 'klocek wybrany przez szukanie');
  await strona.selectOption('#w-potwierdzenie-0-interwal', 'H1');
  await strona.selectOption('#w-potwierdzenie-0-pomiar', 'odbicie');
  await strona.fill('#waznosc-swiece', '12');
  await strona.selectOption('#waznosc-interwal', 'H1');
  await strona.click('#g-0');
  await strona.click('#g-1');
  await strona.selectOption('#sl-typ', 'sygnal');
  await strona.selectOption('#tp-typ', 'sygnal');
  await strona.locator('.opis-calosci', { hasText: '02:00–04:40 i 07:00–10:00 czasu' }).waitFor();
  await strona.selectOption('#trzymanie-typ', 'weekend');
  await strona.fill('#trzymanie-dni', '30');
  await strona.locator('.opis-calosci', { hasText: 'także przez weekend, najdłużej 30 dni' }).waitFor();
  await strona.selectOption('#trzymanie-typ', 'piatek');
  await strona.locator('.opis-calosci', { hasText: 'W piątek o 16:00' }).waitFor();
  await strona.keyboard.press('Control+s');
  await strona.locator('#stan-zapisu', { hasText: /^Zapisane$/ }).waitFor();

  const lista = await api('strategie');
  const reguly = (d) => { const { nazwa, uzasadnienie, warianty, ...reszta } = d; return reszta; };
  const moja = lista.find((s) => s.definicja?.nazwa === NAZWA);
  const wzor = lista.find((s) => s.id.startsWith('5.1-'));
  warunek(moja && wzor, 'strategia zapisana skrótem Ctrl+S, na liście obok wbudowanej 5.1');
  warunek(isDeepStrictEqual(reguly(moja.definicja), reguly(wzor.definicja)), 'reguły z edytora są takie same jak w strategie/5.1-harmoniczna-fibo.json');
  return moja.id;
}

/** From „Uruchom test” to the open result, with one click at the end and no jump by itself. */
async function przetestuj(strona) {
  await strona.click('#start');
  await strona.locator('#zobacz-wynik').waitFor({ timeout: TEST_MS });
  warunek(strona.url().includes('#/test'), 'po teście ekran nie przeskakuje sam');
  warunek(/^Gotowe · /.test(await strona.title()), 'karta przeglądarki mówi, że gotowe');
  await strona.click('#zobacz-wynik');
  await strona.locator('#werdykt').waitFor();
  await strona.locator('#praca').waitFor({ state: 'hidden' });
}

/** A change of the name may not lose how long the position is held. */
async function dlugieTrzymanie(strona, { adres, api }) {
  const wzor = (await api('strategie')).find((s) => s.id.startsWith('9.1-'));
  await strona.goto(`${adres}/#/strategie/${wzor.id}`);
  await gotowe(strona, `**/#/strategie/${wzor.id}`);
  warunek(await strona.inputValue('#trzymanie-typ') === 'weekend' && await strona.inputValue('#trzymanie-dni') === '60', 'edytor pokazuje, jak długo trwa pozycja');
  warunek(await strona.inputValue('#tp-typ') === 'kontekst', 'edytor pokazuje wyjście z końcem kontekstu');
  await strona.fill('#uzasadnienie', 'Inne zdanie.');
  await strona.keyboard.press('Control+s');
  await strona.locator('#stan-zapisu', { hasText: /^Zapisane$/ }).waitFor();
  const po = (await api('strategie')).find((s) => s.id === wzor.id);
  warunek(po.definicja.uzasadnienie === 'Inne zdanie.' && isDeepStrictEqual({ ...po.definicja, uzasadnienie: '' }, { ...wzor.definicja, uzasadnienie: '' }), 'zapis zmienia tylko to, co zmieniono');
}

/** Days of entry: chosen in the editor and in a variant, kept in the file, obeyed by the test. */
async function dniWejscia(strona, { adres, api }) {
  await strona.goto(`${adres}/#/strategie/5.4-przeciecie-srednich`);
  await strona.locator('#d-wszystkie[aria-pressed="true"]').waitFor();
  const opis = (tekst) => strona.locator('.opis-calosci', { hasText: tekst }).waitFor();
  const wybrane = () => strona.locator('[data-droga="dni"] button[aria-pressed="true"]').allTextContents();
  for (const kod of ['nd', 'pn', 'wt', 'sr', 'cz', 'pt']) await strona.click(`#d-${kod}`);
  warunek(isDeepStrictEqual(await wybrane(), ['Wszystkie dni']), 'zaznaczenie każdego dnia to wszystkie dni');
  await strona.click('#d-cz');
  await strona.click('#d-wt');
  await opis('tylko we wtorki i czwartki.');
  await strona.click('#d-wszystkie');
  await strona.click('#cofnij');
  warunek(isDeepStrictEqual(await wybrane(), ['Wtorek', 'Czwartek']), '„Cofnij” oddaje wybrane dni');
  await strona.click('#dodaj-wariant');
  const nr = await strona.locator('.wariant').count() - 1; // after the ones that came with the strategy
  await strona.selectOption(`#war-${nr}-0-co`, 'dni');
  await strona.locator('.wariant').last().getByLabel('Piątek').check();
  await strona.locator(`[data-opis-wariantu="${nr}"]`, { hasText: 'tylko wtorki, czwartki i piątki' }).waitFor();
  await zrzut(strona, 'dni-wejscia', true);
  await strona.fill('#nazwa', 'Średnie w dwa dni');
  await strona.click('#zapisz-nowa');
  await strona.locator('#stan-zapisu', { hasText: /^Zapisane$/ }).waitFor();
  const moja = (await api('strategie')).find((s) => s.definicja?.nazwa === 'Średnie w dwa dni');
  warunek(isDeepStrictEqual([moja.definicja.dni, moja.definicja.warianty.at(-1)], [['wt', 'cz'], { dni: ['wt', 'cz', 'pt'] }]), 'dni są w zapisanej strategii i w jej wariancie');
  // A variant with another holding time: shown, changed and described like the rest.
  await strona.goto(`${adres}/#/strategie/11.2-kurs-nie-nadaza-za-stopami`);
  await strona.locator('#war-2-0-dni').waitFor();
  await strona.fill('#war-2-0-dni', '12');
  await strona.locator('[data-opis-wariantu="2"]', { hasText: 'trzymanie najdłużej 12 dni, także przez weekend' }).waitFor();
  await strona.selectOption('#war-2-0', 'piatek');
  await strona.locator('[data-opis-wariantu="2"]', { hasText: 'trzymanie do piątku' }).waitFor();
  warunek(await strona.locator('#war-2-0-dni').count() === 0, 'wariant zmienia czas trzymania');
  await zrzut(strona, 'wariant-trzymania', true);
  await strona.click('#odrzuc');
  await strona.goto(`${adres}/#/test/${moja.id}`);
  await strona.locator('#start:enabled').waitFor();
  await ustawKrotkiTest(strona, ['EURUSD', 'AUDUSD']);
  await przetestuj(strona);
  await strona.locator('.wirtualna tbody td button').first().waitFor();
  const dni = await strona.locator('[data-podzial="dzien"] tbody tr td:first-child').allTextContents();
  warunek(dni.length > 0 && dni.every((d) => ['wtorek', 'czwartek', 'piątek'].includes(d)), `wejścia są tylko w wybrane dni (${dni.join(', ')})`);
  warunek(/Dni wejścia \(NY\)\s*wtorek, czwartek/.test(await strona.textContent('.zalozenia')), 'założenia wyniku podają dni wejścia');
  await strona.locator('.wirtualna tbody td button').first().click();
  const okno = strona.locator('dialog');
  await okno.locator('svg path').first().waitFor();
  await okno.getByLabel('Pora wejścia i zakres poprzedniego dnia').check();
  await okno.locator('.legenda', { hasText: 'pora wejścia' }).waitFor();
  await zrzut(strona, 'transakcja-dni');
  await strona.keyboard.press('Escape');
}

/** Bounds of SL and TP: typed, undone, kept in the file and in a variant, and named by the result. */
async function graniceSlTp(strona, { adres, api }) {
  await strona.goto(`${adres}/#/strategie/5.3-rsi-na-wsparciu`);
  await strona.locator('#sl-min').waitFor();
  const opis = (tekst) => strona.locator('.opis-calosci', { hasText: tekst }).waitFor();
  warunek(!await strona.locator('#sl-poza').isVisible(), 'bez granic nie ma pytania, co robić poza nimi');
  await strona.fill('#sl-min', '10');
  await strona.fill('#sl-max', '25');
  await opis('Gdy SL wypada bliżej niż 10 albo dalej niż 25 pipsów od wejścia, przesuwam go do tej granicy.');
  await strona.selectOption('#sl-poza', 'pomin');
  await strona.fill('#sl-max', '');
  await opis('Gdy SL wypada bliżej niż 10 pipsów od wejścia');
  await strona.click('#cofnij');
  warunek(await strona.inputValue('#sl-max') === '25' && await strona.inputValue('#sl-poza') === 'pomin', '„Cofnij” oddaje usuniętą granicę');
  await strona.fill('#sl-max', '5');
  await strona.click('#zapisz');
  await strona.locator('.blad-pola', { hasText: '„najmniej” nie może być większe' }).waitFor();
  await strona.fill('#sl-max', '25');
  warunek(await strona.locator('.blad-pola').count() === 0, 'powód znika, gdy użytkownik poprawia granicę');
  await opis('Gdy SL wypada bliżej niż 10 albo dalej niż 25 pipsów od wejścia, nie ma transakcji.');
  await strona.selectOption('#tp-typ', 'r');
  await strona.fill('#tp-max', '40');
  await opis('Gdy TP wypada dalej niż 40 pipsów od wejścia, przesuwam go do tej granicy.');
  await strona.click('#dodaj-wariant');
  const nr = await strona.locator('.wariant').count() - 1;
  await strona.selectOption(`#war-${nr}-0-co`, 'sl');
  await strona.fill(`#war-${nr}-0-min`, '');
  await strona.locator(`[data-opis-wariantu="${nr}"]`, { hasText: 'bez transakcji, gdy dalej niż 25 pipsów' }).waitFor();
  await zrzut(strona, 'granice-sl-tp', true);
  await strona.fill(`#war-${nr}-0-min`, '99');
  await strona.click('#zapisz-nowa');
  await strona.locator(`[data-droga="warianty.${nr}"] .blad-pola`, { hasText: '„najmniej” nie może być większe' }).waitFor();
  await strona.fill(`#war-${nr}-0-min`, '');
  await strona.fill('#nazwa', 'RSI z granicami');
  await strona.click('#zapisz-nowa');
  await strona.locator('#stan-zapisu', { hasText: /^Zapisane$/ }).waitFor();
  const moja = (await api('strategie')).find((s) => s.definicja?.nazwa === 'RSI z granicami').definicja;
  warunek(isDeepStrictEqual([moja.sl, moja.tp, moja.warianty.at(-1)], [{ typ: 'sygnal', min: 10, max: 25, poza: 'pomin' }, { typ: 'r', razy: 2, max: 40 }, { sl: { typ: 'sygnal', max: 25, poza: 'pomin' } }]), 'granice są w zapisanej strategii i w wariancie');
  const id = (await api('strategie')).find((s) => s.definicja?.nazwa === 'RSI z granicami').id;
  await strona.goto(`${adres}/#/test/${id}`);
  await strona.locator('#start:enabled').waitFor();
  await ustawKrotkiTest(strona, ['EURUSD', 'AUDUSD']);
  await przetestuj(strona);
  const zalozenia = await strona.textContent('.zalozenia');
  warunek(/Granice SL\s*od 10 do 25 pipsów, poza nimi bez transakcji/.test(zalozenia) && /Granice TP\s*do 40 pipsów, poza nimi przesuwany do granicy/.test(zalozenia), 'założenia wyniku podają granice SL i TP');
}

/** One pair is traded and another one is read: the test, the versions that played and the chart. */
async function porownaniePar(strona, { adres }) {
  await strona.goto(`${adres}/#/test/10.3-smt-i-zmiana-struktury`);
  await strona.locator('#start:enabled').waitFor();
  await ustawKrotkiTest(strona, ['EURUSD']);
  await przetestuj(strona);
  await strona.locator('.wirtualna tbody td button').first().waitFor();
  warunek(true, 'strategia, która porównuje pary, ma transakcje także przy jednej zaznaczonej parze');
  warunek(await strona.locator('#grajace').count() === 0, 'gdy grała sama wersja podstawowa, wynik nie mówi o innych');
  // Two years are too short for the choice of a version, so the answer gets one that was chosen.
  const id = strona.url().split('/').at(-2);
  const koniec = await zaklocaj(strona, 'GET', `/api/wyniki/${id}`, async (droga) => {
    const w = await (await droga.fetch()).json();
    const [o] = w.strategie[0].okna;
    w.strategie[0].okna = [{ ...o, n: 30 }, { ...o, wariant: 1, opis: 'cel od 3R', n: 50 }, { ...o, wariant: 1, opis: 'cel od 3R', n: 52 }];
    await droga.fulfill({ json: w });
  });
  await strona.reload();
  await strona.locator('summary', { hasText: 'Zasady tej strategii' }).click();
  warunek(isDeepStrictEqual(await strona.locator('#grajace li').allTextContents(), [
    'wersja ze zmianą: cel od 3R (okna: 2 z 3, transakcje: 102)', 'wersja podstawowa (okna: 1 z 3, transakcje: 30)',
  ]), 'wynik mówi, które wersje grały w teście');
  await koniec();
  await zrzut(strona, 'wynik-10.3', true);
  await strona.locator('.wirtualna tbody td button').first().click();
  const okno = strona.locator('dialog');
  await okno.locator('svg path').first().waitFor();
  await okno.locator('svg text', { hasText: 'wyjście' }).first().waitFor();
  await zrzut(strona, 'transakcja-10.3');
  await strona.keyboard.press('Escape');
}

module.exports = async ({ przegladarka, serwer, wspolny }) => {
  const { adres, api } = serwer;
  const strona = await nowaStrona(przegladarka);
  await dlugieTrzymanie(strona, serwer);
  await porownaniePar(strona, serwer);
  await dniWejscia(strona, serwer);
  await graniceSlTp(strona, serwer);
  const id = await zbudujStrategie(strona, serwer);
  await strona.click('#przetestuj');
  await gotowe(strona, `**/#/test/${id}`);
  warunek(await strona.isChecked(`[id="strategia-${id}"]`), 'Test otwiera się z zaznaczoną strategią');
  await ustawKrotkiTest(strona, ['EURUSD', 'AUDUSD']);
  const przed = (await api('stan')).proby;
  await strona.locator('#podsumowanie', { hasText: /Licznik prób wzrośnie o \d+/ }).waitFor();
  const zapowiedz = Number((await strona.textContent('#podsumowanie')).match(/wzrośnie o (\d+)/)[1]);
  // two quick clicks have to start one job
  let zlecen = 0;
  strona.on('request', (z) => { if (z.method() === 'POST' && z.url().endsWith('/api/test')) zlecen++; });
  await strona.locator('#start').dblclick();
  await strona.locator('#przerwij-test').waitFor();
  warunek(zlecen === 1, 'dwa kliknięcia „Uruchom test” zaczynają jeden test');
  await strona.focus('#przerwij-test');
  await strona.waitForTimeout(3500);
  if (await strona.locator('#przerwij-test').isVisible()) {
    warunek(await fokusNa(strona) === 'przerwij-test', 'postęp odświeża się bez zabierania fokusu z „Przerwij”');
    warunek(/^\d+% · Test/.test(await strona.title()), 'postęp widać w tytule karty');
    await zrzut(strona, 'test-w-trakcie');
  }
  await strona.locator('#zobacz-wynik').waitFor({ timeout: TEST_MS });
  warunek((await api('stan')).proby - przed === zapowiedz, `licznik prób wzrósł o tyle, ile zapowiedziano (${zapowiedz})`);
  await strona.click('#zobacz-wynik');
  const werdykt = (await strona.textContent('#werdykt')).trim();
  warunek(/^(Za mało danych|Brak przewagi|Obiecująca):/.test(werdykt), 'jest werdykt 5.1');
  await strona.locator('.wirtualna, #bez-transakcji').first().waitFor();
  warunek(true, 'jest lista transakcji 5.1 albo wyjaśnienie, że ich nie ma');

  // 5.1 trades rarely on made-up prices, so the rest is checked on 5.4
  await strona.goto(`${adres}/#/test/5.4-przeciecie-srednich`);
  await strona.locator('#start:enabled').waitFor();
  warunek(!await strona.isChecked('#para-EURGBP') && await strona.isChecked('#para-AUDUSD'), 'Test pamięta odznaczone pary');
  warunek(await strona.inputValue('#data-od') === '01.01.2015' && await strona.inputValue('#data-do') === '31.12.2016', 'Test pamięta daty');
  await przetestuj(strona);
  await strona.locator('.wirtualna tbody td button').first().waitFor();
  wspolny.wynik = strona.url().split('#')[1];
  wspolny.strategia = id;
  await zrzut(strona, 'wynik-5.4', true);
  warunek(await strona.locator('#wynik-uklad, .wynik-uklad').count() === 1 && !/zyskown|pewn[ay]/i.test(await strona.textContent('main')), 'wynik nie nazywa niczego zyskownym ani pewnym');

  await strona.locator('.wirtualna tbody td button').first().click();
  const okno = strona.locator('dialog');
  await okno.locator('svg path').first().waitFor();
  for (const napis of ['wyjście', 'Sygnał H1 znany', 'czas NY']) await okno.locator('svg text', { hasText: napis }).first().waitFor();
  warunek(true, 'wykres transakcji ma wyjście, chwilę poznania sygnału i oś w czasie NY');
  await zrzut(strona, 'transakcja');
  await strona.keyboard.press('ArrowRight');
  await okno.getByText('Transakcja 2:').waitFor();
  await okno.locator('[data-transakcja="1"]').waitFor();
  warunek(true, 'strzałka w prawo pokazuje następną transakcję');
  await strona.selectOption('#interwal-wykresu', 'M15');
  await okno.locator('svg[aria-label^="Świece M15"]').waitFor();
  const swiec = Number(await strona.getAttribute('.miejsce-wykresu', 'data-swiec'));
  const pole = await okno.locator('svg').first().boundingBox();
  await strona.mouse.move(pole.x + 200, pole.y + 120);
  await strona.waitForTimeout(100);
  warunek(/NY, w Polsce \d\d:\d\d/.test(await okno.locator('.podpowiedz').innerText().catch(() => '')) || /w Polsce/.test(await okno.locator('.podpowiedz').innerText()), 'dymek świecy podaje też czas w Polsce');
  await strona.mouse.down();
  await strona.mouse.move(pole.x + 700, pole.y + 120, { steps: 6 });
  await strona.mouse.up();
  await strona.waitForFunction((n) => Number(document.querySelector('.miejsce-wykresu').dataset.swiec) > n, swiec);
  warunek(true, 'przeciągnięcie wykresu dociąga starsze świece');
  await strona.click('#kopiuj-wykres');
  await strona.locator('#kopiuj-wykres', { hasText: 'Skopiowano' }).waitFor();
  const png = await strona.evaluate(async () => { const [x] = await navigator.clipboard.read(); return (await x.getType('image/png')).size; });
  warunek(png > 5000, 'wykres kopiuje się jako obraz');
  await strona.keyboard.press('Escape');
  await okno.waitFor({ state: 'detached' });
  await strona.locator('.wirtualna tbody td button').first().click();
  await strona.locator('dialog svg[aria-label^="Świece M15"]').waitFor();
  warunek(await strona.inputValue('#interwal-wykresu') === 'M15', 'wykres pamięta wybrany interwał');
  await strona.keyboard.press('Escape');

  await strona.context().close();
};
