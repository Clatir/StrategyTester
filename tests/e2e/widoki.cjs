'use strict';
// Every screen in the windows people really have, light and dark, plus the contrast of the colours used.
const path = require('node:path');
const { isDeepStrictEqual } = require('node:util');
const { ZRZUTY, policz, warunek, nowaStrona, zrzut, zaklocaj, spoznij, fokusNa } = require('./wspolne.cjs');
const automat = require('./automat.cjs');

const WIDOKI = [
  ['1084x681', 1084, 681, 'light'], ['1366x768', 1366, 768, 'light'], ['1366x768-ciemny', 1366, 768, 'dark'], ['1440x900', 1440, 900, 'light'],
  ['1440x900-ciemny', 1440, 900, 'dark'], ['1024x768', 1024, 768, 'light'], ['800', 800, 900, 'light'], ['800-ciemny', 800, 900, 'dark'],
  ['390', 390, 844, 'light'],
];
const NA_TLACH = ['--panel', '--tlo', '--zaznaczenie'];
const TEKSTY = ['--tekst', '--cichy', '--akcent', '--blad'];
const LINIE = ['--seria1', '--seria2', '--seria3', '--linia-mocna'];

const jasnosc = ([r, g, b]) => {
  const l = [r, g, b].map((x) => { const c = x / 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2];
};
const kontrast = (a, b) => { const [x, y] = [jasnosc(a), jasnosc(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

async function kolory(strona) {
  return strona.evaluate((nazwy) => {
    const x = document.createElement('span');
    document.body.append(x);
    const w = Object.fromEntries(nazwy.map((n) => { x.style.color = `var(${n})`; return [n, getComputedStyle(x).color.match(/\d+/g).slice(0, 3).map(Number)]; }));
    x.remove();
    return w;
  }, [...NA_TLACH, ...TEKSTY, ...LINIE, '--uwaga-tlo', '--uwaga-tekst', '--na-akcencie']);
}

/** Twelve strategies made of one counted result: families that go together, one opposite, one that hardly trades. */
async function dwanascie(api, id) {
  const w = await api(`wyniki/${id}/plik`);
  const nazwy = (await api('strategie')).map((s) => s.definicja.nazwa).sort((a, b) => b.length - a.length);
  const [trend, , rsi] = w.strategie;
  let x = 7;
  const los = () => { x = (x * 48271) % 2147483647; return x / 2147483647 - 0.5; };
  const podobna = (s, szum) => ({ ...s, transakcje: s.transakcje.map((t) => ({ ...t, r: t.r + szum * los() })) });
  const inna = (s) => { const r = s.transakcje.map((t) => [los(), t.r]).sort((a, b) => a[0] - b[0]); return { ...s, transakcje: s.transakcje.map((t, i) => ({ ...t, r: r[i][1] })) }; };
  const strategie = [
    ...[0, 2, 4, 6].map((szum) => podobna(trend, szum)), ...[1, 3].map((szum) => podobna(rsi, szum)), ...Array.from({ length: 4 }, () => inna(trend)),
    { ...trend, transakcje: trend.transakcje.map((t) => ({ ...t, kier: -t.kier, r: -t.r })) }, { ...trend, transakcje: trend.transakcje.slice(0, 12) },
  ].map((s, i) => ({ ...s, n: s.transakcje.length, nazwa: nazwy[i], definicja: { ...s.definicja, nazwa: nazwy[i] } }));
  const powtorka = await api('wyniki/plik', { ...w, kiedy: w.kiedy - 86400, strategie: [trend] });
  return { id: (await api('wyniki/plik', { ...w, strategie })).id, nazwy: nazwy.slice(0, 12), powtorka: powtorka.id };
}

/** Which of the compared strategies earn and lose together. */
async function podobienstwo(strona, { adres, api }) {
  const donchian = (await api('strategie')).find((s) => s.id === '6.1-donchian-w-trendzie').definicja;
  const id = (await policz({ api }, donchian, { ...donchian, nazwa: 'Donchian, kanał o jedną świecę dłuższy', sygnal: { ...donchian.sygnal, ustawienia: { kanal: 56 } } }, '8.7-rsi2-w-trendzie')).split('/')[2];
  const duzy = await dwanascie(api, id);
  const proby = (await api('stan')).proby;
  const [sekcja, zdanie, wiersze] = ['#podobienstwo', '#podobienstwo-zdanie', '#tabela-podobienstwa tbody tr:visible'].map((x) => strona.locator(x));
  const gotowa = () => strona.locator('#podobienstwo-tresc:not([aria-busy]) table').waitFor();
  const zaznacz = async (wynik, nr) => { await strona.locator(`[id="por-${wynik}/${nr}"]`).check(); };
  const odpowiedzi = [];
  strona.on('response', (o) => { if (o.url().endsWith('/podobienstwo')) odpowiedzi.push(o); });

  await strona.goto(`${adres}/#/porownanie`);
  await zaznacz(id, 0);
  await strona.locator('#tabela-porownania').waitFor();
  warunek(!await sekcja.isVisible() && !odpowiedzi.length, 'przy jednej strategii nie ma sekcji o podobieństwie');
  await zaznacz(id, 1);
  await gotowa();
  warunek(await zdanie.textContent() === 'Te 2 strategie to prawie to samo.' && await wiersze.count() === 1, 'dwie prawie takie same strategie są tak nazwane');
  warunek(await wiersze.locator('.maly').count() === 0, 'różne nazwy nie mają daty');
  await strona.uncheck(`[id="por-${id}/1"]`);
  await zaznacz(duzy.powtorka, 0);
  await wiersze.locator('.maly').first().waitFor();
  const daty = await wiersze.locator('.maly').allTextContents();
  warunek(daty.length === 2 && daty[0] !== daty[1], `ta sama strategia z dwóch testów ma przy nazwie datę (${daty.join('; ')})`);
  await strona.uncheck(`[id="por-${duzy.powtorka}/0"]`);
  for (const nr of [1, 2]) await zaznacz(id, nr);
  await zdanie.filter({ hasText: /^Te 3 strategie zachowują się jak ok\. (1,\d niezależnej strategii|2 niezależne strategie)\.$/ }).waitFor();
  await gotowa();
  const trzecia = await strona.locator('#tabela-porownania tbody tr a').nth(2).textContent();
  warunek(isDeepStrictEqual(await sekcja.locator('p.maly:not(.cichy, #razem *)').allTextContents(), [`Różni się od wszystkich pozostałych: „${trzecia}”.`]), `pod zdaniem jest nazwa strategii innej niż dwie podobne (${trzecia})`);
  const slowa = await wiersze.evaluateAll((x) => x.map((y) => y.cells[2].innerText.replace(/\s+/g, ' ')));
  warunek(/^prawie to samo (0,[789]\d|1,00)$/.test(slowa[0]) && slowa.length === 3, `najbardziej podobna para jest pierwsza, ze słowem i liczbą (${slowa.join('; ')})`);
  const razem = sekcja.locator('#razem');
  const razemZdanie = async () => (await razem.locator('#razem-zdanie').textContent()).replace(/\s/g, ' ');
  const { razem: zestaw } = await odpowiedzi.at(-1).json();
  const jeden = (x) => (Math.round(x * 10) / 10).toFixed(1).replace('.', ',');
  const doslownie = `Na jednym koncie, każda za 1/3 ryzyka, miałyby największe obsunięcie ${jeden(zestaw.razem.obsuniecie)} R. Pojedyncza z nich za całe ryzyko miała w tym okresie średnio ${jeden(zestaw.osobno.obsuniecie)} R, a najspokojniejsza ${jeden(zestaw.osobno.najplytsze)} R.`;
  warunek(await razemZdanie() === doslownie && zestaw.razem.obsuniecie < zestaw.osobno.obsuniecie, `zestaw trzech strategii na jednym koncie: ${doslownie}`);
  warunek(await razem.locator('dt').count() === 4 && await razem.locator('.wykres svg').count() === 1 && !/undefined|NaN|null/.test(await razem.textContent()), 'pod zdaniem są cztery liczby i krzywa');
  const ile = odpowiedzi.length;
  await strona.uncheck(`[id="wykres-${id}/0"]`);
  await strona.check(`[id="wykres-${id}/0"]`);
  warunek(odpowiedzi.length === ile, 'wybór linii na wykresie nie liczy podobieństwa od nowa');
  await zrzut(strona, 'podobienstwo-3', true);

  const nazwyTrzech = await strona.locator('#tabela-porownania tbody tr a').allTextContents();
  const cudzy = nazwyTrzech.map((x) => `„${x}”`);
  for (const [opis, zmiana, wzor] of [
    ['obsunięcie jak pojedynczej', (x) => { x.razem.obsuniecie = x.osobno.obsuniecie; x.naraz.ile = 1; x.takie_same.ile = 1; }, /^Na jednym koncie, .* średnio \d+,\d R, więc granie razem nic tu nie zmniejszyło\.$/],
    ['bez transakcji', () => ({ powod: 'puste', puste: [1] }), `Nie da się policzyć zestawu, bo we wspólnym okresie testu bez żadnej transakcji jest ${cudzy[1]}. Odznacz ją, a program policzy pozostałe.`],
    ['za krótko', () => ({ powod: 'krotko', tygodni: 22, min_tygodni: 30, zawezaja: [2] }), `Nie da się policzyć zestawu, bo wspólny okres testu ma 22 tygodnie, a potrzeba co najmniej 30. Zawęża go ${cudzy[2]}. Odznacz ją, a wspólny okres się wydłuży.`],
    ['równie krótkie', () => ({ powod: 'krotko', tygodni: 1, min_tygodni: 30, zawezaja: [] }), 'Nie da się policzyć zestawu, bo wspólny okres testu ma 1 tydzień, a potrzeba co najmniej 30.'],
    ['bez wspólnego okresu', () => ({ powod: 'okres', zawezaja: [0, 2] }), `Nie da się policzyć zestawu, bo te strategie nie mają wspólnego okresu testu. Zawężają go ${cudzy[0]}, ${cudzy[2]}.`],
  ]) {
    await strona.uncheck(`[id="por-${id}/2"]`);
    await razem.locator('#razem-zdanie', { hasText: 'każda za połowę ryzyka' }).waitFor();
    await zaklocaj(strona, 'POST', '/api/wyniki/podobienstwo', async (droga) => {
      const odpowiedz = await droga.fetch();
      const json = await odpowiedz.json();
      json.razem = zmiana(json.razem) || json.razem;
      await droga.fulfill({ response: odpowiedz, json });
    });
    await zaznacz(id, 2);
    await zdanie.filter({ hasText: 'Te 3 strategie' }).waitFor();
    await gotowa();
    const jest = await razemZdanie();
    warunek(typeof wzor === 'string' ? jest === wzor : wzor.test(jest), `zestaw, ${opis}: ${jest}`);
    warunek(!/undefined|NaN|null/.test(await razem.textContent()), `zestaw, ${opis}: bez pustych wartości`);
  }

  strona.cisza(true);
  await zaklocaj(strona, 'POST', '/api/wyniki/podobienstwo', (droga) => droga.fulfill({ status: 500, json: { blad: 'Dysk jest pełny.', pole: null } }));
  await strona.uncheck(`[id="por-${id}/2"]`);
  await sekcja.locator('.ramka-bledu', { hasText: 'Dysk jest pełny.' }).waitFor();
  warunek(await zdanie.textContent() === '' && await strona.locator('#tabela-porownania tbody tr').count() === 2, 'błąd liczenia podobieństwa nie zabiera tabeli porównania ani nie zostawia starego zdania');
  await zrzut(strona, 'podobienstwo-blad', true);
  await sekcja.getByRole('button', { name: 'Spróbuj ponownie' }).click();
  await gotowa();
  warunek(await fokusNa(strona) === 'podobienstwo-tytul' && await sekcja.locator('.ramka-bledu').count() === 0, '„Spróbuj ponownie” liczy jeszcze raz, a fokus zostaje w sekcji');
  strona.cisza(false);

  const koniec = await zaklocaj(strona, 'POST', '/api/wyniki/podobienstwo', spoznij(1500));
  await zaznacz(id, 2);
  await zdanie.filter({ hasText: 'Liczę…' }).waitFor();
  warunek(await strona.getAttribute('#podobienstwo-tresc', 'aria-busy') === 'true', 'w czasie liczenia stara tabela jest przygaszona, a zdanie mówi „Liczę…”');
  const spozniona = strona.waitForResponse((o) => o.url().endsWith('/podobienstwo') && o.request().postDataJSON().strategie.length === 3);
  await strona.uncheck(`[id="por-${id}/1"]`);
  await zdanie.filter({ hasText: /^Te 2 strategie są / }).waitFor();
  await (await spozniona).finished();
  await strona.evaluate(() => new Promise((t) => { setTimeout(t, 100); }));
  warunek(await wiersze.count() === 1, 'spóźniona odpowiedź na starszy wybór jest pomijana');
  await koniec();

  await strona.click('#odznacz-wszystkie');
  warunek(!await sekcja.isVisible(), 'bez zaznaczonych strategii sekcja znika');
  for (let nr = 0; nr < 12; nr++) await zaznacz(duzy.id, nr);
  await zdanie.filter({ hasText: /^11 z 12 strategii zachowuje się jak ok\. (\d niezależn(e strategie|ych strategii)|\d,\d niezależnej strategii)\.$/ }).waitFor();
  await gotowa();
  const dopiski = await sekcja.locator('p.maly:not(.cichy, #razem *)').allTextContents();
  warunek(isDeepStrictEqual(dopiski.slice(-2), ['Są wśród nich pary odwrotne: lepsze tygodnie jednej częściej wypadają w gorszych tygodniach drugiej.', `Pozostała ma z nimi za mało wspólnych danych: „${duzy.nazwy[11]}”.`]), 'pod zdaniem jest strategia bez liczby i uwaga o parach odwrotnych');
  warunek(await wiersze.count() === 10, 'z 66 par widać na początku 10');
  await strona.focus('#wszystkie-pary');
  await strona.keyboard.press('Enter');
  warunek(await wiersze.count() === 66 && await strona.evaluate(() => document.activeElement.closest('tr').rowIndex) === 11, 'pozostałe pary otwierają się z klawiatury, a czytanie idzie od pierwszej nowej');
  const jak = await wiersze.evaluateAll((x) => x.map((y) => y.dataset.jak));
  const kolej = ['prawie', 'podobne', 'rozne', 'odwrotne', 'brak'];
  warunek(isDeepStrictEqual(jak, [...jak].sort((a, b) => kolej.indexOf(a) - kolej.indexOf(b))) && kolej.every((x) => jak.includes(x)), 'pary idą od najbardziej podobnych do odwrotnych, a te bez liczby są na końcu');
  await zrzut(strona, 'podobienstwo-wszystkie', true);
  await strona.focus('#wszystkie-pary');
  await strona.keyboard.press('Enter');
  warunek(await wiersze.count() === 10 && await fokusNa(strona) === 'wszystkie-pary', 'ten sam przycisk zostawia znowu 10 par');
  await sekcja.locator('summary').click();
  warunek(!/pewn[aey]|zyskown|gwaran/i.test(await sekcja.textContent()), 'sekcja niczego nie obiecuje');
  warunek((await api('stan')).proby === proby, 'podobieństwo nie zmienia licznika prób');
  for (const [widok, width, height, schemat] of [...WIDOKI, ['1024x768-ciemny', 1024, 768, 'dark']]) {
    await strona.setViewportSize({ width, height });
    await strona.emulateMedia({ colorScheme: schemat });
    const [s, k] = await strona.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
    const [ts, tk] = await strona.locator('#tabela-podobienstwa').evaluate((t) => [t.parentElement.scrollWidth, t.parentElement.clientWidth]);
    warunek(s <= k && (ts <= tk || width < 1024), `12 strategii w sekcji o podobieństwie bez przewijania: ${widok} (${s} z ${k}, tabela ${ts} z ${tk})`);
    await sekcja.screenshot({ path: path.join(ZRZUTY, `podobienstwo-12-${widok}.png`) });
  }

  await strona.click('#odznacz-wszystkie');
  await zaznacz(duzy.id, 0);
  await zaznacz(duzy.id, 11);
  await zdanie.filter({ hasText: 'Za mało danych, żeby porównać te 2 strategie.' }).waitFor();
  await gotowa();
  warunek(/^za mało danych tygodni, w których grały obie: [1-9], potrzeba 30$/.test((await wiersze.locator('td').first().innerText()).replace(/\s+/g, ' ')), 'gdy danych jest za mało, jest powód zamiast liczby');
  await zaznacz(duzy.powtorka, 0);
  await zdanie.filter({ hasText: '2 z 3 strategii to prawie to samo.' }).waitFor();
  await strona.uncheck(`[id="por-${duzy.id}/11"]`);
  await zaznacz(id, 0);
  await zdanie.filter({ hasText: 'Te 3 strategie zachowują się prawie jak jedna.' }).waitFor();
  await gotowa();
  warunek(true, 'zdanie pasuje do liczby strategii, także gdy część nie ma danych');
  await zaklocaj(strona, 'POST', '/api/wyniki/podobienstwo', (droga) => droga.fulfill({ status: 422, json: { blad: 'Podobieństwo liczymy najwyżej dla 60 strategii naraz.', pole: 'strategie' } }));
  await zaznacz(id, 1);
  await zdanie.filter({ hasText: 'najwyżej dla 60 strategii naraz' }).waitFor();
  warunek(await sekcja.locator('.ramka-bledu, table').count() === 0, 'za dużo strategii naraz to zdanie z powodem, a nie awaria');
  await strona.click('#odznacz-wszystkie');
  await strona.context().close();
}

module.exports = async ({ przegladarka, serwer, wspolny }) => {
  const { adres, api } = serwer;
  await podobienstwo(await nowaStrona(przegladarka), serwer);
  const strona = await nowaStrona(przegladarka);
  const wynik = wspolny.wynik || await policz(serwer, '5.4-przeciecie-srednich');
  const wzor = (await api('strategie')).find((s) => s.id === '5.4-przeciecie-srednich').definicja;
  const zarzadzanie = { czesc: { po: 1, procent: 50 }, na_zero: { po: 1, zapas: 1 }, kroczacy: { typ: 'r', razy: 1.5 } };
  const pozycja = await api('strategie', { id: null, definicja: { ...wzor, nazwa: 'Cała pozycja pod opieką', zarzadzanie, warianty: [{ zarzadzanie: null }, { zarzadzanie: { kroczacy: { typ: 'swing' } } }] } });
  let szukanie = wspolny.szukanie;
  if (automat.ATRAPY) { (await automat.podstaw(strona)).wyniki.gotowy = automat.zrobWynik({ id: 'gotowy' }); szukanie = '/automat/gotowy'; }
  const ekrany = [
    ['strategie', '#/strategie/5.4-przeciecie-srednich', '#nazwa'], ['pozycja', `#/strategie/${pozycja.id}`, '#war-1-0-kroczacy'], ['test', '#/test', '#start'], ['wynik', `#${wynik}`, '.wirtualna tbody td button'],
    ['wyniki', '#/wynik', '#lista-wynikow'], ['porownanie', '#/porownanie', 'input[id^="por-2"]'], ['dane', '#/dane', '#dane-probne'],
    ['automat', '#/automat', '#podglad-szukania strong'], ...(szukanie ? [['automat-wynik', `#${szukanie}`, '#tabela-konfiguracji [data-poz]']] : []),
  ];
  for (const [widok, width, height, schemat] of WIDOKI) {
    await strona.setViewportSize({ width, height });
    await strona.emulateMedia({ colorScheme: schemat });
    for (const [nazwa, gdzie, czekaj] of ekrany) {
      await strona.goto(`${adres}/${gdzie}`);
      await strona.locator(czekaj).first().waitFor();
      if (nazwa === 'porownanie') {
        for (const pole of (await strona.locator('input[id^="por-2"]').all()).slice(0, 3)) await pole.check();
        await strona.locator('#tabela-porownania').waitFor();
      }
      await strona.waitForTimeout(300);
      await zrzut(strona, `${nazwa}-${widok}`, ['wynik', 'porownanie', 'pozycja'].includes(nazwa) || nazwa.startsWith('automat'));
      const [s, k] = await strona.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
      warunek(s <= k, `brak poziomego przewijania strony: ${nazwa}, ${widok} (${s} z ${k})`);
      if (nazwa === 'porownanie' && width >= 1024) {
        const [ts, tk] = await strona.locator('#tabela-porownania').evaluate((t) => [t.parentElement.scrollWidth, t.parentElement.clientWidth]);
        warunek(ts <= tk, `wszystkie główne kolumny Porównania widać bez przewijania: ${widok} (${ts} z ${tk})`);
      }
      if (['strategie', 'pozycja'].includes(nazwa) && width > 900) {
        const [p, okno] = await strona.evaluate(() => [document.querySelector('.opis-calosci').offsetHeight, window.innerHeight]);
        warunek(p < okno / 3, `panel pod edytorem zajmuje mniej niż jedną trzecią okna: ${widok} (${p} z ${okno})`);
        warunek(await strona.locator('#zapisz').isVisible(), `„Zapisz” jest widoczne bez przewijania: ${widok}`);
      }
    }
  }
  const tla = [];
  for (const schemat of ['light', 'dark']) {
    await strona.emulateMedia({ colorScheme: schemat });
    tla.push(await strona.evaluate(() => getComputedStyle(document.body).backgroundColor));
    const c = await kolory(strona);
    const slabe = [
      ...TEKSTY.flatMap((t) => NA_TLACH.map((n) => [t, n, 4.5])), ...LINIE.map((l) => [l, '--panel', 3]), ...LINIE.slice(0, 3).map((l) => [l, '--zaznaczenie', 3]),
      ['--uwaga-tekst', '--uwaga-tlo', 4.5], ['--na-akcencie', '--akcent', 4.5],
    ].map(([a, b, prog]) => [a, b, prog, kontrast(c[a], c[b])]).filter(([, , prog, x]) => x < prog);
    warunek(!slabe.length, `kontrast tekstów i linii wykresu, wygląd ${schemat === 'light' ? 'jasny' : 'ciemny'}${slabe.map((x) => ` ${x[0]} na ${x[1]}: ${x[3].toFixed(2)}`).join(';')}`);
  }
  // A theme left chosen by an earlier case would make both views the same.
  warunek(tla[0] !== tla[1], `jasny i ciemny wygląd sprawdzone osobno (${tla.join(', ')})`);

  await strona.goto(`${adres}/#/dane`);
  await strona.locator('#dane-probne').waitFor();
  await strona.click('#zamknij');
  await strona.getByText('Program zamknięty. Możesz zamknąć tę kartę.').waitFor();
  warunek(true, 'program zamyka się z przeglądarki, bez pytania, gdy nic nie liczy');
  await strona.context().close();
};
