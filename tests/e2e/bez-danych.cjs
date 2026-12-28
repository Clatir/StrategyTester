'use strict';
// The real program just after installation: no prices, no key. Nothing here goes out to the network.
const { warunek, nowaStrona, zrzut, zabij, fokusNa } = require('./wspolne.cjs');

module.exports = async ({ przegladarka, serwer }) => {
  const { adres, api, proces } = serwer;
  const strona = await nowaStrona(przegladarka);
  await strona.goto(`${adres}/#/test`);
  await strona.locator('#powod-startu', { hasText: 'Najpierw pobierz ceny' }).waitFor();
  warunek(await strona.isDisabled('#start') && await strona.locator('input[id^="para-"]:enabled').count() === 0, '„Test” bez cen: start zablokowany z powodem, pary nieczynne');
  warunek((await api('ustawienia')).test === undefined || (await api('ustawienia')).test.odznaczone.length === 0, 'pary bez cen nie są zapamiętane jako odznaczone, więc po pobraniu zaznaczą się same');
  await zrzut(strona, 'test-bez-danych');

  await strona.click('a[data-ekran="dane"]');
  await strona.locator('#powod-pobierania', { hasText: 'Najpierw zapisz klucz.' }).waitFor();
  warunek(await strona.isDisabled('#pobierz-wszystkie'), '„Dane” bez klucza: pobieranie zablokowane z powodem');
  await strona.locator('form button[type="submit"]').click();
  warunek(await strona.locator('#klucz-blad').isVisible() && await fokusNa(strona) === 'klucz', 'pusty klucz: powód przy polu');
  await strona.fill('#klucz', 'za krótki');
  await strona.locator('form button[type="submit"]').click();
  await strona.locator('#klucz-blad', { hasText: 'nie wygląda na klucz' }).waitFor();
  warunek(true, 'zły klucz: powód z programu przy polu');
  warunek(await strona.locator('#stan-makro', { hasText: 'Nie są jeszcze pobrane.' }).isVisible() && await strona.isEnabled('#pobierz-makro'), 'stopy i COT da się pobrać bez klucza');
  await zrzut(strona, 'dane-bez-klucza');

  // the program goes away and says so in other words than when it answers with an error
  await strona.click('a[data-ekran="strategie"]');
  await strona.locator('#nazwa').waitFor();
  await strona.fill('#uzasadnienie', 'Tekst sprzed zerwania połączenia.');
  strona.cisza(true);
  zabij(proces, 'SIGKILL');
  await strona.locator('#brak-serwera', { hasText: 'Program nie odpowiada' }).waitFor({ timeout: 15000 });
  await strona.click('#zapisz');
  await strona.locator('.opis-calosci .blad', { hasText: 'nie odpowiada' }).waitFor();
  warunek(await strona.inputValue('#uzasadnienie') === 'Tekst sprzed zerwania połączenia.' && !await strona.getAttribute('#zapisz', 'aria-disabled'), 'bez programu: tekst zostaje, przycisk wraca');
  await strona.click('a[data-ekran="wynik"]');
  await strona.locator('.ramka-bledu button', { hasText: 'Spróbuj ponownie' }).waitFor();
  await zrzut(strona, 'bez-programu');
  await strona.context().close();
};
