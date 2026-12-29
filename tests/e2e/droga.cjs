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
  await strona.fill('#tp-min', '40');
  await opis('TP jest zawsze dokładnie 40 pipsów od wejścia.');
  await strona.fill('#nazwa', 'RSI z granicami');
  await strona.click('#zapisz-nowa');
  await strona.locator('#stan-zapisu', { hasText: /^Zapisane$/ }).waitFor();
  const moja = (await api('strategie')).find((s) => s.definicja?.nazwa === 'RSI z granicami').definicja;
  warunek(isDeepStrictEqual([moja.sl, moja.tp, moja.warianty.at(-1)], [{ typ: 'sygnal', min: 10, max: 25, poza: 'pomin' }, { typ: 'r', razy: 2, min: 40, max: 40 }, { sl: { typ: 'sygnal', max: 25, poza: 'pomin' } }]), 'granice są w zapisanej strategii i w wariancie');
  const id = (await api('strategie')).find((s) => s.definicja?.nazwa === 'RSI z granicami').id;
  await strona.goto(`${adres}/#/test/${id}`);
  await strona.locator('#start:enabled').waitFor();
  await ustawKrotkiTest(strona, ['EURUSD', 'AUDUSD']);
  await przetestuj(strona);
  const zalozenia = await strona.textContent('.zalozenia');
  warunek(/Granice SL\s*od 10 do 25 pipsów, poza nimi bez transakcji/.test(zalozenia) && /Granice TP\s*dokładnie 40 pipsów(?!,)/.test(zalozenia), 'założenia wyniku podają granice SL i TP');
}

/** What happens to an open position: three rows switched on, undone, kept in the file and in a variant, and seen in the result. */
async function zarzadzaniePozycja(strona, { adres, api }) {
  const Z = '#zarzadzanie';
  const pelne = { czesc: { po: 1, procent: 50 }, na_zero: { po: 1, zapas: 1 }, kroczacy: { typ: 'r', razy: 1.5 } };
  const opis = (tekst) => strona.locator('.opis-calosci', { hasText: tekst }).waitFor();
  const zapisane = () => strona.locator('#stan-zapisu', { hasText: /^Zapisane$/ }).waitFor();
  const moja = async () => (await api('strategie')).find((s) => s.definicja?.nazwa === 'Średnie z zarządzaniem');
  await strona.goto(`${adres}/#/strategie/5.4-przeciecie-srednich`);
  const pole = strona.locator('fieldset[data-droga="zarzadzanie"]');
  await pole.waitFor();
  warunek(await pole.locator('input:checked').count() === 0 && await strona.inputValue(`${Z}-kroczacy`) === 'nie' && await pole.locator('input.liczba').count() === 0, 'zarządzanie pozycją jest wyłączone i nie pokazuje liczb');

  // the keyboard alone, and the focus stays where the hands are
  await strona.focus(`${Z}-czesc`);
  await strona.keyboard.press('Space');
  await opis('Po zysku 1 × ryzyko zamykam 50% otwartej pozycji, a reszta gra dalej.');
  warunek(await fokusNa(strona) === 'zarzadzanie-czesc', 'po włączeniu fokus zostaje na polu wyboru');
  await strona.keyboard.press('Tab');
  warunek(await fokusNa(strona) === 'zarzadzanie-czesc-procent' && await pole.getByLabel('Zamykana część w procentach').inputValue() === '50', 'liczby są zaraz za polem wyboru i mają nazwy');
  await strona.focus(`${Z}-czesc`);
  await strona.keyboard.press('Space');
  warunek(await strona.textContent('#stan-zapisu') === 'Zapisane', 'włączenie i wyłączenie nie zostawia zmiany');
  await strona.check(`${Z}-czesc`);
  await strona.check(`${Z}-na_zero`);
  await opis('Po zysku 1 × ryzyko przesuwam SL na cenę wejścia z zapasem 1 pipsa.');
  await strona.selectOption(`${Z}-kroczacy`, 'swing');
  await opis('SL przesuwam za każdy nowy swing z 5 świec H1');
  await strona.selectOption(`${Z}-kroczacy`, 'r');
  await strona.fill(`${Z}-kroczacy-razy`, '1,5');
  await opis('Gdy zysk dojdzie do 1,5 × ryzyko, SL podąża za ceną');
  await strona.uncheck(`${Z}-na_zero`);
  await strona.click('#cofnij');
  warunek(await strona.isChecked(`${Z}-na_zero`) && await strona.inputValue(`${Z}-na_zero-zapas`) === '1' && await strona.inputValue(`${Z}-kroczacy-razy`) === '1,5', '„Cofnij” oddaje wyłączoną część z jej liczbami');

  // a number out of range is named by the page, rules that cannot meet by the program
  await strona.fill('#nazwa', 'Średnie z zarządzaniem');
  await strona.fill(`${Z}-czesc-procent`, '95');
  await strona.click('#zapisz-nowa');
  await strona.locator(`[data-droga="zarzadzanie.czesc"] .blad-pola`, { hasText: 'Wpisz liczbę od 10 do 90.' }).waitFor();
  warunek(await fokusNa(strona) === 'zarzadzanie-czesc-procent', 'zła liczba dostaje fokus i powód przy sobie');
  await strona.fill(`${Z}-czesc-procent`, '50');
  await strona.selectOption('#tp-typ', 'r');
  await strona.fill('#tp-razy', '1,5');
  await strona.click('#zapisz-nowa');
  await pole.locator('.blad-pola', { hasText: 'a TP jest na 1,5 × ryzyko' }).waitFor();
  await zrzut(strona, 'pozycja-blad', true);
  await strona.fill('#tp-razy', '3');
  warunek(await pole.locator('.blad-pola').count() === 0, 'powód programu znika po poprawce');

  // the same three rows in a variant; the whole field changes at once
  await strona.click('#dodaj-wariant');
  const nr = await strona.locator('.wariant').count() - 1;
  await strona.selectOption(`#war-${nr}-0-co`, 'zarzadzanie');
  const opisWariantu = (tekst) => strona.locator(`[data-opis-wariantu="${nr}"]`, { hasText: tekst }).waitFor();
  warunek(await strona.isChecked(`#war-${nr}-0-czesc`) && await strona.inputValue(`#war-${nr}-0-kroczacy-razy`) === '1,5', 'wariant zaczyna od tego, co ma strategia');
  await strona.uncheck(`#war-${nr}-0-czesc`);
  await strona.fill(`#war-${nr}-0-na_zero-zapas`, '0');
  await opisWariantu('SL na cenę wejścia po 1 R, SL');
  await zrzut(strona, 'pozycja-edytor', true);
  for (const [width, colorScheme] of [[390, 'light'], [390, 'dark'], [800, 'dark']]) {
    await strona.setViewportSize({ width, height: 844 });
    await strona.emulateMedia({ colorScheme });
    const poza = await strona.locator('fieldset[data-droga="zarzadzanie"] *, .wariant:last-of-type *').evaluateAll((x) => x.filter((y) => y.getBoundingClientRect().right > document.documentElement.clientWidth).map((y) => y.id || y.tagName));
    warunek(!poza.length, `zarządzanie pozycją mieści się w oknie ${width}${poza.length ? `: ${poza}` : ''}`);
    await pole.scrollIntoViewIfNeeded();
    await zrzut(strona, `pozycja-edytor-${width}-${colorScheme}`);
  }
  await strona.setViewportSize({ width: 1366, height: 768 });
  await strona.emulateMedia({ colorScheme: 'light' });
  await strona.uncheck(`#war-${nr}-0-na_zero`);
  await strona.selectOption(`#war-${nr}-0-kroczacy`, 'nie');
  await opisWariantu('bez zarządzania pozycją');
  await strona.click('#zapisz-nowa');
  await zapisane();
  let { id, definicja } = await moja();
  warunek(isDeepStrictEqual([definicja.zarzadzanie, definicja.warianty.at(-1)], [pelne, { zarzadzanie: null }]), 'zarządzanie jest w zapisanej strategii i w wariancie');
  await strona.goto(`${adres}/#/strategie/5.3-rsi-na-wsparciu`);
  await strona.goto(`${adres}/#/strategie/${id}`);
  await strona.locator(`${Z}-czesc:checked`).waitFor();
  warunek(await strona.textContent('#stan-zapisu') === 'Zapisane' && !await strona.isChecked(`#war-${nr}-0-na_zero`), 'otwarta ponownie pokazuje to samo i nie jest zmieniona');
  await strona.fill('#uzasadnienie', 'Inne zdanie.');
  await strona.keyboard.press('Control+s');
  await zapisane();
  warunek(isDeepStrictEqual((await moja()).definicja, { ...definicja, uzasadnienie: 'Inne zdanie.' }), 'zapis innej zmiany nie gubi zarządzania');

  await strona.goto(`${adres}/#/test/${id}`);
  await strona.locator('#start:enabled').waitFor();
  await ustawKrotkiTest(strona, ['EURUSD', 'AUDUSD']);
  await przetestuj(strona);
  await strona.locator('.wirtualna tbody td button').first().waitFor();
  warunek(/Zarządzanie pozycją\s*zamknięcie 50% po zysku 1 × ryzyko\s*SL na cenę wejścia po zysku 1 × ryzyko z zapasem 1 pipsa\s*SL podąża za ceną w odległości 1,5 × ryzyko/.test(await strona.locator('.zalozenia').innerText()), 'założenia wyniku podają zarządzanie pozycją');
  warunek((await strona.locator('.miary').first().innerText()).includes('Transakcje zamknięte na cenie wejścia z zapasem też liczą się tu jako plus.'), 'trafność mówi, skąd są dodatkowe plusy');
  await zrzut(strona, 'pozycja-wynik', true);
  const wynik = strona.url().split('#')[1];
  const dane = `wyniki/${wynik.split('/')[2]}/0/transakcje`;
  const t = await api(dane);
  const zCzescia = t.r.findIndex((_, i) => t.czesc_t[i] && t.powod[i] === 'SL na cenie wejścia');
  warunek(zCzescia >= 0, 'jest transakcja z zamkniętą częścią i SL na cenie wejścia');
  const csv = await (await fetch(`${adres}/api/${dane}.csv`)).text();
  warunek(/Część zamknięta \(NY\);Cena części/.test(csv), 'CSV ma kolumny zamkniętej części');

  await strona.locator('.wirtualna').evaluate((x, i) => { x.scrollTop = i * 30; }, zCzescia);
  await strona.getByRole('button', { name: `Pokaż wykres transakcji ${zCzescia + 1}`, exact: true }).click();
  const okno = strona.locator('dialog');
  await okno.locator('svg [data-czesc]').waitFor();
  warunek(await okno.locator('svg text', { hasText: /^część 50%$/ }).count() === 1 && await okno.locator('.legenda', { hasText: 'przesuwany SL (schodki)' }).count() === 1, 'wykres ma znacznik zamkniętej części i schodki SL');
  warunek((await okno.innerText()).includes('Część pozycji zamknięta wcześniej:'), 'zamknięta część jest też w tekście nad wykresem');
  const x = await api(`${dane}/${zCzescia}/wykres`);
  const poziom = x.kroczacy.at(-1)[1];
  warunek(x.kroczacy[0][1] === Math.round(t.sl[zCzescia] * 1e6) / 1e6 && Math.abs(poziom - t.wejscie[zCzescia]) < 1.5 * x.pip, 'schodki zaczynają się na pierwszym SL i kończą przy cenie wejścia');
  await zrzut(strona, 'pozycja-transakcja');
  await strona.keyboard.press('Escape');

  // the rules on the list are other now, so the editor gets them from the result
  await strona.goto(`${adres}/#/strategie/${id}`);
  await strona.uncheck(`${Z}-czesc`);
  await strona.keyboard.press('Control+s');
  await zapisane();
  // which variant trades depends on the prices, so the result gets one here instead of a longer test
  const adresWyniku = (u) => u.pathname === `/api/wyniki/${wynik.split('/')[2]}`;
  await strona.route(adresWyniku, async (x) => {
    const odpowiedz = await x.fetch();
    const w = await odpowiedz.json();
    const [podstawa] = w.strategie[0].warianty;
    const { zarzadzanie, ...bez } = podstawa.definicja;
    w.strategie[0].warianty.push({ ...podstawa, opis: 'bez zarządzania pozycją', definicja: bez });
    await x.fulfill({ response: odpowiedz, json: w });
  });
  await strona.goto(`${adres}/#${wynik}`);
  await strona.click('#do-edytora');
  await gotowe(strona, '**/#/strategie/nowa');
  warunek(await strona.isChecked(`${Z}-czesc`) && await strona.inputValue(`${Z}-kroczacy-razy`) === '1,5', 'zasady z wyniku wracają do edytora razem z zarządzaniem');
  warunek(await strona.inputValue('#war-0-0-co') === 'zarzadzanie' && !await strona.isChecked('#war-0-0-na_zero'), 'wariant z wyniku też');
  await strona.unroute(adresWyniku);
  await strona.click('#odrzuc');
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
    w.strategie[0].warianty.push({ ...w.strategie[0].warianty[0], opis: 'cel od 3R' });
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

/** The expected time stands next to the number of trials and follows the settings. */
async function szacowanyCzas(strona, { adres }) {
  await strona.goto(`${adres}/#/test/9.4-ict-kierunek-dnia-i-cel`);
  const ile = strona.locator('#ile-potrwa');
  const minut = async () => Number((await ile.textContent()).match(/ok\. (\d+) min/)[1]);
  await ile.filter({ hasText: /^Szacowany czas: ok\. \d+ min\. To pierwszy szacunek na tym komputerze/ }).waitFor();
  const bez = await minut();
  await zrzut(strona, 'szacowany-czas', true);
  const szeroko = strona.viewportSize();
  await strona.setViewportSize({ width: 390, height: 844 });
  await zrzut(strona, 'szacowany-czas-390', true);
  await strona.setViewportSize(szeroko);
  const odpowiedz = strona.waitForResponse((o) => o.url().endsWith('/api/test/podglad'));
  await strona.check('#warianty');
  await odpowiedz;
  await strona.locator('#podsumowanie', { hasText: 'co najmniej o' }).waitFor();
  warunek(await minut() > 1.5 * bez, `szacowany czas rośnie razem z wariantami (${bez} min, ${await minut()} min)`);
  await strona.uncheck('#warianty');
  await ustawKrotkiTest(strona, ['EURUSD']);
  await ile.filter({ hasText: /^Szacowany czas: mniej niż minuta\./ }).waitFor();
  warunek(true, 'krótki test ma szacowany czas poniżej minuty');
}

module.exports = async ({ przegladarka, serwer, wspolny }) => {
  const { adres, api } = serwer;
  const strona = await nowaStrona(przegladarka);
  await szacowanyCzas(strona, serwer);
  await dlugieTrzymanie(strona, serwer);
  await porownaniePar(strona, serwer);
  await dniWejscia(strona, serwer);
  await graniceSlTp(strona, serwer);
  await zarzadzaniePozycja(strona, serwer);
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
