'use strict';
// Every screen in the windows people really have, light and dark, plus the contrast of the colours used.
const { policz, warunek, nowaStrona, zrzut } = require('./wspolne.cjs');
const automat = require('./automat.cjs');

const WIDOKI = [
  ['1084x681', 1084, 681, 'light'], ['1366x768', 1366, 768, 'light'], ['1366x768-ciemny', 1366, 768, 'dark'], ['1440x900', 1440, 900, 'light'],
  ['1440x900-ciemny', 1440, 900, 'dark'], ['1024x768', 1024, 768, 'light'], ['800', 800, 900, 'light'], ['800-ciemny', 800, 900, 'dark'],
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

module.exports = async ({ przegladarka, serwer, wspolny }) => {
  const { adres } = serwer;
  const strona = await nowaStrona(przegladarka);
  const wynik = wspolny.wynik || await policz(serwer, '5.4-przeciecie-srednich');
  let szukanie = wspolny.szukanie;
  if (automat.ATRAPY) { (await automat.podstaw(strona)).wyniki.gotowy = automat.zrobWynik({ id: 'gotowy' }); szukanie = '/automat/gotowy'; }
  const ekrany = [
    ['strategie', '#/strategie/5.4-przeciecie-srednich', '#nazwa'], ['test', '#/test', '#start'], ['wynik', `#${wynik}`, '.wirtualna tbody td button'],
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
      await zrzut(strona, `${nazwa}-${widok}`, nazwa === 'wynik' || nazwa === 'porownanie' || nazwa.startsWith('automat'));
      const [s, k] = await strona.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
      warunek(s <= k, `brak poziomego przewijania strony: ${nazwa}, ${widok} (${s} z ${k})`);
      if (nazwa === 'porownanie' && width >= 1024) {
        const [ts, tk] = await strona.locator('#tabela-porownania').evaluate((t) => [t.parentElement.scrollWidth, t.parentElement.clientWidth]);
        warunek(ts <= tk, `wszystkie główne kolumny Porównania widać bez przewijania: ${widok} (${ts} z ${tk})`);
      }
      if (nazwa === 'strategie' && width > 900) {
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
