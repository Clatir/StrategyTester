'use strict';
// The account simulator: first with the answers of the real program, then with made-up ones, for the cases
// that a made-up market does not give on demand.
const path = require('node:path');
const { ZRZUTY, policz, warunek, nowaStrona, zrzut, zaklocaj, gotowe, fokusNa } = require('./wspolne.cjs');

// On two years of made-up prices the first one trades often enough to be judged, the second one half of that, the third one hardly ever.
const [SPORO, MALO, KILKA] = ['6.1-donchian-w-trendzie', '8.7-rsi2-w-trendzie', '5.4-przeciecie-srednich'];
const KOMUNIKAT_LIMITU = 'Wpisz liczbę od 0,1 do 100.';
const zdanie = (strona, tekst) => strona.locator('#konto-zdanie', { hasText: tekst }).waitFor();
const policzone = (strona) => strona.locator('#konto-tabela:not([aria-busy]) table').waitFor();
const tekstZdania = async (strona) => (await strona.textContent('#konto-zdanie')).replaceAll('\u00a0', ' ');
const komorki = (strona, wiersz = '.twoje') => strona.locator(`#konto-tabela tbody ${wiersz} > *`).evaluateAll((x) => x.map((y) => y.innerText.replace(/\s+/g, ' ').trim()));
const naglowki = (strona) => strona.locator('#konto-tabela thead th').allTextContents();
const liniaZasad = (strona) => strona.textContent('#konto-zasady');

async function prawdziwy(strona, serwer, wynik, malo, kilka) {
  const { adres, api } = serwer;
  const proby = (await api('stan')).proby;
  let pytan = 0;
  strona.on('request', (z) => { if (z.url().endsWith('/konto')) pytan++; });
  await strona.goto(`${adres}/#${wynik}`);
  await strona.click('.skoki button:text-is("Konto")');
  await policzone(strona);
  warunek(pytan === 1 && await fokusNa(strona) === 'konto', 'symulator liczy sam, raz, bez kliknięcia w sekcji');
  await zdanie(strona, 'Przy ryzyku 1%');
  let ja = await komorki(strona);
  warunek(/^1% Twoje/.test(ja[0]) && await strona.locator('#konto-tabela tbody tr').count() === 4, 'są cztery wartości ryzyka, a 1% ma dopisek „Twoje”');
  warunek(/ na 100 (od|w całym) /.test(ja[1]) && / na 100$/.test(ja[2]) && (await naglowki(strona))[2] === 'Bez przewagi', 'obok szansy stoi zakres i szansa bez przewagi');
  warunek(await strona.inputValue('#ryzyko') === '' && (await api('ustawienia')).ryzyko_procent === undefined, 'ryzyko 1% jest tylko podpowiedzią, dopóki nikt go nie zmieni');
  await zrzut(strona, 'konto-prawdziwy');

  await strona.fill('#konto-ryzyko', '1,5');
  await zdanie(strona, 'Przy ryzyku 1,5%');
  await policzone(strona);
  ja = await komorki(strona);
  warunek(/^1,5% Twoje/.test(ja[0]) && await strona.locator('#konto-tabela tbody tr').count() === 5, 'zmiana ryzyka zmienia zdanie i wiersz „Twoje”');
  warunek(await strona.inputValue('#ryzyko') === '1,5' && /^Przy ryzyku 1,5% konta/.test(await strona.textContent('#na-procenty')), 'zmiana ryzyka zmienia też pole „Przelicz na konto”');
  await strona.fill('#ryzyko', '2');
  await zdanie(strona, 'Przy ryzyku 2%');
  warunek(await strona.inputValue('#konto-ryzyko') === '2', 'górne pole zmienia ryzyko w symulatorze');
  await strona.fill('#ryzyko', '');
  warunek(await strona.inputValue('#konto-ryzyko') === '2', 'puste górne pole nie czyści symulatora');
  await strona.fill('#konto-ryzyko', '0,5');
  await zdanie(strona, 'Przy ryzyku 0,5%');

  warunek(await liniaZasad(strona) === 'Cel 10%, limit dzienny 5%, limit całkowity 10% od kapitału początkowego, co najmniej 4 dni handlu, bez terminu.', 'pierwszy zestaw jest wypisany jednym zdaniem');
  await strona.selectOption('#konto-zestaw', 'jeden-podaza');
  warunek(await liniaZasad(strona) === 'Cel 10%, limit dzienny 3%, limit całkowity 10% od najwyższego salda z końca dnia, bez wymaganej liczby dni handlu, bez terminu.', 'wybór zestawu zmienia zdanie z zasadami');
  await strona.selectOption('#konto-zestaw', 'jeden-ciasny');
  warunek(await strona.inputValue('#konto-doba') === 'nowy_jork' && await strona.inputValue('#konto-calkowity') === '6', 'zestaw ustawia też początek doby');
  await strona.focus('#konto-zmien summary');
  await strona.keyboard.press('Enter');
  await strona.keyboard.press('Tab');
  warunek(await fokusNa(strona) === 'konto-cel', '„Zmień zasady” otwiera się z klawiatury, a następny jest cel');
  await strona.keyboard.press('Control+a');
  await strona.keyboard.type('8');
  warunek(await strona.inputValue('#konto-zestaw') === 'wlasne', 'zmiana pola przestawia zestaw na „Własne”');
  await strona.fill('#konto-termin', '30');
  await strona.fill('#konto-dzienny', '');
  await strona.locator('#konto-tabela th', { hasText: 'Bez rozstrzygnięcia w 30 dni' }).waitFor();
  await strona.waitForFunction(() => !document.querySelector('#konto-tabela thead').textContent.includes('limit dzienny'));
  warunek(/^Cel 8%, bez limitu dziennego, .* termin 30 dni\.$/.test(await liniaZasad(strona)), 'puste pola znaczą: bez limitu dziennego, a z terminem kolumna mówi, w ile dni');
  await policzone(strona);
  await strona.selectOption('#konto-zestaw', 'dwa-1');
  warunek(await strona.inputValue('#konto-cel') === '10', 'gotowy zestaw wraca do swoich liczb');
  await strona.selectOption('#konto-zestaw', 'wlasne');
  warunek(await strona.inputValue('#konto-cel') === '8' && await strona.inputValue('#konto-dzienny') === '', 'własne liczby zostają po obejrzeniu gotowego zestawu');

  const wlasne = async () => JSON.stringify(await strona.evaluate(() => ['zestaw', 'ryzyko', 'cel', 'dzienny', 'calkowity', 'podaza', 'dni_handlu', 'termin', 'doba'].map((k) => document.getElementById(`konto-${k}`).value)));
  const przed = await wlasne();
  await strona.reload();
  await gotowe(strona);
  await strona.locator('#konto').scrollIntoViewIfNeeded();
  await policzone(strona);
  warunek(await wlasne() === przed, 'ustawienia zostają po odświeżeniu strony');

  // the text stays where it was typed, so after a reload the closed part has to open by itself
  await strona.click('#konto-zmien summary');
  await strona.fill('#konto-calkowity', 'dziesięć');
  await strona.locator('#konto-calkowity-blad', { hasText: KOMUNIKAT_LIMITU }).waitFor();
  warunek(await strona.locator('#konto-tabela table').count() === 0 && await strona.getAttribute('#konto-calkowity', 'aria-describedby') === 'konto-calkowity-blad', 'zły limit: powód przy polu, a tabela znika');
  warunek(await strona.textContent('#ogloszenia') === KOMUNIKAT_LIMITU, 'czytnik ekranu słyszy powód');
  await zrzut(strona, 'konto-blad-pola');
  await strona.reload();
  await gotowe(strona);
  await strona.locator('#konto').scrollIntoViewIfNeeded();
  await strona.locator('#konto-calkowity-blad').waitFor();
  warunek(await strona.locator('#konto-zmien').evaluate((x) => x.open), 'zwinięte zasady otwierają się, gdy błąd jest w środku');
  await strona.fill('#konto-calkowity', '6');
  await policzone(strona);
  warunek(await strona.locator('#konto .blad-pola').count() === 0, 'po poprawce powód znika, a tabela wraca');
  await strona.fill('#konto-ryzyko', '11');
  await strona.locator('#konto-ryzyko-blad', { hasText: 'nie większą niż 10' }).waitFor();
  warunek(await strona.inputValue('#ryzyko') === '0,5', 'złe ryzyko nie przechodzi do górnego pola');
  await strona.fill('#konto-ryzyko', '0,5');
  await policzone(strona);

  // other results: the same settings, and fewer trades than the program is ready to judge
  await strona.goto(`${adres}/#${malo}`);
  await strona.click('.skoki button:text-is("Konto")');
  await zdanie(strona, /^\d\d transakcj[ei] to za mało, żeby mówić o szansach/);
  await policzone(strona);
  warunek(await wlasne() === przed, 'ustawienia są te same przy innym wyniku');
  warunek((await naglowki(strona)).every((x) => x !== 'Bez przewagi' && x !== 'Dojdzie do celu'), 'przy małej liczbie transakcji tabela nie podaje szansy strategii');
  await strona.goto(`${adres}/#${kilka}`);
  await strona.click('.skoki button:text-is("Konto")');
  await zdanie(strona, /^Symulacja potrzebuje co najmniej 30 transakcji, a ten wynik ma [12]?\d\.$/);
  warunek(await strona.locator('#konto-tabela table').count() === 0 && !await strona.locator('#konto-zestaw').isVisible(), 'przy kilkunastu transakcjach nie ma pól ani tabeli');
  warunek((await api('stan')).proby === proby, 'symulator nie zmienia licznika prób');
}

const szanse = (cel, dzienny, calkowity, nic, dni) => ({ cel, dzienny, calkowity, nic, dni });
const wiersz = (ryzyko, test, zero, zakres, reszta) => ({ ryzyko, twoje: ryzyko === 1, mniej_dokladne: false, test, dol: zakres?.[0] ?? null, gora: zakres?.[1] ?? null, zero, ...reszta });
const WIERSZE = [
  wiersz(0.25, szanse(0.301, 0, 0.004, 0.695, [201, 380, 611]), szanse(0.12, 0, 0.13, 0.75, [260, 420, 640]), [0.02, 0.88]),
  wiersz(0.5, szanse(0.52, 0, 0.16, 0.32, [90, 171, 300]), szanse(0.35, 0, 0.36, 0.29, [110, 190, 330]), [0.18, 0.86]),
  wiersz(1, szanse(0.58, 0.02, 0.36, 0.04, [40, 74, 131]), szanse(0.44, 0.02, 0.49, 0.05, [41, 80, 140]), [0.31, 0.79]),
  wiersz(2, szanse(0.55, 0.17, 0.28, 0, [12, 23, 44]), szanse(0.45, 0.2, 0.35, 0, [12, 24, 45]), [0.4, 0.68], { mniej_dokladne: true }),
];
const ODPOWIEDZ = { tryb: 'przewaga', n: 412, srednia: 0.12, naraz: 3, seria: 4, podejsc: 4000, dni_najdalej: 728, wiersze: WIERSZE };
const bezTestu = WIERSZE.map((w) => ({ ...w, test: null, dol: null, gora: null }));
const zMoim = (moj) => ({ ...ODPOWIEDZ, wiersze: WIERSZE.map((w) => (w.twoje ? { ...w, ...moj } : w)) });

const TRYBY = [
  ['szczescie', { ...ODPOWIEDZ, tryb: 'szczescie' }, 'Test nie wykazał przewagi, więc o przejściu decyduje tu głównie szczęście. Przy ryzyku 1% gra ze średnim wynikiem 0 R dochodzi do celu w 44 na 100 podejść, a ta strategia w 58, jeśli jej średni wynik z testu się utrzyma.'],
  ['sejf', { ...ODPOWIEDZ, tryb: 'sejf' }, 'Sejf nie potwierdził przewagi z testu, więc na nią nie licz. Przy ryzyku 1% gra ze średnim wynikiem 0 R dochodzi do celu w 44 na 100 podejść. Tylko gdyby wrócił wynik z testu, byłoby to 58.'],
  ['strata', { ...zMoim({ test: szanse(0.27, 0.03, 0.66, 0.04, [40, 74, 131]) }), tryb: 'strata' }, 'Ta strategia w teście traciła. Przy ryzyku 1% dochodzi do celu w 27 na 100 podejść, a gra ze średnim wynikiem 0 R w 44.'],
  ['malo', { ...ODPOWIEDZ, tryb: 'malo', n: 64, wiersze: bezTestu }, '64 transakcje to za mało, żeby mówić o szansach tej strategii. Tabela pokazuje, ile daje samo szczęście przy jej tempie gry i średnim wyniku 0 R. Przy ryzyku 1% do celu dochodzi 44 na 100 podejść.'],
  ['przewaga', ODPOWIEDZ, 'Przy ryzyku 1% do celu dochodzi 58 na 100 podejść, jeśli przewaga jest taka jak w teście. Przy dolnej granicy przedziału 95% dochodzi 31, przy górnej 79, a bez żadnej przewagi 44.'],
  ['brak', { ...ODPOWIEDZ, tryb: 'brak', n: 12, naraz: 1, wiersze: [] }, 'Symulacja potrzebuje co najmniej 30 transakcji, a ten wynik ma 12.'],
  ['brak', { ...ODPOWIEDZ, tryb: 'brak', n: 0, srednia: null, naraz: 0, wiersze: [] }, 'Symulacja potrzebuje co najmniej 30 transakcji, a ten wynik nie ma żadnej.'],
];

async function podstawiony(strona, { adres }, wynik) {
  const koncowka = `/api${wynik.replace('/wynik/', '/wyniki/')}/konto`;
  let odpowiedz = ODPOWIEDZ;
  let odpowiadaj = (droga) => droga.fulfill({ json: odpowiedz });
  const koniec = await zaklocaj(strona, 'POST', koncowka, (droga) => odpowiadaj(droga), Infinity);
  const odNowa = async () => {
    await strona.reload();
    await gotowe(strona);
    await strona.locator('#konto').waitFor(); // on a busy computer a reloaded page may not have begun to draw yet
    await strona.evaluate(() => document.getElementById('konto').scrollIntoView());
  };
  await strona.goto(`${adres}/#${wynik}`);
  await strona.locator('#konto-zestaw').waitFor();
  await strona.selectOption('#konto-zestaw', 'dwa-1');
  await strona.fill('#konto-ryzyko', '1');
  let teksty = '';
  for (const [tryb, o, tekst] of TRYBY) {
    odpowiedz = o;
    await odNowa();
    await zdanie(strona, tekst);
    warunek(await tekstZdania(strona) === tekst, `zdanie w trybie „${tryb}”, ${o.n} transakcji`);
    teksty += await strona.textContent('#konto');
    await zrzut(strona, `konto-${tryb}${o.n || ''}`);
  }
  warunek(!/pewn[aey]|zyskown|gwaran|FTMO|FundedNext/i.test(teksty), 'nigdzie nie ma słów „pewna” i „zyskowna” ani nazw firm');
  warunek(/„mniej dokładne”.*czasem o 20 na 100\. W tym wyniku bywało otwartych do 3 pozycji naraz\./.test(teksty), 'pod tabelą jest wyjaśnienie dopisku „mniej dokładne”');

  odpowiedz = ODPOWIEDZ;
  await odNowa();
  await policzone(strona);
  warunek((await komorki(strona)).join('|') === '1% Twoje|58 na 100 od 31 do 79|44 na 100|2|36|4|2,4 mies. od 1,3 do 4,3', 'wiersz „Twoje”: szansa z zakresem, bez przewagi, limity i czas w miesiącach');
  warunek((await komorki(strona, 'tr:last-child')).join('|') === '2% mniej dokładne|55 na 100 od 40 do 68|45 na 100|17|28|mniej niż 1|23 dni od 12 do 44', 'krótki czas jest w dniach, a słabsze przybliżenie ma dopisek');
  odpowiedz = zMoim({ test: szanse(0.997, 0, 0.003, 0, [40, 74, 131]), dol: 1, gora: 0.9, zero: szanse(0.004, 0, 0.99, 0.006, null) });
  await odNowa();
  await zdanie(strona, 'dochodzi ponad 99 na 100 podejść');
  warunek((await komorki(strona)).slice(0, 6).join('|') === '1% Twoje|ponad 99 na 100 od 90 do ponad 99|mniej niż 1 na 100|mniej niż 1|mniej niż 1|mniej niż 1', 'nigdy 0 ani 100, a zakres idzie od mniejszej');
  odpowiedz = zMoim({ test: szanse(0.001, 0.4, 0.4, 0.199, null), dol: 0, gora: 0.002 });
  await odNowa();
  await zdanie(strona, 'dochodzi mniej niż 1 na 100 podejść');
  const ja = await komorki(strona);
  warunek(ja[1] === 'mniej niż 1 na 100 w całym zakresie' && ja[6] === '–', 'gdy nikt nie doszedł do celu, nie ma czasu');

  await bladProgramu();
  await spozniona();
  await szerokosci();
  await koniec();

  async function bladProgramu() {
    strona.cisza(true);
    odpowiadaj = (droga) => droga.fulfill({ status: 500, json: { blad: 'Dysk jest pełny.', pole: null } });
    await odNowa();
    await strona.locator('#konto .ramka-bledu', { hasText: 'Dysk jest pełny.' }).waitFor();
    warunek(await strona.textContent('#konto-zdanie') === '', 'przy błędzie programu nie zostaje stare zdanie');
    odpowiadaj = (droga) => droga.fulfill({ json: ODPOWIEDZ });
    await strona.locator('#konto .ramka-bledu button', { hasText: 'Spróbuj ponownie' }).click();
    await policzone(strona);
    warunek(await strona.locator('#konto .ramka-bledu').count() === 0 && await fokusNa(strona) === 'konto', '„Spróbuj ponownie” liczy jeszcze raz, a fokus zostaje w sekcji');
    strona.cisza(false);
  }

  async function spozniona() {
    let pusc;
    const czekam = new Promise((t) => { pusc = t; });
    const twoje = (ryzyko) => ({ ...ODPOWIEDZ, wiersze: [{ ...WIERSZE[2], ryzyko }] });
    odpowiadaj = async (droga) => {
      const { ryzyko } = droga.request().postDataJSON();
      if (ryzyko === 0.7) await czekam;
      await droga.fulfill({ json: twoje(ryzyko) });
    };
    const spozniona_ = strona.waitForResponse((o) => o.url().endsWith('/konto') && o.request().postDataJSON().ryzyko === 0.7);
    await strona.fill('#konto-ryzyko', '0,7');
    await strona.locator('#konto-zdanie:text-is("Liczę…")').waitFor();
    warunek(await strona.getAttribute('#konto-tabela', 'aria-busy') === 'true' && await strona.locator('#konto-tabela table').count() === 1, 'w czasie liczenia stara tabela zostaje przygaszona');
    await zrzut(strona, 'konto-liczy');
    await strona.fill('#konto-ryzyko', '0,8');
    await zdanie(strona, 'Przy ryzyku 0,8%');
    pusc();
    await (await spozniona_).finished();
    await strona.evaluate(() => new Promise((t) => { setTimeout(t, 100); }));
    warunek(/^Przy ryzyku 0,8%/.test(await strona.textContent('#konto-zdanie')), 'spóźniona odpowiedź na starsze pytanie jest pomijana');

    // the screen is left while the program is still counting; an error of the page would fail the pass
    let doszla;
    const wyszla = new Promise((t) => { doszla = t; });
    odpowiadaj = async (droga) => { doszla(); await new Promise((t) => { setTimeout(t, 300); }); await droga.fulfill({ json: ODPOWIEDZ }); };
    await strona.fill('#konto-ryzyko', '0,9');
    await wyszla;
    await strona.click('a[data-ekran="dane"]');
    await strona.locator('#dane-probne').waitFor();
    await strona.waitForTimeout(500);
    warunek(await strona.locator('.ramka-bledu').count() === 0, 'odpowiedź po wyjściu z ekranu niczego nie psuje');
    odpowiadaj = (droga) => droga.fulfill({ json: ODPOWIEDZ });
    await strona.goto(`${adres}/#${wynik}`);
    await strona.fill('#konto-ryzyko', '1');
  }

  async function szerokosci() {
    await strona.click('#konto-zmien summary');
    await strona.click('#konto-jak summary');
    // high enough for the whole section, so that the bar at the top does not lie over it in the picture
    for (const [nazwa, width, height, colorScheme] of [['1366', 1366, 1200, 'light'], ['1366-ciemny', 1366, 1200, 'dark'], ['800', 800, 900, 'light'], ['390', 390, 844, 'light'], ['390-ciemny', 390, 844, 'dark']]) {
      await strona.setViewportSize({ width, height });
      await strona.emulateMedia({ colorScheme });
      await policzone(strona);
      const [s, k] = await strona.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
      warunek(s <= k, `symulator bez poziomego paska strony: ${nazwa} (${s} z ${k})`);
      const razem = await strona.locator('#konto-tabela').evaluate((t) => { const [a, b] = [t, t.querySelector('thead th:nth-child(3)')].map((x) => x.getBoundingClientRect()); return b.right <= a.right + 1; });
      warunek(razem, `szansę strategii i szansę bez przewagi widać razem bez przewijania tabeli: ${nazwa}`);
      await strona.locator('#konto').screenshot({ path: path.join(ZRZUTY, `konto-sekcja-${nazwa}.png`) });
    }
    await strona.setViewportSize({ width: 1366, height: 768 });
    await strona.emulateMedia({ colorScheme: 'light' });
  }
}

/** The note about older rules goes by what can change a number, not by every change of the program. */
async function wersjaZasad(strona, { adres, api }, wynik) {
  const { metoda, kod } = await api(wynik.replace('/wynik/', 'wyniki/').replace(/\/\d+$/, ''));
  for (const [stan, widac, co] of [
    [{ metoda, kod: 'inny' }, false, 'nowszy program z tymi samymi zasadami liczenia nie nazywa wyniku starym'],
    [{ metoda: 'inna', kod }, true, 'zmiana zasad liczenia jest przy wyniku'],
    [{ metoda: undefined, kod: 'inny' }, true, 'program, który nie podaje metody, porównuje cały kod'],
  ]) {
    const koniec = await zaklocaj(strona, 'GET', '/api/stan', async (droga) => { await droga.fulfill({ json: { ...await (await droga.fetch()).json(), ...stan } }); }, Infinity);
    await strona.goto('about:blank');
    await strona.goto(`${adres}/#${wynik}`);
    await strona.locator('#wersja-zasad', { hasText: stan.kod }).waitFor();
    await gotowe(strona);
    warunek(await strona.locator('#stare-zasady').count() === Number(widac), co);
    await koniec();
  }
}

module.exports = async ({ przegladarka, serwer }) => {
  const strona = await nowaStrona(przegladarka);
  const wynik = await policz(serwer, SPORO);
  await prawdziwy(strona, serwer, wynik, await policz(serwer, MALO), await policz(serwer, KILKA));
  await podstawiony(strona, serwer, wynik);
  await wersjaZasad(strona, serwer, wynik);
  await strona.context().close();
};
