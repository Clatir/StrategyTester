'use strict';
// A new version, announced by a server that pretends to be GitHub. Nothing is ever installed here.
const http = require('node:http');
const { warunek, nowaStrona, zrzut, uruchom, fokusNa } = require('./wspolne.cjs');

const zapomnij = (api) => api('ustawienia', { schowana_aktualizacja: null }, 'PUT');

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
  const udaje = { faza: 'pobieram', wersja: '99.1.0', procent: 5, samo: true };
  await strona.route('**/api/stan', async (d) => {
    const o = await d.fetch();
    const s = await o.json();
    await d.fulfill({ response: o, json: { ...s, aktualizacja: { ...s.aktualizacja, ...udaje } } });
  });
  await strona.route('**/api/aktualizacja/zainstaluj', (d) => (odmowa
    ? d.fulfill({ status: 409, json: { blad: 'Trwa: Test. Nowa wersja poczeka na koniec.', pole: null } })
    : d.fulfill({ json: { zamykam: true } })));
  // the window is opened while the version comes down by itself, and nobody clicks anything in it
  await strona.waitForResponse((o) => o.url().endsWith('/api/stan'));
  await strona.click('#wersja');
  const okno = strona.locator('#stan-aktualizacji');
  await okno.filter({ hasText: 'Pobieram wersję 99.1.0.' }).waitFor();
  warunek(await strona.locator('#sprawdz-aktualizacje').isHidden() && await strona.locator('dialog progress').isVisible(), 'pobieranie: pasek zamiast przycisku');
  await strona.locator('#samo-aktualizuj').check();
  udaje.faza = 'gotowa';
  await okno.filter({ hasText: 'Zainstaluje się, gdy zamkniesz program.' }).waitFor();
  warunek(await strona.locator('dialog button', { hasText: 'Zainstaluj teraz' }).isVisible(), 'otwarte okno samo zauważa, że wersja jest gotowa');
  await strona.locator('#samo-aktualizuj').uncheck();
  await okno.filter({ hasText: 'jest pobrana i czeka' }).waitFor();
  warunek(true, 'po wyłączeniu okno nie obiecuje już instalacji przy zamknięciu');
  await strona.locator('#samo-aktualizuj').check();
  await strona.locator('dialog button', { hasText: 'Zainstaluj teraz' }).focus();
  udaje.faza = 'instaluje';
  await okno.filter({ hasText: 'Właśnie instaluje się wersja 99.1.0.' }).waitFor();
  warunek(await fokusNa(strona) === 'stan-aktualizacji', 'gdy przycisk znika, klawiatura zostaje w oknie');
  udaje.faza = 'gotowa';
  await strona.keyboard.press('Escape');
  await strona.locator('#ogloszenia', { hasText: 'Wersja 99.1.0' }).waitFor({ state: 'attached' });
  await linia.locator('span', { hasText: 'Wersja 99.1.0 jest pobrana. Zainstaluje się, gdy zamkniesz program.' }).waitFor();
  await zrzut(strona, 'aktualizacja-linia');
  await strona.click('#zainstaluj');
  await strona.locator('dialog', { hasText: 'poczeka na koniec' }).waitFor();
  warunek(true, 'w trakcie liczenia program mówi, dlaczego nie instaluje');
  await strona.keyboard.press('Escape');
  odmowa = false;
  await linia.getByLabel('Ukryj wiadomość o nowej wersji').click();
  udaje.faza = 'instaluje';
  await linia.locator('span', { hasText: 'Właśnie instaluje się wersja 99.1.0.' }).waitFor();
  warunek(true, 'ukryta wiadomość o pobraniu nie ukrywa tej o instalacji');
  await zapomnij(api);
  udaje.faza = 'gotowa';
  await strona.reload();
  await strona.click('#zainstaluj');
  await strona.locator('.koniec', { hasText: 'Instaluję wersję 99.1.0.' }).waitFor();
  warunek(await strona.locator('#pasek').isHidden(), 'po kliknięciu strona żegna się i mówi, co dalej');
  await strona.unroute('**/api/stan');
  await strona.route('**/api/zamknij', (d) => d.fulfill({ json: { zamykam: true, instaluje: '99.1.0' } }));
  await strona.reload();
  await strona.click('#zamknij');
  await strona.locator('.koniec', { hasText: 'W tle instaluje się wersja 99.1.0' }).waitFor();
  warunek(true, 'po zamknięciu wiadomo, że w tle trwa instalacja');
  await strona.context().close();
  github.close();
};
