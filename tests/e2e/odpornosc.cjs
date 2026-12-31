'use strict';
// What must not happen: lost work, a doubled click, an old answer over a new one, a mute error.
// A real program answers everywhere; answers are held back or replaced only to pretend a failure.
const fs = require('node:fs');
const path = require('node:path');
const { isDeepStrictEqual } = require('node:util');
const { policz, TEST_MS, argument, bledy, warunek, nowaStrona, zrzut, zaklocaj, spoznij, gotowe, fokusNa, ustawKrotkiTest } = require('./wspolne.cjs');

const zapisana = (strona) => strona.locator('#stan-zapisu', { hasText: /^Zapisane$/ }).waitFor();
const S54 = '5.4-przeciecie-srednich';

async function zapisZOpoznieniem(strona, { adres, api }) {
  await strona.goto(`${adres}/#/strategie/${S54}`);
  await strona.locator('#nazwa').waitFor();
  const przed = await strona.inputValue('#uzasadnienie');
  let zadan = 0;
  strona.on('request', (z) => { if (z.method() === 'POST' && z.url().endsWith('/api/strategie')) zadan++; });
  const koniec = await zaklocaj(strona, 'POST', '/api/strategie', spoznij(1200));
  await strona.fill('#uzasadnienie', `${przed} Jeden.`);
  const zapisane = strona.waitForResponse((o) => o.request().method() === 'POST' && o.url().endsWith('/api/strategie'));
  await strona.click('#zapisz');
  await strona.click('#zapisz', { force: true });
  await strona.locator('#uzasadnienie').press('End');
  await strona.keyboard.type(' Dopisane w trakcie.');
  await zapisane; // a loaded machine writes the file slowly
  await strona.waitForTimeout(800); // a second save, if there were one, would show by now
  await koniec();
  warunek(zadan === 1, 'dwa kliknięcia „Zapisz” wysyłają jeden zapis');
  warunek((await strona.inputValue('#uzasadnienie')).endsWith('Jeden. Dopisane w trakcie.'), 'tekst dopisany w trakcie zapisu zostaje w polu');
  warunek((await strona.textContent('#stan-zapisu')).startsWith('Niezapisane zmiany'), 'dopisany tekst jest oznaczony jako niezapisany');
  warunek((await api('strategie')).find((s) => s.id === S54).definicja.uzasadnienie.endsWith('Jeden.'), 'na dysku jest to, co wysłano');

  await strona.click('a[data-ekran="dane"]');
  await strona.locator('#dane-probne').waitFor();
  await strona.click('a[data-ekran="strategie"]');
  await strona.locator('#nazwa').waitFor();
  warunek((await strona.inputValue('#uzasadnienie')).endsWith('Dopisane w trakcie.'), 'szkic wraca po zmianie ekranu, razem z ostatnio otwartą strategią');
  await strona.keyboard.press('F5');
  await strona.reload();
  await strona.locator('#nazwa').waitFor();
  warunek((await strona.inputValue('#uzasadnienie')).endsWith('Dopisane w trakcie.'), 'szkic wraca po odświeżeniu strony');
  warunek((await strona.textContent('#stan-zapisu')).startsWith('Przywrócono niezapisane zmiany'), 'ekran mówi, że przywrócił niezapisane zmiany');
  await strona.click('#odrzuc');
  warunek((await strona.inputValue('#uzasadnienie')).endsWith('Jeden.'), '„Odrzuć zmiany” wraca do pliku');
  await strona.click('#cofnij');
  warunek((await strona.inputValue('#uzasadnienie')).endsWith('Dopisane w trakcie.'), 'odrzucenie zmian da się cofnąć');
  await strona.click('#odrzuc');
  await zapisana(strona);
}

async function bladZapisu(strona, { adres }) {
  await strona.goto(`${adres}/#/strategie/${S54}`);
  await strona.locator('#nazwa').waitFor();
  const nazwa = await strona.inputValue('#nazwa');
  await strona.fill('#nazwa', '');
  await strona.click('#zapisz');
  await strona.locator('#nazwa[aria-invalid="true"]').waitFor();
  const opis = await strona.getAttribute('#nazwa', 'aria-describedby');
  warunek(/Podaj nazwę/.test(await strona.textContent(`[id="${opis}"]`)) && await fokusNa(strona) === 'nazwa', 'pusta nazwa: powód stoi pod polem i pole ma fokus');
  await strona.fill('#nazwa', '6.1 Wybicie Donchiana w trendzie');
  await strona.click('#zapisz');
  await strona.locator('#nazwa-blad', { hasText: 'już istnieje' }).waitFor();
  warunek(true, 'błąd z programu („już istnieje”) stoi przy polu z nazwą');
  await strona.fill('#nazwa', nazwa);
  await strona.fill('#w-sygnal-0-szybka', '999999');
  await strona.keyboard.press('Tab');
  await strona.locator('[aria-invalid="true"]').first().waitFor();
  warunek(/Wpisz liczbę od/.test(await strona.locator('.blad-pola').first().textContent()), 'liczba poza zakresem: pole mówi, jaki jest zakres');
  await strona.click('#odrzuc');

  strona.cisza(true);
  const koniec = await zaklocaj(strona, 'POST', '/api/strategie', (d) => d.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ blad: 'Dysk jest pełny.', pole: null }) }));
  await strona.fill('#uzasadnienie', 'Po błędzie zapisu.');
  await strona.click('#zapisz');
  await strona.locator('.opis-calosci .blad', { hasText: 'Dysk jest pełny.' }).waitFor();
  warunek(!await strona.getAttribute('#zapisz', 'aria-disabled') && await strona.inputValue('#uzasadnienie') === 'Po błędzie zapisu.', 'po błędzie przycisk znowu działa, a tekst zostaje');
  await koniec();
  strona.cisza(false);
  await strona.click('#zapisz');
  await zapisana(strona);
}

async function zapiszJakoNowa(strona, { adres, api }) {
  await strona.goto(`${adres}/#/strategie/${S54}`);
  await strona.locator('#nazwa').waitFor();
  const nazwa = await strona.inputValue('#nazwa');
  const ile = (await api('strategie')).length;
  await strona.locator('#zapisz-nowa').dblclick();
  await gotowe(strona, (u) => !u.hash.endsWith(S54));
  await zapisana(strona);
  await strona.waitForTimeout(500);
  const lista = await api('strategie');
  warunek(lista.length === ile + 1 && lista.some((s) => s.definicja.nazwa === `${nazwa} (2)`), 'dwa kliknięcia „Zapisz jako nową” robią jedną kopię: „Nazwa (2)”');
  warunek(await fokusNa(strona) === 'nazwa' && await strona.evaluate(() => { const n = document.activeElement; return n.selectionEnd - n.selectionStart === n.value.length; }), 'nazwa kopii jest zaznaczona do zmiany');
  // the scroll of the page stays when another strategy is chosen
  await strona.evaluate(() => window.scrollTo(0, 500));
  await strona.locator(`[id="lista-${S54}"]`).click();
  await gotowe(strona, `**/#/strategie/${S54}`);
  await strona.waitForTimeout(400);
  warunek(await strona.evaluate(() => window.scrollY) > 400, 'wybór strategii nie przewija strony na górę');

  // with thirty strategies the list has its own scrollbar and its own search
  await strona.fill('#szukaj-strategii', 'rsi trendzie');
  await strona.locator('[id="lista-8.7-rsi2-w-trendzie"]').click();
  await gotowe(strona, '**/#/strategie/8.7-rsi2-w-trendzie');
  warunek(await strona.inputValue('#szukaj-strategii') === 'rsi trendzie', 'wybór strategii nie czyści wyszukiwania');
  await strona.fill('#szukaj-strategii', '');
  await strona.reload();
  await gotowe(strona);
  await strona.locator('.lista-strategii .wybrana').waitFor();
  warunek(await strona.evaluate(() => { const [a, b] = ['.lista-strategii', '.lista-strategii .wybrana'].map((x) => document.querySelector(x).getBoundingClientRect()); return b.top >= a.top && b.bottom <= a.bottom; }), 'otwarta strategia jest widoczna na długiej liście');

  const kopia = lista.find((s) => s.definicja.nazwa === `${nazwa} (2)`).id;
  await strona.goto(`${adres}/#/strategie/${kopia}`);
  await strona.evaluate(() => window.scrollTo(0, 700));
  await strona.locator('#usun').click();
  await strona.locator('#po-usunieciu').waitFor();
  warunek(await strona.locator('dialog').count() === 0 && await fokusNa(strona) === 'cofnij-usuniecie', 'usunięcie nie pyta, a fokus stoi na „Cofnij”');
  warunek(await strona.evaluate(() => document.getElementById('po-usunieciu').getBoundingClientRect().top >= document.getElementById('pasek').getBoundingClientRect().bottom), 'widać też, co usunięto');
  warunek(!(await api('strategie')).some((s) => s.id === kopia), 'strategia zniknęła z listy');
  await zrzut(strona, 'usunieta-strategia');
  await strona.click('#cofnij-usuniecie');
  await gotowe(strona, `**/#/strategie/${kopia}`);
  warunek((await api('strategie')).some((s) => s.id === kopia) && await strona.inputValue('#nazwa') === `${nazwa} (2)`, '„Cofnij” przywraca usuniętą strategię');
  await strona.locator('#usun').click();
  await strona.locator('#po-usunieciu').waitFor();
}

async function cofanie(strona, { adres }) {
  await strona.goto(`${adres}/#/strategie/${S54}`);
  await strona.locator('#nazwa').waitFor();
  const stan = () => strona.evaluate(() => [...document.querySelectorAll('#tresc select, #tresc input, #tresc textarea')].map((x) => (x.type === 'checkbox' ? x.checked : x.value)).join('|'));
  const przed = await stan();
  await strona.locator('[data-warunek="kontekst-0"] .usun').click();
  warunek(await strona.locator('[data-warunek="kontekst-0"]').count() === 0 && /usunięto warunek/.test(await strona.textContent('#ostatnia-zmiana')), 'usunięcie warunku nie pyta i jest opisane obok „Cofnij”');
  warunek(await fokusNa(strona) === 'dodaj-kontekst', 'po usunięciu warunku fokus stoi obok');
  await strona.keyboard.press('Control+z');
  warunek(await stan() === przed, 'Ctrl+Z przywraca warunek razem z wariantami');
  const klocek = await strona.inputValue('#w-sygnal-0-klocek');
  await strona.selectOption('#w-sygnal-0-klocek', 'rsi');
  await strona.selectOption('#w-sygnal-0-klocek', klocek);
  warunek(await stan() === przed, 'powrót do poprzedniego klocka oddaje jego ustawienia i warianty');
  await strona.click('#g-0');
  await strona.click('#g-doba');
  await strona.click('#cofnij');
  warunek(await strona.getAttribute('#g-0', 'aria-pressed') === 'true', 'usunięte godziny wracają');
  await strona.click('#odrzuc');
  await zapisana(strona);
}

async function wersje(strona, { adres }) {
  await strona.goto(`${adres}/#/strategie/6.3-rsi-w-trendzie`);
  await strona.locator('#nazwa').waitFor();
  const oryginal = await strona.inputValue('#uzasadnienie');
  await strona.fill('#uzasadnienie', 'Moja wersja.');
  await strona.click('#zapisz');
  await zapisana(strona);
  await strona.click('#oryginal');
  await strona.waitForFunction((x) => document.getElementById('uzasadnienie').value === x, oryginal);
  await strona.click('#cofnij');
  await strona.waitForFunction(() => document.getElementById('uzasadnienie').value === 'Moja wersja.');
  warunek(true, '„Przywróć oryginał” działa i da się cofnąć');
  await strona.click('#poprzednia-wersja');
  await strona.waitForFunction((x) => document.getElementById('uzasadnienie').value === x, oryginal);
  warunek(true, '„Poprzednia wersja” wraca do pliku sprzed zapisu');
  await strona.locator('#usun').click();
  await strona.locator('#po-usunieciu').waitFor();
  await strona.click('#przywroc-gotowe');
  await strona.locator('[id="lista-6.3-rsi-w-trendzie"]').waitFor();
  warunek(true, '„Przywróć gotowe strategie” oddaje usuniętą strategię');
}

async function plikiStrategii(strona, { adres, folder }) {
  const zly = path.join(folder, 'strategie', 'uszkodzona.json');
  fs.mkdirSync(path.dirname(zly), { recursive: true }); // run alone, this case comes before the program has made its folder
  fs.writeFileSync(zly, '{"nazwa": "uci');
  await strona.goto(`${adres}/#/strategie/nie-ma-takiej`);
  await strona.locator('[data-nieczytelne="strategie"]', { hasText: 'uszkodzona.json' }).waitFor();
  warunek(await strona.getByText('Nie ma już tej strategii na liście.').isVisible(), 'adres strategii, której nie ma: jest wyjaśnienie i otwarta inna');
  warunek(await strona.locator('.lista-strategii a').count() > 5, 'uszkodzony plik strategii jest na liście z powodem, a pozostałe działają');
  fs.rmSync(zly);
  const dobry = path.join(folder, 'z-pliku.json');
  const wzor = JSON.parse(fs.readFileSync(path.join(folder, 'strategie', `${S54}.json`), 'utf8'));
  fs.writeFileSync(dobry, JSON.stringify(wzor));
  await strona.setInputFiles('#plik-strategii', dobry);
  await gotowe(strona, '**/#/strategie/nowa');
  await strona.waitForFunction((n) => document.getElementById('nazwa')?.value === n, `${wzor.nazwa} (2)`);
  warunek(true, 'plik strategii otwiera się jako niezapisana kopia z wolną nazwą');
  await strona.click('#cofnij');
  warunek(await strona.inputValue('#nazwa') === '', 'wczytanie pliku da się cofnąć');
  for (const tresc of ['[1,2]', '5', 'to nie json']) {
    fs.writeFileSync(dobry, tresc);
    await strona.setInputFiles('#plik-strategii', dobry);
    await strona.locator('.blad', { hasText: /z-pliku\.json.*nie jest plik.*strategii z tego programu|z-pliku\.json: To nie jest plik strategii/ }).waitFor();
    warunek(!/Odśwież stronę/.test(await strona.textContent('main')), `plik, który nie jest strategią, jest nazwany po imieniu: ${tresc}`);
  }
}

/** The same strategy in two cards: neither takes the other's changes away without asking, and the test runs what is seen. */
async function dwieKarty(strona, { adres, api }) {
  const id = '6.3-rsi-w-trendzie';
  const wPliku = async () => (await api('strategie')).find((s) => s.id === id).definicja;
  const przed = await wPliku();
  const otworz = async (karta) => { await karta.goto(`${adres}/#/strategie/${id}`); await karta.reload(); await karta.locator('#nazwa').waitFor(); };
  const druga = await strona.context().newPage();
  const zmien = async (karta, tekst) => { await karta.fill('#uzasadnienie', tekst); await karta.click('#zapisz'); };
  const wybierz = async (guzik) => { await strona.locator('dialog', { hasText: 'zmieniła się poza tą kartą' }).waitFor(); await strona.click(guzik); await strona.locator('dialog').waitFor({ state: 'detached' }); };
  await otworz(strona);
  await otworz(druga);
  await zmien(druga, 'Z drugiej karty.');
  await zapisana(druga);

  await zmien(strona, 'Z pierwszej karty.');
  await strona.locator('#te-same-zasady').waitFor();
  warunek((await wPliku()).uzasadnienie === 'Z drugiej karty.', 'zapis z pierwszej karty pyta, zanim coś nadpisze');
  await wybierz('dialog button:has-text("Anuluj")');
  warunek((await wPliku()).uzasadnienie === 'Z drugiej karty.' && await strona.inputValue('#uzasadnienie') === 'Z pierwszej karty.', '„Anuluj” zostawia obie wersje tam, gdzie były');
  await strona.click('#zapisz');
  await wybierz('#wez-z-dysku');
  warunek(await strona.inputValue('#uzasadnienie') === 'Z drugiej karty.' && await strona.textContent('#stan-zapisu') === 'Zapisane', '„Weź wersję z dysku” wczytuje ją do edytora');
  await strona.click('#cofnij');
  warunek(await strona.inputValue('#uzasadnienie') === 'Z pierwszej karty.', 'a „Cofnij” oddaje wersję z karty');
  await strona.click('#zapisz');
  await zapisana(strona);
  warunek((await wPliku()).uzasadnienie === 'Z pierwszej karty.', 'po wyborze zapis już nie pyta');

  // the second card knows nothing of it and looks saved, so its test would have run other rules than it shows
  await druga.selectOption('#sl-typ', 'atr');
  await druga.click('#zapisz');
  await druga.locator('dialog .obie-wersje').waitFor();
  await zrzut(druga, 'dwie-karty');
  await druga.click('#zostaw-moja');
  await zapisana(druga);
  warunek((await wPliku()).sl.typ === 'atr', '„Zostaw wersję z tej karty” zapisuje ją');
  await strona.click('#przetestuj');
  await wybierz('#wez-z-dysku');
  warunek(strona.url().includes('/strategie/') && await strona.inputValue('#sl-typ') === 'atr', '„Przetestuj” w starszej karcie pokazuje najpierw zasady z pliku');
  await strona.click('#przetestuj');
  await strona.locator('#start').waitFor();
  warunek(true, 'a drugie kliknięcie idzie do testu');
  await druga.close();
  await api('strategie', { id, definicja: przed });
}

/** Hours in which the program never enters: said in the editor and before the trials are used up. */
async function godzinyBezWejsc(strona, { adres, api }) {
  await strona.goto(`${adres}/#/strategie/${S54}`);
  await strona.reload();
  await strona.locator('#g-dodaj').waitFor();
  const przed = (await api('strategie')).find((s) => s.id === S54).definicja;
  await strona.click('#g-doba');
  await strona.click('#g-dodaj');
  const godziny = async (od, do_) => { await strona.fill('#g-od-0', od); await strona.fill('#g-do-0', do_); await strona.keyboard.press('Tab'); };
  await godziny('03:00', '03:00');
  warunek(/są takie same/.test(await strona.textContent('#g-do-0-blad')) && await strona.getAttribute('#g-od-0', 'aria-invalid') !== 'true', 'równe godziny: powód stoi przy drugiej z nich');
  await strona.click('#zapisz');
  warunek(await fokusNa(strona) === 'g-do-0' && /Nie zapisano/.test(await strona.textContent('.opis-calosci')), 'zapis się zatrzymuje i prowadzi do tego pola');
  await strona.fill('#g-od-0', '02:00');
  warunek(await strona.getAttribute('#g-do-0', 'aria-invalid') !== 'true', 'zmiana pierwszej godziny zdejmuje powód');
  warunek(await strona.locator('.opis-calosci [data-uwaga]').count() === 0, 'zwykłe godziny nie mają uwagi');
  await godziny('16:45', '18:00');
  await strona.locator('.opis-calosci [data-uwaga]', { hasText: 'ani jednej transakcji' }).waitFor();
  await zrzut(strona, 'godziny-bez-wejsc');
  await strona.click('#przetestuj');
  await strona.locator('#podsumowanie [data-uwaga]', { hasText: 'ani jednej transakcji' }).waitFor();
  warunek(await strona.isEnabled('#start'), 'uwaga o godzinach stoi w edytorze i przed startem testu, ale niczego nie blokuje');
  warunek(/północy UTC/.test(await strona.textContent('#polnoc-utc')), 'ekran „Test” mówi, od której godziny liczy się dzień');
  await strona.goto(`${adres}/#${await policz({ api }, S54)}`);
  await strona.locator('#bez-transakcji', { hasText: '16:45' }).waitFor();
  warunek(!/poluzuj/.test(await strona.textContent('#bez-transakcji')), 'wynik bez transakcji mówi, że winne są godziny');
  await api('strategie', { id: S54, definicja: przed });
}

/** A new name or a new reason does not make another strategy, and the file of a result has its variants. */
async function zasadyPoZmianieNazwy(strona, { adres, api, folder }, wynik) {
  const przed = (await api('strategie')).find((s) => s.id === S54).definicja;
  const powtorka = async () => { await strona.goto('about:blank'); await strona.goto(`${adres}/#${wynik}`); await strona.locator('#powtorz').waitFor(); return strona.isEnabled('#powtorz'); };
  await api('strategie', { id: S54, definicja: { ...przed, nazwa: 'Po nowemu', uzasadnienie: 'Inne zdanie.' } });
  warunek(await powtorka() && await strona.locator('#powod-powtorki').count() === 0, 'po zmianie nazwy i uzasadnienia wynik da się powtórzyć');
  await strona.click('#powtorz');
  await strona.locator(`[id="strategia-${S54}"]:checked`).waitFor();
  warunek(!/Pominięto/.test(await strona.textContent('#z-wyniku')), 'i zaznacza strategię z nową nazwą');
  await api('strategie', { id: S54, definicja: { ...przed, sl: { typ: 'atr', razy: 7 } } });
  warunek(!await powtorka(), 'inne zasady to nadal inna strategia');
  const [pobrany] = await Promise.all([strona.waitForEvent('download'), strona.click('a:has-text("Plik ustawień strategii")')]);
  const plik = path.join(folder, 'z-wyniku.json');
  await pobrany.saveAs(plik);
  await strona.click('#do-edytora');
  await gotowe(strona, '**/#/strategie/nowa');
  const zWyniku = (x) => JSON.stringify([x.sygnal, x.sl, x.warianty]);
  const zPliku = JSON.parse(fs.readFileSync(plik, 'utf8'));
  await strona.click('#zapisz');
  await zapisana(strona);
  const kopia = decodeURIComponent(strona.url().split('/').at(-1));
  const wEdytorze = (await api('strategie')).find((s) => s.id === kopia).definicja;
  warunek(zWyniku(zPliku) === zWyniku(wEdytorze), '„Plik ustawień strategii” i „Otwórz w edytorze” dają to samo');
  await strona.click('#usun');
  await strona.locator('#po-usunieciu').waitFor();
  warunek(!(await api('strategie')).some((s) => s.id === kopia), 'kopię z wyniku da się usunąć');
  await api('strategie', { id: S54, definicja: przed });
}

/** Every control reached with Tab has to be visible, not hidden under the bars at the top and the bottom. */
async function tabPodPanelem(strona, { adres }) {
  await strona.setViewportSize({ width: 1084, height: 681 });
  await strona.goto(`${adres}/#/strategie/${S54}`);
  await strona.locator('#nazwa').waitFor();
  await strona.focus('#nazwa');
  const zakryte = [];
  let doszlo = false;
  for (let i = 0; i < 160 && !doszlo; i++) {
    await strona.keyboard.press('Tab');
    await strona.waitForTimeout(25);
    const x = await strona.evaluate(() => {
      const a = document.activeElement;
      const r = a.getBoundingClientRect();
      const w = document.elementFromPoint(r.left + Math.min(r.width / 2, 40), r.top + r.height / 2);
      const cel = a.type === 'checkbox' ? a.parentElement : a;
      return { id: a.id, nazwa: a.textContent.slice(0, 30), dobrze: Boolean(w && (cel.contains(w) || w.contains(a) && w.tagName === 'LABEL')), panel: Boolean(a.closest('.opis-calosci')) };
    });
    if (x.panel) doszlo = true;
    else if (!x.dobrze) zakryte.push(x.id || x.nazwa);
  }
  warunek(doszlo && !zakryte.length, `Tab w edytorze nie wchodzi pod panel ani pod pasek${zakryte.length ? `: ${zakryte.join(', ')}` : ''}`);
  await strona.setViewportSize({ width: 1366, height: 768 });
}

async function ustawieniaTestu(strona, { adres, api }) {
  await strona.goto(`${adres}/#/test/${S54}`);
  await strona.locator('#start').waitFor();
  await ustawKrotkiTest(strona, ['AUDUSD']);
  await strona.fill('#data-do', '');
  await strona.locator('#data-do[aria-invalid="true"]').waitFor();
  warunek(await strona.isDisabled('#start') && /Popraw zaznaczone pola/.test(await strona.textContent('#powod-startu')), 'pusta data to błąd: start jest zablokowany z powodem');
  await strona.fill('#data-do', '31.02.2016');
  await strona.keyboard.press('Tab');
  warunek(/Wpisz datę w postaci/.test(await strona.textContent('#data-do-blad')), 'dzień, którego nie ma w kalendarzu, jest odrzucony przy polu');
  await strona.fill('#data-do', '01.02.2015');
  await strona.keyboard.press('Tab');
  await strona.locator('#data-do-blad', { hasText: /pół roku/ }).waitFor();
  warunek(true, 'błąd z programu (za krótki zakres) stoi przy dacie');
  await zrzut(strona, 'test-bledy');
  await strona.fill('#data-do', '31.12.2016');
  await strona.fill('#spread-EURUSD', '');
  warunek(await strona.isDisabled('#start'), 'pusty koszt blokuje start');
  await strona.fill('#spread-EURUSD', '3,5');
  warunek(await strona.getByText('domyślnie 1', { exact: true }).isVisible(), 'zmieniony koszt jest oznaczony');
  await strona.click('a[data-ekran="wynik"]');
  await strona.locator('h1', { hasText: 'Wyniki' }).waitFor();
  warunek(await strona.evaluate(() => document.activeElement.tagName) === 'H1', 'po zmianie ekranu fokus stoi na nagłówku');
  await strona.click('a[data-ekran="test"]');
  await strona.locator('#start').waitFor();
  await strona.reload();
  await strona.locator('#start').waitFor();
  warunek(await strona.isChecked('#para-AUDUSD') && !await strona.isChecked('#para-EURUSD') && await strona.inputValue('#spread-EURUSD') === '3,5' && await strona.isChecked(`[id="strategia-${S54}"]`),
    'wybór na „Test” przeżywa zmianę ekranu i odświeżenie');
  // the page has its own copy at once, and the program gets it up to a second later
  const wProgramie = async () => (await api('ustawienia')).test?.odznaczone.sort().join();
  for (let i = 0; i < 100 && await wProgramie() !== 'EURAUD,EURGBP,EURUSD,USDCHF'; i++) await new Promise((t) => setTimeout(t, 100));
  warunek(await wProgramie() === 'EURAUD,EURGBP,EURUSD,USDCHF', 'zapamiętane są pary odznaczone');
  await strona.click('#koszty-domyslne');
  warunek(await strona.inputValue('#spread-EURUSD') === '1', '„Przywróć domyślne” działa');

  // the slow first answer must not cover the newer one
  const koniec = await zaklocaj(strona, 'POST', '/api/test/podglad', async (d) => {
    await new Promise((t) => setTimeout(t, 1500));
    await d.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ nowe_proby: 777, najmniej: 777, warianty: 1, strategie: 1, juz_liczony: null }) }).catch(() => {});
  });
  await strona.check('#para-EURGBP');
  await strona.waitForTimeout(600);
  await strona.uncheck('#para-EURGBP');
  await strona.locator('#podsumowanie strong').waitFor();
  await strona.waitForTimeout(1800);
  warunek(!/777/.test(await strona.textContent('#podsumowanie')), 'spóźniona odpowiedź nie nadpisuje nowszej');
  await koniec();
}

async function juzLiczone(strona, { adres }, wynik) {
  await strona.goto(`${adres}/#${wynik}`);
  await strona.click('#powtorz');
  await strona.locator('#z-wyniku').waitFor();
  await strona.locator('#gotowy-wynik').waitFor();
  warunek(/Licznik prób się nie zmieni/.test(await strona.textContent('#podsumowanie')), '„Powtórz z tymi ustawieniami” poznaje, że to już było liczone');
  await strona.click('#gotowy-wynik');
  await strona.locator('#werdykt').waitFor();
  warunek(strona.url().includes(wynik.split('/')[2]), 'i prowadzi do gotowego wyniku');
}

async function przerwanyTest(strona, { adres }) {
  await strona.goto(`${adres}/#/test/${S54}`);
  await strona.locator('#start').waitFor();
  await ustawKrotkiTest(strona, ['EURUSD', 'AUDUSD', 'EURAUD', 'EURGBP', 'USDCHF']);
  await strona.locator('#podsumowanie strong').waitFor();
  await strona.click('#start');
  await strona.locator('#przerwij-test').waitFor();
  await strona.click('a[data-ekran="strategie"]');
  await strona.locator('#praca button', { hasText: 'Przerwij' }).waitFor();
  warunek(true, 'postęp i „Przerwij” są w pasku na każdym ekranie');
  await strona.click('a[data-ekran="test"]');
  await strona.click('#przerwij-test');
  await strona.locator('#postep-testu', { hasText: 'Test przerwany' }).waitFor({ timeout: TEST_MS });
  await strona.locator('#start:enabled').waitFor();
  warunek(true, 'po przerwaniu ekran mówi, co zostało, i pozwala zacząć znowu');
  await strona.locator('#praca button').click();
  warunek(await strona.locator('#praca').isHidden(), 'wiadomość o przerwanej pracy daje się ukryć');
}

async function ekranWyniku(strona, { adres }, wynik) {
  // Made-up prices have no edge, so the verdict that shows this field is put into the answer.
  let poziomy = { klocki: ['poziom', 'fibo'], ile: 100, n: 118.4, srednia: -0.05, od: -0.2, do: 0.1, n_prawdziwych: 12, srednia_prawdziwych: 0.04, lepsza_od: 78 };
  const koniec = await zaklocaj(strona, 'GET', `/api/wyniki/${wynik.split('/')[2]}`, async (droga) => {
    const w = await (await droga.fetch()).json();
    w.strategie[0].werdykt = 'Obiecująca';
    w.strategie[0].poziomy = poziomy;
    await droga.fulfill({ json: w });
  }, 9);
  const otworz = async () => { await strona.goto('about:blank'); await strona.goto(`${adres}/#${wynik}`); await strona.locator('#losowe-poziomy').waitFor(); };
  for (const [zmiana, zdanie] of [
    [{ lepsza_od: 96 }, /Prawie wszystkie wersje losowe wypadły gorzej\. .*nie dowodzi/], [{ lepsza_od: 2 }, /wypadły lepiej/],
    [{ n: 0.11, srednia: 0.8, od: 0.8, do: 2, lepsza_od: null }, /miały średnio 0 transakcji, a strategia 12\. Z tylu transakcji nie da się ich porównać/], [{ srednia: 0.04, od: 0.04, do: 0.04, lepsza_od: 50 }, /wyszły takie same jak strategia, więc porównanie nic nie mówi/], [{}, /Nie widać, żeby liczyło się akurat to miejsce/],
  ]) {
    const pelne = poziomy;
    poziomy = { ...pelne, ...zmiana };
    await otworz();
    warunek(zdanie.test(await strona.textContent('#losowe-poziomy')), `losowe poziomy: ${zdanie.source}`);
    poziomy = pelne;
  }
  const opis = await strona.textContent('#losowe-poziomy');
  warunek(/„Cena na wsparciu lub oporze”, „Zniesienie Fibonacciego”/.test(opis) && /W 90 na 100 wersji od −0,20\sR do \+0,10\sR/.test(opis) && /78%/.test(opis) && /w każdej ok\. 118 transakcji/.test(opis) && /\+0,04\sRŚredni wynik strategii, 12 transakcji/.test(opis) && /Liczy się tu 12 z \d+ transakcji Twojej strategii: tylko te/.test(opis) && /inny koszt w R/.test(opis) && !/undefined|NaN|null/.test(opis), `losowe poziomy: nazwy klocków, przedział i odsetek (${opis})`);
  await strona.locator('#losowe-poziomy').scrollIntoViewIfNeeded();
  await zrzut(strona, 'losowe-poziomy');
  warunek(/spadek ponad [\d,]+\sR/.test(await strona.locator('.miary div', { hasText: 'Kiedy przestać' }).first().textContent()), 'przy strategii z przewagą obok obsunięcia stoi „Kiedy przestać”');
  await koniec();
  await strona.goto(`${adres}/#/strategie`);
  await strona.locator('#nazwa').waitFor();
  await strona.goto(`${adres}/#${wynik}`);
  await strona.locator('.wirtualna tbody td button').first().waitFor();
  const wszystkich = Number((await strona.textContent('#ile-transakcji')).match(/^[\d\s]+/)[0].replace(/\s/g, ''));
  warunek(await strona.locator('#statystyka').evaluate((d) => !d.open) && /Holma/.test(await strona.textContent('#statystyka')), 'p po Holmie i DSR są zwinięte pod „Szczegóły statystyczne”');
  warunek(/przy średnio/.test(await strona.locator('.miary', { hasText: 'Trafność' }).first().textContent()), 'trafność stoi razem ze średnim wynikiem');
  warunek(/w 95 na 100 przypadków nie przekraczał [\d,]+/.test(await strona.locator('.miary').first().textContent()), 'obok obsunięcia z historii stoi możliwe obsunięcie');
  const kiedy = strona.locator('.miary div', { hasText: 'Kiedy przestać' });
  warunek(await kiedy.count() === 0, 'bez przewagi nie ma „Kiedy przestać”');
  warunek(await strona.locator('#pozniej tbody tr').count() === 5 && /średni wynik wyniósłby/.test(await strona.textContent('#sl-najgorzej')), 'jest tabela „Gdy wejdziesz później” i wynik przy najgorszym wypełnieniu SL');
  const dni = await strona.locator('#zmiennosc tbody tr').evaluateAll((x) => x.map((y) => [y.cells[0].textContent, Number(y.cells[2].textContent.replace(/\s/g, ''))]));
  warunek(['spokojne', 'zwykłe', 'nerwowe'].every((x, i) => dni[i]?.[0] === x) && dni.reduce((a, [, n]) => a + n, 0) === wszystkich, `spokojne, zwykłe i nerwowe dni mają razem wszystkie transakcje (${dni.map((x) => x.join(' ')).join(', ')})`);
  const podzialy = await strona.locator('[data-podzial]').evaluateAll((x) => x.map((y) => y.dataset.podzial));
  for (const k of ['rok', 'para', 'kierunek', 'dzien', 'sesja', 'powod', 'sl_spready', 'godzina']) {
    warunek(podzialy.includes(k), `jest podział: ${k}`);
    const slupki = strona.locator(`[data-podzial="${k}"] [role="button"]`);
    const slupek = slupki.first();
    const n = Number((await slupek.getAttribute('aria-label')).match(/([\d\s]+) transakcj/)[1].replace(/\s/g, ''));
    await slupek.click();
    const tekst = await strona.textContent('#ile-transakcji');
    const widac = Number(tekst.match(/^[\d\s]+/)[0].replace(/\s/g, ''));
    warunek(widac === n && await slupki.first().getAttribute('aria-pressed') === 'true', `kliknięty słupek (${k}) zostawia na liście dokładnie jego transakcje`);
    if (n < wszystkich) await strona.click('#wszystkie-transakcje'); else await slupki.first().click();
  }
  const rozlozenie = () => strona.locator('.miary div', { hasText: 'Rozłożenie w czasie' }).textContent();
  warunek(/różnych dat wejścia w Nowym Jorku/.test(await rozlozenie()) && /od pierwszej do ostatniej transakcji/.test(await strona.textContent('#jak-polowy')), 'przy dniach i połowach stoi, co dokładnie liczą');
  // a result of an earlier version of the program, which counted days of the market
  const stary = await zaklocaj(strona, 'GET', `/api/wyniki/${wynik.split('/')[2]}`, async (droga) => {
    const o = await droga.fetch();
    const w = await o.json();
    for (const x of w.strategie) { delete x.odpornosc.dni_ny; x.odpornosc.dni = 77; }
    await droga.fulfill({ response: o, json: w });
  });
  await strona.reload();
  await strona.locator('#filtr-wynik').waitFor();
  warunek(/77 dni.*dni rynku z wejściem, liczonych od 17:00/.test(await rozlozenie()), 'starszy wynik mówi, że liczył dni rynku od 17:00');
  await stary();
  const wyniki = await strona.evaluate(async (x) => (await (await fetch(x)).json()).r, `/api/wyniki/${wynik.split('/')[2]}/0/transakcje`);
  for (const [co, pasuje] of [['zysk', (r) => r > 0], ['zero', (r) => r === 0], ['strata', (r) => r < 0]]) {
    await strona.selectOption('#filtr-wynik', co);
    const ma = wyniki.filter(pasuje).length;
    const tekst = await strona.textContent('#ile-transakcji');
    warunek(ma ? Number(tekst.match(/^[\d\s]+/)[0].replace(/\s/g, '')) === ma : /Żadna transakcja nie pasuje/.test(tekst), `filtr „${co}” zostawia dokładnie swoje transakcje (${ma})`);
  }
  await strona.reload();
  await strona.locator('#filtr-wynik').waitFor();
  warunek(await strona.inputValue('#filtr-wynik') === 'strata' && await strona.locator('#wyczysc-filtry').isVisible(), 'filtry transakcji są zapamiętane');
  await strona.click('#wyczysc-filtry');
  await strona.fill('#ryzyko', '0,5');
  warunek(/Przy ryzyku 0,5% konta .* nie obietnica|a nie obietnica/.test(await strona.textContent('#na-procenty')), 'procent konta jest tylko małą linią, po wpisaniu ryzyka');
  await strona.fill('#ryzyko', '');
  await zrzut(strona, 'wynik-podzial', true);
  await strona.click('#do-edytora');
  await gotowe(strona, `**/#/strategie/${S54}`);
  warunek(true, '„Otwórz w edytorze” otwiera strategię z listy, gdy zasady są te same');
}

/** Nothing in a result names an hour in which the strategy could not enter. */
async function godzinyWejscia(strona, { adres, api }) {
  const d = (await api('strategie')).find((s) => s.id === '6.1-donchian-w-trendzie').definicja;
  const gotowy = await policz({ api }, { ...d, nazwa: 'Tylko od 02:15 do 04:45', godziny: [['02:15', '04:45']], warianty: [] });
  await strona.goto(`${adres}/#${gotowy}`);
  await strona.locator('.wirtualna tbody td button').first().waitFor();
  const slupki = (k) => strona.locator(`[data-podzial="${k}"] [data-grupa]`).evaluateAll((x) => x.map((y) => y.getAttribute('aria-label').split(': ')[0]));
  const [godziny, sesje] = [await slupki('godzina'), await slupki('sesja')];
  warunek(isDeepStrictEqual(godziny, ['02:15–03:00', '03:00', '04:00–04:45']), `wykres godzin ma tylko godziny strategii (${godziny.join(', ')})`);
  warunek(isDeepStrictEqual(sesje, ['Azja (02:15–03:00)', 'Londyn (03:00–04:45)']), `sesje mają w nazwie tylko godziny strategii (${sesje.join(', ')})`);
  for (const [k, nazwy] of [['godzina', godziny], ['sesja', sesje]]) {
    warunek(isDeepStrictEqual((await strona.locator(`#filtr-${k} option`).allTextContents()).slice(1), nazwy), `filtr listy ma te same nazwy: ${k}`);
    const slupek = strona.locator(`[data-podzial="${k}"] [role="button"]`).first();
    const n = (await slupek.getAttribute('aria-label')).match(/(\d+) transakcj/)[1];
    await slupek.click();
    const zdanie = await strona.locator('span', { hasText: 'Lista transakcji pokazuje teraz tylko' }).textContent();
    const widac = (await strona.textContent('#ile-transakcji')).match(/^\d+/)?.[0];
    warunek(zdanie.includes(` (NY): ${nazwy[0]}.`) && widac === n, `kliknięty słupek pokazuje swoje transakcje i nazywa je tak samo (${n}, widać ${widac}): ${zdanie}`);
    await strona.click('#wszystkie-transakcje');
  }
  await strona.locator('[data-podzial="godzina"]').scrollIntoViewIfNeeded();
  await zrzut(strona, 'wynik-godziny');
}

/** Another version of the strategy played a part of the test: the screen shows its rules and not only the base ones. */
async function innaWersjaWTescie(strona, { adres, api }) {
  const d = (await api('strategie')).find((s) => s.id === '6.1-donchian-w-trendzie').definicja;
  const gotowy = await policz({ api }, { ...d, nazwa: 'Wejścia od 02:15 do 04:45', godziny: [['02:15', '04:45']], warianty: [] });
  const [, , id] = gotowy.split('/');
  // Made-up prices would have to choose the other version, so the answer says that it was chosen: the real
  // entries belong to the other version, and the base one gets hours without any of them.
  let bazaGra = true;
  const koniec = [
    await zaklocaj(strona, 'GET', `/api/wyniki/${id}`, async (droga) => {
      const w = await (await droga.fetch()).json();
      const [s] = w.strategie;
      const [okno] = s.okna;
      const inna = { ...s.warianty[0], opis: 'inne godziny', definicja: { ...s.definicja, dni: ['nd', 'pn', 'wt', 'sr', 'cz', 'pt'] } };
      s.definicja = { ...s.definicja, godziny: [['13:00', '15:00']] };
      s.warianty = [{ ...s.warianty[0], definicja: s.definicja }, inna];
      s.okna = [...(bazaGra ? [{ ...okno, n: 1 }] : []), { ...okno, wariant: 1 }, { ...okno, wariant: 1 }];
      await droga.fulfill({ json: w });
    }, 9),
    await zaklocaj(strona, 'GET', `/api/wyniki/${id}/0/transakcje`, async (droga) => {
      const t = await (await droga.fetch()).json();
      await droga.fulfill({ json: { ...t, wariant: t.wariant.map(() => 1) } });
    }, 9),
  ];
  const zalozenie = async (nazwa) => (await strona.locator('.zalozenia dl > div', { hasText: nazwa }).locator('dd').innerText()).split('\n');
  const otworz = async () => { await strona.goto('about:blank'); await strona.goto(`${adres}/#${gotowy}`); await strona.locator('.wirtualna tbody td button').first().waitFor(); };
  await otworz();
  let godziny = await zalozenie('Godziny wejścia');
  warunek(isDeepStrictEqual(godziny, ['13:00–15:00 (okna testu: 1 z 3)', '02:15–04:45 (okna testu: 2 z 3)']), `założenia podają godziny obu wersji, które grały (${godziny.join('; ')})`);
  warunek(isDeepStrictEqual(await zalozenie('Koniec pozycji'), ['najpóźniej piątek 16:00 NY']), 'zasada wspólna dla obu wersji stoi raz');
  const dni = await strona.locator('[data-podzial="dzien"] svg').textContent();
  warunek(['pn', 'wt', 'śr', 'czw', 'pt'].every((x) => dni.includes(x)) && !/śro|po(?!n)|pi/.test(dni), 'dni mają pod słupkami zwykłe skróty');
  await zrzut(strona, 'wynik-dwie-wersje', true);
  bazaGra = false;
  await otworz();
  godziny = await zalozenie('Godziny wejścia');
  warunek(isDeepStrictEqual(godziny, ['02:15–04:45']), `założenia nie podają godzin wersji, która nie grała (${godziny.join('; ')})`);
  await strona.locator('.wirtualna tbody td button').first().click();
  const okno = strona.locator('dialog');
  await okno.locator('svg path').first().waitFor();
  await okno.getByLabel('Pora wejścia i zakres poprzedniego dnia').check();
  await okno.locator('.legenda', { hasText: 'pora wejścia' }).waitFor();
  const wPorze = await okno.locator('svg').first().evaluate((svg) => {
    const x = Number(svg.querySelector('line[stroke="var(--seria2)"]').getAttribute('x1')); // the SL starts at the entry
    return [...svg.querySelectorAll('rect[fill="var(--zaznaczenie)"]')].some((r) => { const od = Number(r.getAttribute('x')); return od <= x && x <= od + Number(r.getAttribute('width')); });
  });
  warunek(wPorze, 'wejście leży w zaznaczonej porze wejścia swojej wersji');
  await zrzut(strona, 'transakcja-inna-wersja');
  await strona.keyboard.press('Escape');
  for (const f of koniec) await f();
}

async function listaWynikow(strona, { adres, api, folder }, wynik) {
  const id = wynik.split('/')[2];
  const wzor = path.join(folder, 'wyniki', 'program', id);
  const zly = path.join(folder, 'wyniki', 'program', '20200101-000000-dead');
  fs.cpSync(wzor, zly, { recursive: true });
  fs.rmSync(path.join(zly, 'naglowek.json'), { force: true });
  fs.writeFileSync(path.join(zly, 'wynik.json'), fs.readFileSync(path.join(wzor, 'wynik.json')).subarray(0, 5000));
  await strona.goto(`${adres}/#/wynik`);
  await strona.locator('[data-nieczytelne="wyniki"]', { hasText: '20200101-000000-dead' }).waitFor();
  const wierszy = await strona.locator('#lista-wynikow tbody tr').count();
  warunek(wierszy >= 2, 'uszkodzony plik wyniku jest wymieniony z folderem i powodem, a pozostałe działają');
  await strona.locator('[data-nieczytelne="wyniki"] button', { hasText: 'Otwórz folder' }).click();
  await strona.locator('[data-nieczytelne="wyniki"] .sciezka', { hasText: 'wyniki' }).waitFor();
  warunek(true, '„Otwórz folder” podaje ścieżkę');
  await zrzut(strona, 'lista-wynikow');
  strona.cisza(true);
  await strona.goto(`${adres}/#/wynik/20200101-000000-dead/0`);
  await strona.locator('.ramka-bledu button', { hasText: 'Spróbuj ponownie' }).waitFor();
  warunek(await strona.locator('.ramka-bledu button', { hasText: 'Kopiuj szczegóły' }).isVisible(), 'uszkodzony wynik otwarty wprost: powód, ponowienie i szczegóły do skopiowania');
  strona.cisza(false);
  fs.rmSync(zly, { recursive: true });

  await strona.goto(`${adres}/#/wynik`);
  await strona.fill('#szukaj-wyniku', 'przeciecie');
  await strona.waitForFunction((n) => document.querySelectorAll('#lista-wynikow tbody tr').length < n, wierszy);
  warunek(true, 'szukanie na liście wyników działa bez polskich liter');
  await strona.fill('#szukaj-wyniku', '');
  await strona.click('#sort-srednia');
  warunek(await strona.locator('th[aria-sort="descending"]').textContent().then((t) => t.includes('Średni wynik')), 'lista wyników sortuje się po kolumnie');
  await strona.click('#sort-kiedy');
  await strona.click(`[id="ukryj-${id}"]`);
  await strona.locator('#cofnij-ukrycie').waitFor();
  warunek(await strona.locator(`[id="wynik-${id}-0"]`).count() === 0 && (await api('wyniki')).wyniki.find((w) => w.id === id).ukryty, '„Ukryj” chowa wynik bez pytania');
  await strona.click('#cofnij-ukrycie');
  await strona.locator(`[id="wynik-${id}-0"]`).waitFor();
  warunek(true, 'ukrycie da się cofnąć');
}

async function naruszonaHistoria(strona, { adres, folder }) {
  const korzen = path.join(folder, 'wyniki', 'probne');
  const plik = fs.readdirSync(korzen).filter((x) => x.endsWith('.jsonl') && !x.startsWith('wartosci')).map((x) => path.join(korzen, x))[0];
  const dobry = fs.readFileSync(plik, 'utf8');
  const linie = dobry.trimEnd().split('\n');
  fs.writeFileSync(plik, `${linie.filter((_, i) => i !== 1).join('\n')}\n`);
  try {
    strona.cisza(true);
    await strona.goto(`${adres}/#/test/${S54}`);
    await strona.reload();
    await strona.locator('#start').waitFor();
    await strona.locator('#brak-serwera:visible, #powod-startu:not(:empty)').first().waitFor();
    const tekst = `${await strona.textContent('#brak-serwera')} ${await strona.textContent('#powod-startu')}`;
    await zrzut(strona, 'naruszona-historia');
    warunek(/histori|licznik/i.test(tekst) && !/nie odpowiada/.test(tekst), 'naruszona historia prób: ekran podaje powód zamiast „program nie odpowiada”');
    await strona.click('a[data-ekran="strategie"]');
    await strona.locator('#nazwa').waitFor();
    warunek(true, 'pozostałe ekrany działają dalej');
    await strona.reload(); // the first thing the page hears from the program is an error
    await strona.locator('#nazwa').waitFor();
  } finally { fs.writeFileSync(plik, dobry); }
  await strona.locator('#brak-serwera').waitFor({ state: 'hidden', timeout: 15000 });
  strona.cisza(false);
}

async function bladStrony(strona, serwer) {
  await strona.goto(`${serwer.adres}/#/dane`);
  await strona.locator('#dane-probne').waitFor();
  const przed = bledy.length;
  strona.cisza(true);
  const doszlo = strona.waitForResponse((o) => o.url().endsWith('/api/blad-strony') && o.ok());
  await strona.evaluate(() => { setTimeout(() => { throw new Error('próbny błąd strony'); }, 0); });
  await doszlo;
  await strona.locator('#blad-strony', { hasText: 'próbny błąd strony' }).waitFor();
  await strona.locator('#blad-strony button', { hasText: 'Kopiuj szczegóły' }).click();
  warunek(/próbny błąd strony/.test(await strona.evaluate(() => navigator.clipboard.readText())), 'szczegóły błędu dają się skopiować');
  await strona.locator('#blad-strony button', { hasText: 'Spróbuj ponownie' }).click();
  await strona.locator('#blad-strony').waitFor({ state: 'hidden' });
  const dzienniki = ['dane', 'wyniki', ''].map((x) => path.join(serwer.folder, x)).flatMap((d) => (fs.existsSync(d) ? fs.readdirSync(d, { recursive: true }).filter((f) => String(f).endsWith('tester.log')).map((f) => path.join(d, String(f))) : []));
  const zapisany = `${dzienniki.map((f) => fs.readFileSync(f, 'utf8')).join('')}${serwer.dziennik}`;
  warunek(zapisany.includes('próbny błąd strony') && bledy.length === przed, 'nieprzechwycony błąd strony trafia do dziennika programu');
  strona.cisza(false);
}

async function wyglad(strona, { adres }) {
  await strona.goto(`${adres}/#/dane`);
  await strona.selectOption('#motyw', 'ciemny');
  const tlo = () => strona.evaluate(() => getComputedStyle(document.body).backgroundColor);
  const ciemne = await tlo();
  await strona.reload();
  await strona.locator('#dane-probne').waitFor();
  warunek(ciemne === await tlo() && ciemne === 'rgb(18, 21, 24)', 'wybrany ciemny wygląd zostaje po odświeżeniu');
  await strona.selectOption('#motyw', '');
  warunek(await tlo() === 'rgb(244, 245, 247)', '„jak w systemie” wraca do wyglądu systemu');
  await Promise.all([strona.waitForResponse((o) => o.url().endsWith('/api/ustawienia') && o.request().method() === 'PUT'), strona.reload()]);
  await strona.locator('#dane-probne').waitFor();
  warunek(await tlo() === 'rgb(244, 245, 247)', 'powrót do wyglądu systemu też zostaje po odświeżeniu');
  await strona.keyboard.press('Escape');
  await strona.locator('h1').click();
  await strona.keyboard.press('?');
  await strona.locator('dialog', { hasText: 'Skróty klawiszowe' }).waitFor();
  await strona.keyboard.press('Escape');
  await strona.click('#wersja');
  await strona.locator('dialog li').first().waitFor();
  await strona.keyboard.press('Escape');
  warunek(true, 'skróty i „Co nowego” otwierają się ze stopki');
}

module.exports = async ({ przegladarka, serwer, wspolny }) => {
  const strona = await nowaStrona(przegladarka);
  const wybrany = argument('--przypadek');
  const zWynikiem = [juzLiczone, ekranWyniku, zasadyPoZmianieNazwy, listaWynikow, naruszonaHistoria].map((f) => f.name);
  if (!wspolny.wynik && (!wybrany || zWynikiem.includes(wybrany))) {
    wspolny.wynik = await policz(serwer, S54);
    await policz(serwer, '6.1-donchian-w-trendzie'); // so that the lists have what to choose from
  }
  const pary = [
    [juzLiczone, wspolny.wynik], [ekranWyniku, wspolny.wynik], [godzinyWejscia], [innaWersjaWTescie], [listaWynikow, wspolny.wynik], [zapisZOpoznieniem], [bladZapisu], [zapiszJakoNowa], [cofanie], [wersje],
    [zasadyPoZmianieNazwy, wspolny.wynik], [godzinyBezWejsc], [dwieKarty], [plikiStrategii], [tabPodPanelem], [ustawieniaTestu], [przerwanyTest], [naruszonaHistoria], [bladStrony], [wyglad],
  ];
  for (const [f, ...reszta] of pary) {
    if (wybrany && wybrany !== f.name) continue;
    console.log(`-- ${f.name}`);
    try { await f(strona, serwer, ...reszta); } catch (e) {
      bledy.push(`${f.name}: ${e.stack || e.message}`);
      await zrzut(strona, `blad-${f.name}`).catch(() => {});
      strona.cisza(false);
      await strona.unrouteAll({ behavior: 'ignoreErrors' });
      // the next case starts from a clean page
      await strona.goto('about:blank');
    }
  }
  await strona.context().close();
};
