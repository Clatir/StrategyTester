'use strict';
// End-to-end pass over the interface on made-up prices: node tests/e2e/przebieg.cjs --zrzuty <folder>
// One part only: --czesc droga | odpornosc | automat | konto | widoki | bez-danych | aktualizacja; in „odpornosc” and „automat” also --przypadek <name of the function>
const { chromium } = require('playwright');
const { ZRZUTY, argument, bledy, uruchom, zatrzymajWszystko, zrzut } = require('./wspolne.cjs');

const CZESCI = { droga: './droga.cjs', odpornosc: './odpornosc.cjs', automat: './automat.cjs', konto: './konto.cjs', widoki: './widoki.cjs', 'bez-danych': './bez-danych.cjs', aktualizacja: './aktualizacja.cjs' };

async function main() {
  const wybrana = argument('--czesc');
  const przegladarka = await chromium.launch();
  try {
    const wspolny = {}; // one part can leave a result for the next one
    for (const [nazwa, plik] of Object.entries(CZESCI)) {
      if (wybrana && wybrana !== nazwa) continue;
      console.log(`\n== ${nazwa}`);
      const serwer = nazwa === 'bez-danych' ? await uruchom({ probny: false }) : nazwa === 'aktualizacja' ? null : (wspolny.serwer ??= await uruchom());
      try { await require(plik)({ przegladarka, serwer, wspolny }); } catch (e) {
        bledy.push(`${nazwa}: ${e.stack || e.message}`);
        const strona = przegladarka.contexts().at(-1)?.pages().at(-1);
        if (strona) await zrzut(strona, `blad-${nazwa}`).catch(() => {});
      }
    }
  } finally {
    await przegladarka.close();
  }
}

main()
  .catch((e) => { bledy.push(e.stack || e.message); })
  .finally(() => {
    zatrzymajWszystko();
    for (const b of bledy) console.error(`BŁĄD  ${b}`);
    console.log(bledy.length ? 'Przebieg nieudany.' : `Przebieg udany. Zrzuty: ${ZRZUTY}`);
    process.exit(bledy.length ? 1 : 0);
  });
