'use strict';
// A new version, announced by a server that pretends to be GitHub. Nothing is ever installed here.
const http = require('node:http');
const { warunek, nowaStrona, zrzut, uruchom } = require('./wspolne.cjs');

module.exports = async ({ przegladarka }) => {
  const github = http.createServer((z, o) => { o.end(JSON.stringify({ tag_name: 'v99.0.0', assets: [] })); });
  await new Promise((t) => { github.listen(0, '127.0.0.1', t); });
  const { adres, api } = await uruchom({ srodowisko: { TESTER_AKTUALIZACJE: `http://127.0.0.1:${github.address().port}` } });
  const strona = await nowaStrona(przegladarka);
  const linia = strona.locator('#aktualizacja');
  await strona.goto(`${adres}/#/strategie`);
  await strona.click('#wersja');
  await strona.click('#sprawdz-aktualizacje');
  await strona.locator('#stan-aktualizacji', { hasText: 'Jest nowa wersja 99.0.0.' }).waitFor();
  warunek(await strona.isChecked('#samo-aktualizuj'), 'sprawdzanie nowych wersji jest włączone, a wyłącznik widać');
  await zrzut(strona, 'aktualizacja-okno');
  await strona.uncheck('#samo-aktualizuj');
  await strona.keyboard.press('Escape');
  await linia.locator('a', { hasText: 'Pobierz z GitHuba' }).waitFor();
  warunek((await linia.locator('a').getAttribute('href')).startsWith('https://github.com/'), 'kopia bez instalatora dostaje link do wydania');
  for (let i = 0; (await api('ustawienia')).bez_aktualizacji !== true; i++) {
    if (i > 100) throw new Error('wyłącznik nie został zapamiętany');
    await new Promise((t) => setTimeout(t, 100));
  }
  warunek((await api('stan')).aktualizacja.samo === false, 'wyłącznik działa w programie');
  await linia.getByLabel('Ukryj wiadomość o nowej wersji').click();
  warunek(await linia.isHidden(), 'wiadomość da się ukryć');
  await strona.waitForResponse((o) => o.url().endsWith('/api/ustawienia') && o.request().method() === 'PUT');
  await strona.reload();
  await strona.locator('#nazwa').waitFor();
  warunek(await linia.isHidden(), 'ukryta wiadomość nie wraca');

  // the same page over a program that has already downloaded the version
  let odmowa = true;
  await strona.route('**/api/stan', async (d) => {
    const o = await d.fetch();
    const s = await o.json();
    await d.fulfill({ response: o, json: { ...s, aktualizacja: { ...s.aktualizacja, faza: 'gotowa', wersja: '99.1.0', samo: true } } });
  });
  await strona.route('**/api/aktualizacja/zainstaluj', (d) => (odmowa
    ? d.fulfill({ status: 409, json: { blad: 'Trwa: Test. Nowa wersja poczeka na koniec.', pole: null } })
    : d.fulfill({ json: { zamykam: true } })));
  await linia.locator('span', { hasText: 'Wersja 99.1.0 jest pobrana. Zainstaluje się, gdy zamkniesz program.' }).waitFor();
  await zrzut(strona, 'aktualizacja-linia');
  await strona.click('#zainstaluj');
  await strona.locator('dialog', { hasText: 'poczeka na koniec' }).waitFor();
  warunek(true, 'w trakcie liczenia program mówi, dlaczego nie instaluje');
  await strona.keyboard.press('Escape');
  odmowa = false;
  await strona.click('#zainstaluj');
  await strona.locator('.koniec', { hasText: 'Instaluję wersję 99.1.0.' }).waitFor();
  warunek(await strona.locator('#pasek').isHidden(), 'po kliknięciu strona żegna się i mówi, co dalej');
  await strona.context().close();
  github.close();
};
