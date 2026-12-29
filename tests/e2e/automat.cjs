'use strict';
// The search over many configurations: both ways in two clicks, the queue, the result, the weak ones too.
// The answers of the program are replaced by made-up ones; TESTER_ATRAPY=0 runs the same steps on the real thing.
const fs = require('node:fs');
const path = require('node:path');
const { KORZEN, TEST_MS, argument, bledy, warunek, policz, nowaStrona, zrzut, zaklocaj, gotowe, fokusNa } = require('./wspolne.cjs');

const ATRAPY = process.env.TESTER_ATRAPY !== '0';
const S = '6.1-donchian-w-trendzie';
const S2 = '8.2-supertrend';
const CZEKAJ = ATRAPY ? 30000 : TEST_MS;
const PRZYKLAD = JSON.parse(fs.readFileSync(path.join(KORZEN, 'tests', 'szukanie_przyklad.json'), 'utf8'));
const LATA = PRZYKLAD.lata;

// --- the program that is not there yet

const SZABLONY = [
  ['wszystko', 'Po trochu wszystkiego', 'ustawienia, interwały, SL i TP, godziny, dni i klocki'], ['ustawienia', 'Dostrój ustawienia', 'liczby w klockach, na przykład okres i próg'],
  ['wyjscia', 'Dopasuj SL, TP i czas trzymania', 'wejścia zostają takie same'], ['pora', 'Dopasuj godziny i dni', 'kiedy wolno wejść'],
  ['klocki', 'Dodaj albo podmień klocek', 'jeden kontekst albo jedno potwierdzenie'],
].map(([id, nazwa, opis]) => ({ id, nazwa, opis, wlasny: false }));
const OSIE = [
  { klucz: 'sygnal.okres', nazwa: 'Donchian: okres', grupa: 'ustawienia', wartosci: ['10', '15', '30', '40'], domyslnie: true, pole: { min: 2, maks: 500, krok: 1, jednostka: 'świec' } },
  { klucz: 'sygnal.godzina', nazwa: 'Zakres: początek', grupa: 'ustawienia', wartosci: ['18:00', '19:00'], domyslnie: false },
  { klucz: 'sl', nazwa: 'SL', grupa: 'wyjscia', wartosci: ['1 × ATR', '1,5 × ATR', '2 × ATR', '3 × ATR'], domyslnie: true, pole: { min: 0.1, maks: 20, krok: 0.1, jednostka: '× ATR' } },
  { klucz: 'tp', nazwa: 'TP', grupa: 'wyjscia', wartosci: ['1 R', '1,5 R', '2 R', '3 R'], domyslnie: true },
  { klucz: 'dni', nazwa: 'Dni wejścia', grupa: 'pora', wartosci: ['bez poniedziałku', 'bez piątku', 'wtorek–czwartek'] },
];
const DOMYSLNE = { strategie: 'wszystkie', szablon: 'wszystko', osie: null, wlasne: {}, limit: { konfiguracje: 2000, minuty: null }, pary: null, pary_osobno: false, ziarno: 0, finalistow: 3 };
const NAGLOWKI = {
  dobry: 'Znaleziono: ocenę „Obiecująca” ma 1 z 3 finalistów. Wynik utrzymał się w latach 2015–2017, których program nie używał do wyboru. Ostatecznym sprawdzianem jest sejf.',
  zly: 'Nic nie przeszło sprawdzianu. Najlepsze z 500 konfiguracji zarabiały w latach 2012–2014, ale nie wykazały przewagi w latach 2015–2017. Tak kończy się większość przeszukiwań.',
  brak: 'Nie było czego sprawdzać. Żadna z 500 konfiguracji nie zarobiła po kosztach w latach 2012–2014 przy wystarczającej liczbie transakcji.',
};

/** A made-up result of any size: always the same, with every reason for a refusal in it. */
function zrobWynik({ id = PRZYKLAD.id, ile = 500, jaki = 'dobry', podstawy = PRZYKLAD.podstawy, notatka = null, zlecenie = {} } = {}) {
  let x = 7;
  const los = () => { x = (x * 48271) % 2147483647; return x / 2147483647; };
  const k = Object.fromEntries(Object.keys(PRZYKLAD.konfiguracje).map((nazwa) => [nazwa, []]));
  const zmiany = ['TP 3 R', 'SL 2 × ATR(14)', 'dni: bez poniedziałku', 'okres 30', 'godziny 02:00–05:00'];
  for (let nr = 0; nr < ile; nr++) {
    const n = nr % 41 === 40 ? 0 : nr % 11 === 10 ? 12 + Math.floor(los() * 60) : 300 + Math.floor(los() * 500);
    let srednia = n ? (los() + los() + los() - 1.6) * (n < 100 ? 0.5 : 0.14) : null;
    if (jaki === 'brak' && n >= 100) srednia = -Math.abs(srednia); // else something would have gone to the final test
    const szer = n ? 2 / Math.sqrt(n) : null;
    k.nr.push(nr);
    k.podstawa.push(nr % podstawy.length);
    k.opis.push(nr < podstawy.length ? 'bez zmian' : [zmiany[nr % 5], zmiany[(nr >> 2) % 5], nr % 3 ? null : 'potwierdzenie: Średnia krocząca H1'].filter((t, i, a) => t && a.indexOf(t) === i).join(', '));
    k.pary.push(['EURUSD', 'AUDUSD']);
    k.n.push(n);
    k.srednia.push(srednia);
    k.dol.push(n ? srednia - szer : null);
    k.gora.push(n ? srednia + szer : null);
    k.trafnosc.push(n ? 0.3 + los() * 0.15 : null);
    k.powod.push(!n ? 'bez transakcji' : n < 100 ? 'za mało transakcji' : srednia <= 0 ? 'strata po kosztach' : 'słabsza od finalistów');
  }
  const najlepsze = jaki === 'brak' ? [] : [...k.nr].filter((i) => k.powod[i] === 'słabsza od finalistów').sort((a, b) => k.srednia[b] - k.srednia[a]).slice(0, 3);
  najlepsze.forEach((i) => { k.powod[i] = null; });
  if (najlepsze.length) k.nr.filter((i) => k.powod[i] === 'słabsza od finalistów').slice(0, 9).forEach((i) => { k.powod[i] = `prawie to samo co nr ${najlepsze[0]}`; });
  const finalisci = najlepsze.map((nr, i) => {
    const m = { n: k.n[nr], srednia: k.srednia[nr], dol: k.dol[nr], gora: k.gora[nr], trafnosc: k.trafnosc[nr] };
    const s = jaki === 'dobry' && i === 0 ? 0.13 : 0.02 - i * 0.03;
    return {
      ...PRZYKLAD.finalisci[0], nr, opis: k.opis[nr], przesiew: m, sprawdzian: { n: 588 - i * 40, srednia: s, dol: s - 0.08, gora: s + 0.08, trafnosc: 0.33 },
      werdykt: jaki === 'dobry' && i === 0 ? 'Obiecująca' : 'Brak przewagi', sciagnieta: m.srednia * 0.4, sasiedzi: { na_plusie: 5 - i, wszystkich: 6 }, lata: { na_plusie: 3 - Math.min(i, 1), wszystkich: 3 },
    };
  });
  return {
    ...PRZYKLAD, id, podstawy, planowano: ile, policzono: ile, zlecenie: { ...PRZYKLAD.zlecenie, strategie: [S], od: '2012-01-02', ...zlecenie }, finalisci, konfiguracje: k,
    werdykt: { naglowek: NAGLOWKI[jaki], notatka }, przypadek: jaki === 'brak' ? { p: 0.81, na_100: 81 } : { p: 0.34, na_100: 34 },
  };
}

/** Answers in place of the program, in the shape of docs/moduly/szukanie.md. The test moves the time. */
async function podstaw(strona) {
  const a = { pozycje: [], zlecenia: [], ruszen: 0, podglady: [], wyniki: {}, praca: null, szablony: [...SZABLONY], zapisane: [], bladPodgladu: null, osie: () => OSIE };
  const znajdz = (id) => a.pozycje.find((p) => p.id === id);
  const nastepna = () => {
    if (a.pozycje.some((p) => p.stan === 'trwa')) return;
    const p = a.pozycje.find((x) => x.stan === 'czeka');
    if (!p) return;
    Object.assign(p, { stan: 'trwa', etap: 'Przesiew', zostalo_s: 360 });
    a.praca = { stan: 'trwa', rodzaj: 'szukanie', opis: `Przeszukiwanie: ${p.nazwa}`, etap: 'Przesiew', udzial: 0.3, od: 1000 + a.ruszen++, sekundy: 60, zostalo_s: 360, mozna_przerwac: true };
  };
  a.postep = (id, policzone, etap = 'Przesiew') => Object.assign(znajdz(id), { policzone, etap });
  a.skoncz = (id, opcje) => {
    a.wyniki[id] = zrobWynik({ id, ...opcje });
    Object.assign(znajdz(id), { stan: 'gotowe', policzone: znajdz(id).wszystkich, zostalo_s: null, naglowek: a.wyniki[id].werdykt.naglowek });
    a.praca = { ...a.praca, stan: 'gotowe', udzial: 1, wynik: id, mozna_przerwac: false };
    nastepna();
  };
  a.dodaj = (zlecenie, nazwa) => {
    const id = `20261228-${String(a.zlecenia.length + 1).padStart(6, '0')}`;
    a.zlecenia.push(zlecenie);
    a.pozycje.push({ id, nazwa, stan: 'czeka', etap: '', policzone: 0, wszystkich: zlecenie.limit.konfiguracje, zostalo_s: null, komunikat: null, naglowek: null, kiedy: 1798500000 + a.zlecenia.length });
    nastepna();
    return id;
  };
  const odpowiedz = (droga, tresc, status = 200) => droga.fulfill({ status, contentType: 'application/json', body: JSON.stringify(tresc) });
  await strona.route((u) => u.pathname === '/api/stan', async (droga) => {
    const s = await droga.fetch().then((o) => o.json()).catch(() => null);
    if (!s) { await droga.abort().catch(() => {}); return; }
    await odpowiedz(droga, { ...s, praca: a.praca || s.praca }).catch(() => {});
  });
  const wstrzymaj = (p) => { Object.assign(p, { stan: 'wstrzymane', zostalo_s: null }); a.praca = { ...a.praca, stan: 'przerwane' }; nastepna(); };
  await strona.route((u) => u.pathname === '/api/praca/przerwij', async (droga) => {
    const p = a.pozycje.find((x) => x.stan === 'trwa');
    if (p) wstrzymaj(p);
    await odpowiedz(droga, { ok: true });
  });
  await strona.route((u) => u.pathname.startsWith('/api/szukanie'), async (droga) => {
    const z = droga.request();
    const [id, co, reszta] = new URL(z.url()).pathname.split('/').slice(3).map(decodeURIComponent);
    const cialo = z.postDataJSON() ?? {};
    const metoda = z.method();
    if (!id && metoda === 'GET') return odpowiedz(droga, { szablony: a.szablony, domyslne: DOMYSLNE, limity: { konfiguracje: [500, 2000], maks: 5000 }, pozycje: a.pozycje.map((p) => ({ ...p, ukryty: Boolean(p.ukryte) })) });
    if (!id) {
      const nazwa = cialo.strategie === 'wszystkie' ? 'Wszystkie strategie' : cialo.strategie.length > 1 ? `${cialo.strategie.length} strategie` : 'Donchian w trendzie';
      return odpowiedz(droga, { id: a.dodaj(cialo, nazwa) });
    }
    if (id === 'podglad') {
      a.podglady.push(cialo);
      const zle = typeof a.bladPodgladu === 'function' ? a.bladPodgladu(cialo) : a.bladPodgladu;
      if (zle) return odpowiedz(droga, zle, 400);
      const n = cialo.limit.konfiguracje;
      const jedna = Array.isArray(cialo.strategie) && cialo.strategie.length === 1;
      return odpowiedz(droga, { konfiguracji: n, mozliwych: 41300, nowych_prob: n + 20, sekund: n * 1.2, lata: LATA, ostrzezenia: cialo.pary_osobno ? ['Każda para osobno to 6 razy więcej wpisów w liczniku.'] : [], osie: jedna ? a.osie(cialo) : [] });
    }
    if (id === 'szablony') {
      if (metoda === 'DELETE') a.szablony = a.szablony.filter((s) => s.id !== co);
      else a.szablony.push({ id: 'moj-1', nazwa: cialo.nazwa, opis: 'Twój szablon: Dostrój ustawienia.', wlasny: true, zlecenie: { ...cialo.zlecenie, strategie: undefined, osie: undefined, szablon: 'ustawienia' } });
      return odpowiedz(droga, { id: co || 'moj-1' });
    }
    const p = znajdz(id);
    if (!p && !a.wyniki[id]) return odpowiedz(droga, { blad: 'Nie ma takiego przeszukiwania.', pole: null }, 404);
    if (metoda === 'DELETE') a.pozycje = a.pozycje.filter((x) => x !== p);
    else if (co === 'ukryj') p.ukryte = cialo.ukryty ?? true;
    else if (co === 'wstrzymaj') wstrzymaj(p);
    else if (co === 'wznow') { p.stan = 'czeka'; nastepna(); }
    else if (co === 'zapisz-strategie') { a.zapisane.push(cialo.nr); return odpowiedz(droga, { id: S }); }
    else if (co === 'konfiguracje.csv') return droga.fulfill({ contentType: 'text/csv', headers: { 'Content-Disposition': 'attachment; filename="konfiguracje.csv"' }, body: 'nr\n0\n' });
    else return odpowiedz(droga, a.wyniki[id] || { pozycja: p });
    return odpowiedz(droga, { ok: true, reszta });
  });
  return a;
}

// --- steps shared by the made-up and the real program

let klikniec = 0;
async function klik(strona, co) { klikniec++; await (typeof co === 'string' ? strona.locator(co) : co).click(); }
const zapamietaj = (api, x) => api('ustawienia', x, 'PUT');
const wiersz = (strona, nazwa) => strona.locator('[data-szukanie]', { hasText: nazwa });
const obraz = async (strona, nazwa) => { await strona.evaluate(() => scrollTo(0, 0)); await zrzut(strona, nazwa, true); };
/** Leaves the program after it has sent its last choice, which it does a moment later. */
const pustaKarta = async (strona) => {
  await strona.waitForFunction(() => location.protocol === 'about:' || !sessionStorage.getItem('tester-niewyslane'));
  await strona.goto('about:blank');
};
const bezPrzewijania = async (strona, gdzie) => {
  const [s, k] = await strona.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
  warunek(s <= k, `brak poziomego przewijania strony: ${gdzie} (${s} z ${k})`);
};

/** Everything overnight: from the first screen to a running search. */
async function drogaNaNoc(strona, { adres }, a) {
  await strona.goto(`${adres}/#/strategie`);
  await strona.locator('#nazwa').waitFor();
  klikniec = 0;
  await klik(strona, 'nav a[data-ekran="automat"]');
  await strona.locator('#podglad-szukania strong').waitFor({ timeout: CZEKAJ });
  warunek(await strona.locator('#wybrane-strategie', { hasText: 'Wszystkie' }).isVisible() && await strona.isChecked('#ile-2000'), 'na wejściu wybrane są wszystkie strategie i do 2000 konfiguracji');
  await obraz(strona, 'automat-pusta-kolejka');
  await klik(strona, '#uruchom-szukanie');
  await wiersz(strona, 'Wszystkie strategie').locator('button', { hasText: 'Wstrzymaj' }).waitFor({ timeout: CZEKAJ });
  warunek(klikniec === 2, `„wszystko na noc” to 2 kliknięcia (${klikniec})`);
  if (a) warunek(a.zlecenia.length === 1 && a.zlecenia[0].strategie === 'wszystkie' && a.zlecenia[0].limit.konfiguracje === 2000 && a.zlecenia[0].pary === null, 'zlecenie: wszystkie strategie, 2000 konfiguracji, wszystkie pary');
}

/** Stop, go on, reload in between: the queue is always what the program says. */
async function kolejka(strona, { adres }, a) {
  const w = wiersz(strona, 'Wszystkie strategie');
  if (a) {
    a.postep(a.pozycje[0].id, 1200);
    await w.getByText('Przesiew: 1 200 z 2 000 · zostało ok. 6 min').waitFor();
    warunek(true, 'kolejka pokazuje postęp i ile zostało');
    await strona.click('#uruchom-szukanie', { clickCount: 2 });
    await strona.locator('#dodano', { hasText: 'Dodano do kolejki' }).waitFor();
    warunek(a.zlecenia.length === 2, 'dwuklik dodaje jedno przeszukiwanie');
    await obraz(strona, 'automat-kolejka');
    await strona.locator('[data-szukanie]').nth(1).locator('button', { hasText: 'Usuń' }).click();
    await strona.click('dialog button.glowny');
    await strona.locator('[data-szukanie]').nth(1).waitFor({ state: 'detached' });
    warunek(a.pozycje.length === 1, 'czekające przeszukiwanie da się usunąć');
  }
  await w.locator('button', { hasText: 'Wstrzymaj' }).focus();
  await strona.keyboard.press('Enter');
  await w.locator('button', { hasText: 'Wznów' }).waitFor({ timeout: CZEKAJ });
  warunek(await strona.evaluate(() => document.activeElement.textContent) === 'Wznów', 'po wstrzymaniu z klawiatury fokus stoi na „Wznów”');
  await strona.reload();
  await w.locator('button', { hasText: 'Wznów' }).waitFor();
  warunek(true, 'po odświeżeniu strony przeszukiwanie jest dalej wstrzymane');
  await w.locator('button', { hasText: 'Wznów' }).click();
  await w.locator('button', { hasText: 'Wstrzymaj' }).waitFor({ timeout: CZEKAJ });
  warunek(true, 'wznowienie rusza dalej');
  await w.locator('button', { hasText: 'Wstrzymaj' }).click();
  await w.locator('button', { hasText: 'Ukryj' }).click({ timeout: CZEKAJ });
  await w.waitFor({ state: 'detached' });
  warunek(await strona.evaluate(() => document.activeElement.textContent) === 'Przywróć', 'ukrycie nie pyta, za to od razu daje się cofnąć');
  await strona.keyboard.press('Enter');
  await w.locator('button', { hasText: 'Ukryj' }).click();
  await w.waitFor({ state: 'detached' });
  warunek(await strona.locator('#pusta-kolejka').isVisible(), 'ukryte znika, a pusta kolejka mówi, co się w niej pojawi');
  await strona.reload();
  await strona.locator('#pokaz-ukryte-szukania').waitFor();
  warunek(await w.count() === 0 && (await strona.locator('label', { has: strona.locator('#pokaz-ukryte-szukania') }).innerText()).includes('Pokaż ukryte (1)'), 'po ponownym otwarciu ukryte nadal da się znaleźć');
  await strona.check('#pokaz-ukryte-szukania');
  warunek(await w.locator('button', { hasText: 'Wznów' }).isVisible() && await w.locator('button', { hasText: 'Ukryj' }).count() === 0, 'ukryte pokazuje się na swoim miejscu, z przyciskiem „Przywróć”');
  await w.locator('button', { hasText: 'Przywróć' }).click();
  await w.locator('button', { hasText: 'Ukryj' }).waitFor();
  warunek(!await strona.locator('#pokaz-ukryte-szukania').isVisible(), 'przywrócone wraca na listę, a pole znika, gdy nie ma czego pokazać');
  await w.locator('button', { hasText: 'Ukryj' }).click();
  await w.waitFor({ state: 'detached' });
  await strona.goto(`${adres}/#/strategie/${S}`);
}

/** One strategy, from its own screen, and in the morning the result: two clicks and two clicks. */
async function drogaJednejStrategii(strona, { adres, api }, a, wspolny) {
  if (!a) await zapamietaj(api, { automat_jedna: { limit: { konfiguracje: 20, minuty: null } } }); // the last choice of the owner, so that it ends soon
  await strona.goto(`${adres}/#/strategie/${S}`);
  await strona.reload();
  await strona.locator('#przeszukaj').waitFor();
  klikniec = 0;
  await klik(strona, '#przeszukaj');
  await strona.locator('#podglad-szukania strong').waitFor({ timeout: CZEKAJ });
  if (a) warunek(await strona.isChecked('#ile-500') && await strona.isChecked('#szablon-ustawienia'), 'dla jednej strategii: „Dostrój ustawienia” i do 500');
  await klik(strona, '#uruchom-szukanie');
  await strona.locator('[data-szukanie] button', { hasText: 'Wstrzymaj' }).waitFor({ timeout: CZEKAJ });
  warunek(klikniec === 2, `„jedna strategia” to 2 kliknięcia (${klikniec})`);
  if (a) {
    warunek(JSON.stringify(a.zlecenia.at(-1).strategie) === JSON.stringify([S]) && a.zlecenia.at(-1).limit.konfiguracje === 500, 'zlecenie dotyczy tej jednej strategii');
    await strona.goto(`${adres}/#/test`);
    await strona.locator('#praca button', { hasText: 'Wstrzymaj' }).waitFor({ timeout: CZEKAJ });
    warunek(!await strona.locator('#praca button', { hasText: 'Przerwij' }).count(), 'na innych ekranach pasek też mówi „Wstrzymaj”');
    a.skoncz(a.pozycje.at(-1).id, { jaki: 'dobry', notatka: 'Lata sprawdzianu nie są całkiem świeże: tę strategię testowano na nich już wcześniej. Traktuj werdykt ostrożniej, rozstrzyga sejf.' });
  } else await strona.goto(`${adres}/#/test`);
  klikniec = 0;
  await strona.locator('#praca a', { hasText: 'Zobacz wynik' }).waitFor({ timeout: CZEKAJ });
  await klik(strona, strona.locator('#praca a', { hasText: 'Zobacz wynik' }));
  await strona.locator('#werdykt-szukania').waitFor();
  warunek(/#\/automat\/[^/]+$/.test(strona.url()), '„Zobacz wynik” w pasku prowadzi do wyniku przeszukiwania');
  await strona.locator('#praca').waitFor({ state: 'hidden' });
  wspolny.szukanie = strona.url().split('#')[1];
  await obraz(strona, 'automat-wynik');
  const zapisz = strona.locator('[id^="zapisz-"]').first();
  if (!await zapisz.count()) { warunek(await strona.locator('#bez-finalistow').isVisible(), 'bez finalistów ekran mówi dlaczego'); return; }
  await klik(strona, zapisz);
  await strona.locator('[id^="otworz-"]').first().waitFor();
  warunek(klikniec === 2, `rano: wynik i zapis strategii to 2 kliknięcia (${klikniec})`);
  warunek((await fokusNa(strona)).startsWith('otworz-'), 'po zapisie fokus stoi na „Otwórz zapisaną strategię”');
}

/** Reads the result as a trader would: the weak ones are there, and the hit rate never stands alone. */
async function czytanieWyniku(strona, { adres }, a, wspolny) {
  await strona.goto(`${adres}/#${wspolny.szukanie}`);
  await strona.locator('#tabela-konfiguracji [data-poz]').first().waitFor();
  const tekst = (await strona.innerText('main')).toLowerCase();
  warunek(!/zyskown|\bpewna\b|\bpewny\b|gwarant/.test(tekst), 'ekran nie obiecuje zysku');
  for (const f of await strona.locator('.finalista').all()) {
    const wiersze = await f.locator('tbody tr').allInnerTexts();
    warunek(['Średni wynik', 'Przedział 95%', 'Transakcji', 'Trafność'].every((x) => wiersze.some((t) => t.startsWith(x))), 'finalista: obok trafności jest średni wynik, przedział i liczba transakcji');
  }
  const kolumny = () => strona.locator('#tabela-konfiguracji thead th').evaluateAll((x) => x.filter((e) => e.offsetParent !== null).map((e) => e.innerText.replace(/ [▲▼]/, '')));
  const widac = await kolumny();
  warunek(['Średni wynik', 'Przedział 95%', 'Transakcji', 'Trafność', 'Odrzucona, bo'].every((x) => widac.includes(x)), 'tabela: trafność stoi obok średniego wyniku, przedziału i liczby transakcji');
  const srednie = () => strona.locator('#tabela-konfiguracji [data-poz] td.k-srednia').evaluateAll((x) => x.slice(0, 12).map((e) => parseFloat(e.textContent.replace('−', '-').replace('+', '').replace(',', '.'))));
  const malejaco = await srednie();
  warunek(malejaco.every((x, i) => !i || x <= malejaco[i - 1]), 'na początku od najlepszego średniego wyniku');
  await strona.click('[data-sort="srednia"]');
  const rosnaco = await srednie();
  warunek(rosnaco[0] < (a ? 0 : malejaco[0]) && rosnaco.every((x, i) => !i || x >= rosnaco[i - 1]), `drugie kliknięcie pokazuje najsłabsze konfiguracje (${rosnaco[0]} R)`);
  warunek(await fokusNa(strona) !== 'BODY', 'po sortowaniu fokus zostaje na nagłówku');
  warunek((await strona.locator('#rozklad').innerText()).includes('najsłabsza'), 'nad tabelą stoi też najsłabszy wynik');
  await strona.locator('#tabela-konfiguracji [data-poz="0"] button').focus();
  await strona.keyboard.press('ArrowDown');
  await strona.keyboard.press('Enter');
  const okno = strona.locator('dialog', { hasText: 'Konfiguracja nr' });
  await okno.waitFor();
  warunek(/Trafność\s+\d+% przy średnio/.test(await okno.innerText()), 'okno konfiguracji: trafność razem ze średnim wynikiem');
  await strona.keyboard.press('Escape');
  await okno.waitFor({ state: 'detached' });
  warunek(await strona.evaluate(() => document.activeElement.closest('[data-poz]')?.dataset.poz) === '1', 'Escape wraca do tego samego wiersza');
  if (a) {
    await strona.selectOption('#konf-powod', 'prawie to samo');
    warunek(/^9 z 500/.test(await strona.innerText('#ile-konfiguracji')), 'powód „prawie to samo co nr …” to jedna pozycja filtra');
    await strona.selectOption('#konf-powod', '');
    await strona.fill('#szukaj-konfiguracji', 'poniedzialku okres');
    warunek((await strona.innerText('#ile-konfiguracji')).includes(' z 500'), 'szukanie w opisach bez polskich znaków');
  }
  const [plik] = await Promise.all([strona.waitForEvent('download'), strona.click('#csv-szukania')]);
  warunek(plik.suggestedFilename().endsWith('.csv'), 'wszystkie konfiguracje da się pobrać jako CSV');
  await strona.click('#powtorz-szukanie');
  await strona.locator('#wybrane-strategie').waitFor();
  warunek(!(await strona.innerText('#wybrane-strategie')).startsWith('Wszystkie') && (!a || await strona.isChecked('#ile-inne')), '„Powtórz z tymi ustawieniami” wypełnia ekran, ale niczego nie uruchamia');
  await strona.click('#domyslne-szukania');
  await strona.locator('#wybrane-strategie', { hasText: 'Wszystkie' }).waitFor();
  warunek(await strona.locator('#domyslne-szukania').isHidden(), '„Przywróć domyślne” wraca do „wszystko na noc” jednym kliknięciem');
}

// --- only with made-up answers: exact texts, sizes and refusals

async function wynikiInaczej(strona, { adres }, a) {
  a.wyniki.zly = zrobWynik({ id: 'zly', jaki: 'zly' });
  a.wyniki.brak = zrobWynik({ id: 'brak', jaki: 'brak' });
  a.wyniki.zly.finalisci[0].sasiedzi = { na_plusie: 0, wszystkich: 0 };
  const k = a.wyniki.zly.konfiguracje;
  const jedna = k.powod.lastIndexOf('strata po kosztach'); // one lucky trade says nothing about the rest
  Object.assign(k.n, { [jedna]: 1 }); Object.assign(k.srednia, { [jedna]: 3.02 }); Object.assign(k.trafnosc, { [jedna]: 1 }); Object.assign(k.powod, { [jedna]: 'za mało transakcji' });
  a.wyniki.zly.lata = { ...LATA, sprawdzian: [LATA.sprawdzian[0], LATA.sprawdzian[1] + 4 * 86400] };
  await strona.goto(`${adres}/#/automat/zly`);
  await strona.locator('#werdykt-szukania', { hasText: /^Nic nie przeszło sprawdzianu\.$/ }).waitFor();
  await strona.getByText('Tak kończy się większość przeszukiwań.').waitFor();
  warunek(await strona.getByText('Tak dobry najlepszy wynik przesiewu trafia się przez przypadek w 34 na 100 przeszukiwań tej wielkości.').isVisible(), 'przypadek opisany w liczbach na 100');
  warunek(!(await strona.locator('.finalista').nth(0).innerText()).includes('Podobne ustawienia'), 'finalista bez podobnych ustawień nie ma tej linii');
  warunek((await strona.locator('.finalista').nth(1).innerText()).includes('Podobne ustawienia'), 'pozostali finaliści mają tę linię');
  warunek(!(await strona.innerText('#ile-szukania')).includes('2018') && !(await strona.innerText('#finalisci')).includes('2018'), 'pierwsze dni stycznia nie dodają roku: lata jak w werdykcie');
  const dosc = k.n.filter((n, i) => n && k.powod[i] !== 'za mało transakcji').length;
  const rozklad = await strona.innerText('#rozklad');
  warunek(rozklad.startsWith(`Dość transakcji do oceny miało ${dosc} z ${k.n.length} konfiguracji`) && !rozklad.includes('3,02'), `najlepsza to nie ta z jedną transakcją: ${rozklad}`);
  const pierwszy = strona.locator('#tabela-konfiguracji [data-poz="0"]');
  for (const [co, razy] of [['srednia', 1], ['srednia', 1], ['trafnosc', 1], ['trafnosc', 1], ['dol', 1]]) {
    for (let i = 0; i < razy; i++) await strona.click(`[data-sort="${co}"]`);
    warunek(!(await pierwszy.innerText()).includes('za mało'), `konfiguracje ze zbyt małą liczbą transakcji stoją na końcu (${co})`);
  }
  await strona.click('[data-sort="n"]');
  await strona.click('[data-sort="n"]');
  await strona.click('#tabela-konfiguracji [data-poz="0"] button');
  warunek((await strona.innerText('#jedna-konfiguracja')).includes('bez transakcji'), 'według liczby transakcji stoją po kolei, od najmniejszej');
  await strona.keyboard.press('Escape');
  await obraz(strona, 'automat-wynik-nic-nie-przeszlo');
  await strona.goto(`${adres}/#/automat/brak`);
  await strona.locator('#bez-finalistow').waitFor();
  warunek(await strona.locator('.finalista').count() === 0, 'bez finalistów nie ma pustych ramek');
  await obraz(strona, 'automat-wynik-bez-finalistow');
  await strona.goto(`${adres}/#/automat/nie-ma`);
  await strona.locator('.ramka-bledu', { hasText: 'Nie ma takiego przeszukiwania.' }).waitFor();
  warunek(true, 'nieznane przeszukiwanie: zrozumiały komunikat');
  const id = a.dodaj({ ...DOMYSLNE, strategie: [S] }, 'Turtle soup');
  await strona.goto(`${adres}/#/automat/${id}`);
  await strona.locator('#stan-szukania', { hasText: 'Przesiew: 0 z 2 000' }).waitFor();
  const naPasku = strona.locator('#praca button', { hasText: 'Wstrzymaj' });
  await naPasku.waitFor({ timeout: 5000 });
  warunek(true, 'na ekranie jednego przeszukiwania, gdzie nie ma kolejki, wstrzymuje pasek');
  await zrzut(strona, 'automat-w-trakcie');
  await naPasku.focus();
  await strona.keyboard.press('Enter');
  await strona.locator('#praca a', { hasText: 'Pokaż kolejkę' }).waitFor({ timeout: 5000 });
  warunek(await strona.evaluate(() => document.activeElement.textContent) === 'Pokaż kolejkę', 'po wstrzymaniu na pasku fokus stoi na drodze do kolejki');
  await strona.keyboard.press('Enter');
  await wiersz(strona, 'Turtle soup').locator('button', { hasText: 'Wznów' }).click();
  await wiersz(strona, 'Turtle soup').locator('button', { hasText: 'Wstrzymaj' }).waitFor();
  await strona.locator('#praca progress').waitFor();
  warunek(!await naPasku.isVisible(), 'obok kolejki z własnymi przyciskami pasek nie ma drugiego „Wstrzymaj”');
  await strona.goto(`${adres}/#/automat/${id}`);
  await strona.locator('#stan-szukania').waitFor();
  a.skoncz(id, { jaki: 'zly' });
  await strona.locator('#werdykt-szukania').waitFor();
  warunek(true, 'otwarty ekran sam przechodzi od postępu do wyniku');
}

async function duzaTabela(strona, { adres }, a) {
  const podstawy = Array.from({ length: 54 }, (_, i) => ({ id: `s${i}`, nazwa: `Strategia ${i + 1}, przykładowa` }));
  a.wyniki.duzy = zrobWynik({ id: 'duzy', ile: 5000, podstawy });
  await strona.goto(`${adres}/#/automat/duzy`);
  await strona.locator('#tabela-konfiguracji [data-poz]').first().waitFor();
  warunek(await strona.locator('#tabela-konfiguracji [data-poz]').count() <= 60, 'z 5000 wierszy istnieją tylko te w oknie');
  const ms = await strona.evaluate(async () => {
    const ramka = document.querySelector('.wirtualna');
    const klatka = () => new Promise((t) => { requestAnimationFrame(() => requestAnimationFrame(t)); });
    const t0 = performance.now();
    for (let i = 1; i <= 20; i++) { ramka.scrollTop = (ramka.scrollHeight / 20) * i; await klatka(); }
    const przewijanie = (performance.now() - t0) / 20;
    const t1 = performance.now();
    document.querySelector('[data-sort="opis"]').click();
    await klatka();
    return { przewijanie, sortowanie: performance.now() - t1, koniec: ramka.scrollTop };
  });
  warunek(ms.przewijanie < 150 && ms.sortowanie < 1000, `5000 wierszy: skok przewijania ${Math.round(ms.przewijanie)} ms, sortowanie ${Math.round(ms.sortowanie)} ms`);
  await strona.evaluate(() => { const r = document.querySelector('.wirtualna'); r.scrollTop = r.scrollHeight; });
  await strona.locator('[data-poz="4999"]').waitFor();
  warunek(true, 'da się dojechać do ostatniego wiersza');
  await strona.selectOption('#konf-strategia', '3');
  await strona.locator('#ile-konfiguracji', { hasText: '93 z 5 000 konfiguracji' }).waitFor();
  warunek(true, 'filtr strategii przy wielu strategiach');
  await obraz(strona, 'automat-wynik-5000');
}

async function ustawienia(strona, { adres }, a) {
  const ostatni = async (co) => { await strona.waitForFunction(() => !document.querySelector('#uruchom-szukanie').disabled); return co(a.podglady.at(-1)); };
  const poZmianie = async (f) => { const n = a.podglady.length; await f(); for (let i = 0; i < 200 && a.podglady.length === n; i++) await strona.evaluate(() => new Promise(requestAnimationFrame)); };
  await strona.goto(`${adres}/#/automat/nowe/${S}`);
  await strona.reload();
  await strona.locator('#podglad-szukania strong').waitFor();
  await strona.click('#wiecej summary');
  await strona.locator('[data-os="sl"]').waitFor();
  const zegar = strona.locator('[data-os="sygnal.godzina"]');
  warunek(!await zegar.isChecked() && await strona.locator('[data-os="dni"]').isChecked() && await strona.locator('.os', { hasText: 'Zakres: początek' }).getByText('domyślnie wyłączone').isVisible(), 'oś, której szablon nie rusza, jest odznaczona i opisana');
  await poZmianie(() => zegar.check());
  warunek(await ostatni((z) => JSON.stringify(z.osie['sygnal.godzina']) === '[0,1]' && z.osie.dni.length === 3 && z.osie.sl.length === 4), 'taką oś da się włączyć, a reszta zostaje');
  await poZmianie(() => zegar.uncheck());
  warunek(await ostatni((z) => z.osie === null), 'po wyłączeniu dobiera znowu program');
  await strona.getByRole('button', { name: 'Wartości: SL' }).click();
  await poZmianie(() => strona.locator('.os', { hasText: 'SL' }).locator('.wartosci input').nth(1).uncheck());
  warunek(await ostatni((z) => JSON.stringify(z.osie.sl) === '[0,2,3]' && z.osie.tp.length === 4 && !('sygnal.godzina' in z.osie)), 'odznaczona wartość nie idzie do zlecenia, reszta zostaje');
  warunek(await strona.evaluate(() => document.activeElement.type) === 'checkbox', 'odpowiedź programu nie zabiera fokusu z pola');
  await poZmianie(() => strona.locator('[data-os="dni"]').uncheck());
  warunek(await ostatni((z) => !('dni' in z.osie)), 'całą pozycję odznacza jedno kliknięcie');
  await poZmianie(() => strona.click('#osie-domyslne'));
  warunek(await ostatni((z) => z.osie === null) && !await zegar.isChecked() && await strona.locator('[data-os="dni"]').isChecked(), '„Przywróć domyślne wartości” wraca do doboru przez program');
  await poZmianie(() => strona.uncheck('#para-EURGBP'));
  await poZmianie(() => strona.check('#pary-osobno'));
  warunek(await ostatni((z) => z.pary.length === 4 && z.pary_osobno), 'pary i „każda para osobno” idą do zlecenia');
  await strona.locator('#podglad-szukania .uwaga').waitFor();
  await poZmianie(() => strona.fill('#godziny-przesiewu', '1,5'));
  warunek(await ostatni((z) => z.limit.minuty === 90), 'limit czasu w godzinach');
  await strona.fill('#godziny-przesiewu', '900');
  await strona.press('#godziny-przesiewu', 'Tab');
  warunek(await strona.locator('#uruchom-szukanie').isDisabled() && (await strona.innerText('#powod-szukania')).includes('Popraw'), 'zła liczba blokuje start i ma powód przy polu');
  await poZmianie(() => strona.fill('#godziny-przesiewu', ''));
  await obraz(strona, 'automat-wiecej-ustawien');
  warunek((await strona.innerText('#zmienione')).includes('zmienione: pary'), 'zwinięte ustawienia mówią, co jest zmienione');

  a.bladPodgladu = { blad: 'Przeszukiwanie potrzebuje co najmniej 4 lat: na jednych wybiera, na drugich sprawdza.', pole: 'do' };
  await strona.fill('#data-do', '31.12.2013');
  await strona.locator('#data-do-blad', { hasText: 'co najmniej 4 lat' }).waitFor();
  warunek(await strona.locator('#uruchom-szukanie').isDisabled(), 'powód od programu stoi przy właściwym polu');
  a.bladPodgladu = null;
  await poZmianie(() => strona.fill('#data-od', '03.01.2012'));
  warunek(await ostatni((z) => z.od === '2012-01-03') && !await strona.locator('#data-do-blad', { hasText: '4 lat' }).count(), 'poprawka w innym polu też zdejmuje powód od programu');
  await poZmianie(() => strona.fill('#data-od', '02.01.2012'));
  await poZmianie(() => strona.fill('#data-do', '31.12.2017'));
  a.bladPodgladu = (z) => (z.szablon === 'klocki' ? { blad: 'Ten szablon nie ma czego zmieniać w wybranych strategiach. Wybierz inny.', pole: 'szablon' } : null);
  await strona.check('#szablon-klocki');
  await strona.locator('#szablony', { hasText: 'nie ma czego zmieniać' }).waitFor();
  await poZmianie(() => strona.check('#szablon-ustawienia'));
  warunek(await ostatni((z) => z.szablon === 'ustawienia'), 'po wyborze innego szablonu powód znika i da się ruszyć');
  a.bladPodgladu = null;
  await strona.fill('#godziny-przesiewu', '900');
  await strona.press('#godziny-przesiewu', 'Tab');
  await strona.click('#wiecej summary');
  await strona.locator('#powod-szukania', { hasText: 'Popraw zaznaczone pola w „Więcej ustawień”.' }).waitFor();
  warunek(true, 'gdy złe pole jest zwinięte, powód mówi, gdzie go szukać');
  await strona.click('#wiecej summary');
  await poZmianie(() => strona.fill('#godziny-przesiewu', ''));

  await strona.fill('#nazwa-szablonu', 'Moje wyjścia');
  await strona.click('#zapisz-szablon');
  await strona.locator('#szablon-moj-1').waitFor();
  warunek(await strona.isChecked('#szablon-moj-1'), 'własny szablon jest od razu wybrany');
  await strona.reload();
  await strona.locator('#podglad-szukania strong').waitFor();
  warunek(await strona.isChecked('#szablon-moj-1') && await strona.isChecked('#pary-osobno') && !await strona.isChecked('#para-EURGBP'), 'ekran pamięta ostatni wybór');
  await strona.check('#szablon-wyjscia');
  await strona.click('#wiecej summary');
  await poZmianie(() => strona.uncheck('#pary-osobno'));
  await poZmianie(() => strona.check('#szablon-moj-1'));
  await strona.locator('#pary-osobno:checked').waitFor({ state: 'attached' });
  warunek(await fokusNa(strona) === 'szablon-moj-1', 'własny szablon przywraca też pary i limity, a fokus zostaje na nim');
  await strona.click('#usun-szablon-moj-1');
  await strona.click('dialog button.glowny');
  await strona.locator('#szablon-moj-1').waitFor({ state: 'detached' });
  warunek(await strona.isChecked('#szablon-ustawienia'), 'po usunięciu szablonu wraca domyślny');

  await strona.click('nav a[data-ekran="automat"]');
  await strona.locator('#wybrane-strategie', { hasText: 'Wszystkie' }).waitFor();
  warunek(await strona.isChecked('#ile-2000') && !await strona.isChecked('#pary-osobno'), 'wejście z menu ma własną pamięć: dalej „wszystko na noc”');
  await strona.click('#zmien-strategie');
  await strona.check('#strategie-wybrane');
  warunek((await strona.innerText('#powod-szukania')) === 'Zaznacz co najmniej jedną strategię.', 'bez strategii przycisk mówi, czego brakuje');
  await strona.fill('#szukaj-strategii', 'nie ma takiego słowa');
  await strona.getByText('Nic nie pasuje. Zmień szukane słowo.').waitFor();
  await strona.fill('#szukaj-strategii', 'wybicie');
  await poZmianie(() => strona.click('#zaznacz-widoczne'));
  warunek(await ostatni((z) => z.strategie.length >= 2), '„Zaznacz widoczne” wybiera całą grupę naraz');
  await obraz(strona, 'automat-wybor-strategii');
  await poZmianie(() => strona.check('#strategie-wszystkie'));
}

/** What the program remembers can be older than the strategies, and a search can have begun before. */
async function nieaktualne(strona, { adres, api }, a) {
  const odPamieci = async (x) => {
    await pustaKarta(strona);
    await zapamietaj(api, { automat: null, automat_jedna: null, ...x });
  };
  await odPamieci({ automat: { strategie: ['nie-ma-takiej', S], limit: { konfiguracje: 500, minuty: null } } });
  await strona.goto(`${adres}/#/automat`);
  await strona.locator('#brakuje-strategii', { hasText: 'Jednej strategii' }).waitFor();
  warunek(!(await strona.innerText('#wybrane-strategie')).startsWith('Wszystkie'), 'usunięta strategia nie zamienia wyboru we „wszystkie”');
  await odPamieci({ automat: { strategie: ['nie-ma-takiej'] } });
  await strona.goto(`${adres}/#/automat`);
  await strona.locator('#brakuje-strategii', { hasText: 'Zaznacz inne.' }).waitFor();
  warunek(await strona.locator('#uruchom-szukanie').isDisabled(), 'bez żadnej z zapamiętanych strategii start czeka na wybór');
  await odPamieci({ automat_jedna: { osie: { 'sygnal.okres': [9] } } });
  a.bladPodgladu = (z) => (z.osie ? { blad: 'Lista wartości jest już inna.', pole: 'osie' } : null);
  await strona.goto(`${adres}/#/automat/nowe/${S}`);
  await strona.locator('#podglad-szukania strong').waitFor();
  warunek((await strona.innerText('#dodano')).includes('wróciły domyślne') && a.podglady.at(-1).osie === null, 'nieaktualny wybór wartości nie blokuje startu');
  a.bladPodgladu = null;
  const id = a.dodaj({ ...DOMYSLNE }, 'Wznowione');
  Object.assign(a.pozycje.find((p) => p.id === id), { stan: 'czeka', etap: 'Przesiew', policzone: 800 });
  await wiersz(strona, 'Wznowione').getByText('Czeka na swoją kolej, policzono 800 z 2 000.').waitFor();
  warunek(await wiersz(strona, 'Wznowione').locator('button', { hasText: 'Wstrzymaj' }).isVisible(), 'rozpoczęte i czekające da się wstrzymać (usunąć już nie)');
  const odNowa = 'Ceny albo zasady liczenia zmieniły się w czasie przerwy, więc liczenie zaczęło się od nowa.';
  Object.assign(a.pozycje.find((p) => p.id === id), { komunikat: odNowa });
  await wiersz(strona, 'Wznowione').getByText(`Czeka na swoją kolej, policzono 800 z 2 000. ${odNowa}`).waitFor({ timeout: 5000 });
  Object.assign(a.pozycje.find((p) => p.id === id), { stan: 'trwa', policzone: 40, zostalo_s: 360 });
  await wiersz(strona, 'Wznowione').getByText(`Przesiew: 40 z 2 000 · zostało ok. 6 min. ${odNowa}`).waitFor({ timeout: 5000 });
  warunek(true, 'gdy liczenie ruszyło od nowa, kolejka mówi dlaczego');
  await obraz(strona, 'automat-od-nowa');
  Object.assign(a.pozycje.find((p) => p.id === id), { stan: 'blad', komunikat: 'Na dysku zabrakło miejsca.' });
  await wiersz(strona, 'Wznowione').locator('button', { hasText: 'Spróbuj ponownie' }).waitFor();
  warunek(await wiersz(strona, 'Wznowione').getByText('Na dysku zabrakło miejsca.').isVisible(), 'błąd w kolejce ma powód i wyjście');
  await obraz(strona, 'automat-blad-w-kolejce');
  a.pozycje = a.pozycje.filter((p) => p.id !== id);
  a.praca = null;
  await odPamieci({});
}

/** Chosen values go to the program as numbers, and a number means something only in one strategy as it was then. */
async function cudzeWartosci(strona, { adres, api }, a) {
  await pustaKarta(strona);
  await zapamietaj(api, { automat: null, automat_jedna: null });
  const sl = (wartosci) => OSIE.map((o) => (o.klucz === 'sl' ? { ...o, wartosci } : o));
  a.osie = (z) => (z.strategie[0] === S2 ? sl(['2 × ATR', '3 × ATR', '4 × ATR', '6 × ATR']) : OSIE);
  const SL = '{"sl":[0,1,2,3]}';
  const ostatni = () => JSON.stringify(a.podglady.at(-1).osie);
  const uwaga = strona.locator('#dodano', { hasText: 'nie pasują do tej strategii, więc wróciły domyślne' });
  const otworz = async (co) => {
    const n = a.podglady.length;
    await strona.goto(`${adres}/#/strategie/${S}`);
    await strona.goto(`${adres}/#/automat${co}`);
    while (a.podglady.length === n) await strona.waitForTimeout(50);
    await strona.locator('#podglad-szukania strong').waitFor();
  };
  const samSl = async () => {
    await strona.check('#szablon-wyjscia');
    await strona.locator('#wiecej').evaluate((d) => { d.open = true; });
    for (const o of ['sygnal.okres', 'tp', 'dni']) await strona.locator(`[data-os="${o}"]`).uncheck();
    for (let i = 0; i < 100 && ostatni() !== SL; i++) await strona.waitForTimeout(50);
    warunek(ostatni() === SL, 'zostaje sam SL');
  };
  const saDomyslne = async (co) => {
    await uwaga.waitFor({ timeout: 5000 });
    await strona.locator('[data-os="tp"]:checked').waitFor({ state: 'attached', timeout: 5000 });
    warunek(ostatni() === 'null' && await strona.isChecked('#szablon-wyjscia') && !(await strona.innerText('#zmienione')).includes('wartości'), co);
  };

  await otworz(`/nowe/${S}`);
  await samSl();
  await otworz(`/nowe/${S}`);
  warunek(ostatni() === SL && !await strona.innerText('#dodano'), 'przy tej samej strategii wybór wartości wraca, bez uwag');
  await otworz(`/nowe/${S2}`);
  await saDomyslne('wartości jednej strategii nie przechodzą na drugą: wracają domyślne, szablon zostaje');
  await obraz(strona, 'automat-cudze-wartosci');

  await otworz(`/nowe/${S}`);
  await samSl();
  a.osie = () => sl(['1,5 × ATR', '2 × ATR', '3 × ATR', '4 × ATR']);
  await otworz(`/nowe/${S}`);
  await saDomyslne('po zmianie strategii te same numery znaczą co innego, więc też wracają domyślne');
  await samSl();
  a.osie = () => OSIE;
  await strona.goto(`${adres}/#/strategie/${S}`);
  const ile = a.zlecenia.length;
  await strona.goto(`${adres}/#/automat/nowe/${S}`);
  await strona.keyboard.press('Control+Enter'); // before the program has said what these numbers mean now
  await saDomyslne('start wciśnięty od razu też najpierw sprawdza wartości');
  warunek(a.zlecenia.length === ile, 'i nie uruchamia niczego, czego nie widać');

  await samSl();
  await strona.click('#uruchom-szukanie');
  await strona.locator('#dodano', { hasText: 'Dodano do kolejki' }).waitFor();
  let { id } = a.pozycje.at(-1);
  a.skoncz(id, { zlecenie: a.zlecenia.at(-1) });
  const powtorz = async () => {
    await strona.goto(`${adres}/#/automat/${id}`);
    const n = a.podglady.length;
    await strona.click('#powtorz-szukanie');
    while (a.podglady.length === n) await strona.waitForTimeout(50);
    await strona.locator('#podglad-szukania strong').waitFor();
  };
  await powtorz();
  warunek(ostatni() === SL && !await strona.innerText('#dodano'), '„Powtórz z tymi ustawieniami” przywraca też wybrane wartości');
  a.osie = () => sl(['1,5 × ATR', '2 × ATR', '3 × ATR', '4 × ATR']);
  await powtorz();
  await saDomyslne('„Powtórz” po zmianie strategii: wartości domyślne i zdanie dlaczego');
  // the user's template keeps the values itself, and the program writes them down in the order as numbers of the full list
  a.szablony.push({ id: 'moj-2', nazwa: 'Tylko SL', opis: 'Twój szablon', wlasny: true, zlecenie: { szablon: 'wyjscia' } });
  a.osie = (z) => (z.szablon === 'moj-2' ? OSIE.filter((o) => o.klucz === 'sl') : OSIE);
  await otworz(`/nowe/${S}`);
  await strona.check('#szablon-moj-2');
  await strona.click('#uruchom-szukanie');
  await strona.locator('#dodano', { hasText: 'Dodano do kolejki' }).waitFor();
  warunek(ostatni() === 'null', 'szablon z własnymi wartościami idzie do programu bez numerów');
  id = a.pozycje.at(-1).id;
  a.skoncz(id, { zlecenie: { ...a.zlecenia.at(-1), szablon: 'wyjscia', osie: JSON.parse(SL) } });
  await powtorz();
  warunek(ostatni() === SL && !await strona.innerText('#dodano'), '„Powtórz” przywraca też wartości z własnego szablonu');
  a.osie = () => OSIE;
  a.pozycje = a.pozycje.filter((p) => p.stan !== 'gotowe');
  a.szablony = [...SZABLONY];
  a.praca = null;
}

async function wlasneWartosci(strona, { adres, api }, a) {
  await pustaKarta(strona);
  await zapamietaj(api, { automat: null, automat_jedna: null });
  await strona.goto(`${adres}/#/automat`);
  const czytaj = (t) => strona.evaluate(async (x) => (await import('/js/liczby.js')).liczbyZTekstu(x), t);
  for (const [tekst, liczby] of [
    ['10 20 30', [10, 20, 30]], ['30, 10,20 ; 10', null], ['30, 10, 20; 10', [10, 20, 30]], ['1,5 2.5', [1.5, 2.5]], ['', []], ['10-50 co 10', [10, 20, 30, 40, 50]],
    ['1 – 2 co 0,25', [1, 1.25, 1.5, 1.75, 2]], ['0,1-0,5 co 0,1', [0.1, 0.2, 0.3, 0.4, 0.5]], ['5; 10-30 co 10; 100', [5, 10, 20, 30, 100]], ['10 do 25 co 10', [10, 20]],
    ['1-100 co 1', Array.from({ length: 100 }, (_, i) => i + 1)], ['1-101 co 1', null], ['50-10 co 10', null], ['10-50 co 0', null], ['10-50', null], ['abc', null],
  ]) {
    const w = await czytaj(tekst);
    if (tekst === '30, 10,20 ; 10') warunek(JSON.stringify(w.liczby) === '[10,10.2,30]' && !w.zle, 'przecinek w środku liczby to ułamek');
    else warunek(liczby ? !w.zle && JSON.stringify(w.liczby) === JSON.stringify(liczby) : Boolean(w.zle) && !w.liczby.length, `własne liczby: „${tekst}”`);
  }

  // the program counts steps from the smallest value: a swing goes 3, 5, 7
  const pasuje = (x, p) => x >= p.min && x <= p.maks && Math.abs((x - p.min) / p.krok - Math.round((x - p.min) / p.krok)) < 1e-6;
  const pola = (await api('klocki')).klocki.flatMap((k) => k.parametry.filter((p) => !p.opcje.length && typeof p.domyslna === 'number').map((p) => ({ ...p, skad: `${k.id}.${p.klucz}` })));
  const zle = [];
  for (const p of [{ min: 0.1, maks: 20, krok: 0.05, skad: 'SL' }, { min: 0, maks: 1, krok: 0.5, skad: 'próba' }, ...pola]) {
    const t = await strona.evaluate(async (x) => (await import('/js/liczby.js')).przyklad(x), p);
    const w = await czytaj(t.replace(/^np\. /, ''));
    if (w.zle || w.liczby.length < 2 || !w.liczby.every((x) => pasuje(x, p))) zle.push(`${p.skad}: ${t}`);
  }
  warunek(pola.length > 150 && !zle.length, `przykład w polu da się wpisać, sprawdzone ${pola.length} ustawień klocków${zle.length ? `; źle: ${zle.join(', ')}` : ''}`);

  const ostatni = () => a.podglady.at(-1);
  const az = async (f, co) => { for (let i = 0; i < 100 && !f(ostatni()); i++) await strona.waitForTimeout(50); warunek(f(ostatni()), co); };
  const os = (nazwa) => strona.locator('.os').filter({ has: strona.locator(`[data-os="${nazwa}"]`) });
  const pole = (nazwa) => strona.locator(`[data-droga="wlasne.${nazwa}"]`);
  const otworz = async (co) => {
    const n = a.podglady.length;
    await strona.goto(`${adres}/#/strategie/${S}`);
    await strona.goto(`${adres}/#/automat${co}`);
    while (a.podglady.length === n) await strona.waitForTimeout(50);
    await strona.locator('#podglad-szukania strong').waitFor();
    await strona.locator('#wiecej').evaluate((d) => { d.open = true; });
  };
  await otworz(`/nowe/${S}`);
  await strona.getByRole('button', { name: 'Wartości: SL' }).click();
  await strona.getByRole('button', { name: 'Wartości: Donchian: okres' }).click();
  warunek(await pole('sl').isVisible() && await pole('dni').count() === 0, 'pole na własne liczby jest tylko tam, gdzie wartość jest liczbą');
  warunek((await os('sl').innerText()).includes('Od 0,1 do 20, co 0,1 (× ATR)'), 'pod polem stoi, jakie liczby są dobre');
  await pole('sl').fill('2,5 5-7 co 1');
  await az((z) => JSON.stringify(z.wlasne) === '{"sl":[2.5,5,6,7]}' && z.osie === null, 'własne liczby dochodzą do tych z listy');
  warunek((await os('sl').locator('.os-gora').innerText()).includes('i jeszcze 3'), 'i widać je przy nazwie');
  await obraz(strona, 'automat-wlasne-wartosci');
  await os('sl').locator('.wartosci input[type=checkbox]').nth(0).uncheck();
  await az((z) => JSON.stringify(z.osie?.sl) === '[1,2,3]' && z.wlasne.sl.length === 4, 'odznaczenie wartości z listy zostawia własne');

  await pole('sygnal.okres').fill('10 dwa');
  warunek(await strona.locator('#uruchom-szukanie').isDisabled() && (await strona.innerText('#powod-szukania')).includes('własne wartości: Donchian: okres'), 'niezrozumiały wpis blokuje start, także bez wychodzenia z pola');
  const ile = a.zlecenia.length;
  await strona.keyboard.press('Control+Enter');
  await pole('sygnal.okres').blur();
  warunek(a.zlecenia.length === ile && (await os('sygnal.okres').innerText()).includes('Nie rozumiem „dwa”'), 'po wyjściu z pola jest zdanie, co jest źle');
  a.bladPodgladu = (z) => (z.wlasne['sygnal.okres']?.includes(1000) ? { blad: 'Donchian: okres: wpisz liczby od 2 do 500, co 1.', pole: 'wlasne.sygnal.okres' } : null);
  await pole('sygnal.okres').fill('1000');
  await os('sygnal.okres').getByText('wpisz liczby od 2 do 500').waitFor();
  warunek(await strona.locator('#uruchom-szukanie').isDisabled(), 'błąd od programu staje przy tym samym polu');
  await pole('sygnal.okres').fill('25');
  await az((z) => JSON.stringify(z.wlasne['sygnal.okres']) === '[25]', 'poprawiony wpis idzie do programu');
  a.bladPodgladu = null;
  await strona.locator('[data-os="sygnal.okres"]').click();
  await az((z) => !('sygnal.okres' in z.wlasne) && !('sygnal.okres' in z.osie), 'odznaczenie całej pozycji usuwa też własne liczby');
  warunek(await pole('sygnal.okres').inputValue() === '', 'i czyści pole');

  await otworz(`/nowe/${S}`);
  await strona.getByRole('button', { name: 'Wartości: SL' }).click();
  warunek(await pole('sl').inputValue() === '2,5 5 6 7' && ostatni().wlasne.sl.length === 4 && !await strona.innerText('#dodano'), 'po powrocie na ekran własne liczby są na miejscu');
  await strona.click('#uruchom-szukanie');
  await strona.locator('#dodano', { hasText: 'Dodano do kolejki' }).waitFor();
  const { id } = a.pozycje.at(-1);
  a.skoncz(id, { zlecenie: a.zlecenia.at(-1) });
  const powtorz = async (nr) => {
    await strona.goto(`${adres}/#/automat/${nr}`);
    const n = a.podglady.length;
    await strona.click('#powtorz-szukanie');
    while (a.podglady.length === n) await strona.waitForTimeout(50);
    await strona.locator('#podglad-szukania strong').waitFor();
  };
  await otworz(`/nowe/${S2}`);
  warunek(JSON.stringify(ostatni().wlasne) === '{}' && (await strona.innerText('#dodano')).includes('wróciły domyślne'), 'własne liczby jednej strategii nie przechodzą na drugą');
  await powtorz(id);
  warunek(JSON.stringify(ostatni().wlasne) === '{"sl":[2.5,5,6,7]}' && JSON.stringify(ostatni().osie.sl) === '[1,2,3]' && !await strona.innerText('#dodano'), '„Powtórz” przywraca własne liczby');

  // only own numbers, the list untouched: the program writes such an order down without the numbers of values
  await otworz(`/nowe/${S}`);
  await strona.click('#osie-domyslne');
  await az((z) => z.osie === null && JSON.stringify(z.wlasne) === '{}', '„Przywróć domyślne wartości” usuwa też własne liczby');
  await strona.getByRole('button', { name: 'Wartości: SL' }).click();
  await pole('sl').fill('8');
  await az((z) => z.osie === null && JSON.stringify(z.wlasne) === '{"sl":[8]}', 'sama własna liczba');
  await strona.click('#uruchom-szukanie');
  await strona.locator('#dodano', { hasText: 'Dodano do kolejki' }).waitFor();
  const drugie = a.pozycje.at(-1).id;
  a.skoncz(drugie, { zlecenie: a.zlecenia.at(-1) });
  await powtorz(drugie);
  warunek(JSON.stringify(ostatni().wlasne) === '{"sl":[8]}' && !await strona.innerText('#dodano'), '„Powtórz” działa też wtedy, gdy lista została domyślna');

  // the user's template brings its numbers, and they leave with it
  a.szablony.push({ id: 'moj-3', nazwa: 'Szeroki SL', opis: 'Twój szablon', wlasny: true, zlecenie: { szablon: 'wyjscia', wlasne: { sl: [9, 10] } } });
  await otworz(`/nowe/${S}`);
  await strona.check('#szablon-moj-3');
  await az((z) => z.szablon === 'moj-3' && JSON.stringify(z.wlasne) === '{"sl":[9,10]}', 'szablon przynosi własne liczby');
  await strona.check('#szablon-wyjscia');
  await az((z) => z.szablon === 'wyjscia' && JSON.stringify(z.wlasne) === '{}', 'inny szablon je zabiera');

  // nothing from the list of this axis, only the user's own numbers
  a.osie = (z) => (z.szablon === 'moj-3' ? OSIE.filter((o) => ['sl', 'tp'].includes(o.klucz)).map((o) => (o.klucz === 'sl' ? { ...o, wartosci: [] } : o)) : OSIE);
  await strona.check('#szablon-moj-3');
  await os('sl').getByText('SL · 9 × ATR, 10 × ATR').waitFor({ state: 'attached' });
  await strona.locator('#wiecej').evaluate((d) => { d.open = true; });
  warunek(await strona.isChecked('[data-os="sl"]') && !await strona.innerText('#dodano'), 'pozycję z samymi własnymi liczbami widać, z jednostką');
  await strona.uncheck('[data-os="sl"]');
  await az((z) => JSON.stringify(z.wlasne) === '{}', 'da się ją odznaczyć');
  await strona.check('[data-os="sl"]');
  await az((z) => JSON.stringify(z.wlasne) === '{"sl":[9,10]}', 'a zaznaczona wraca z liczbami z szablonu');
  await strona.click('#uruchom-szukanie');
  await strona.locator('#dodano', { hasText: 'Dodano do kolejki' }).waitFor();
  const trzecie = a.pozycje.at(-1).id;
  a.skoncz(trzecie, { zlecenie: { ...a.zlecenia.at(-1), szablon: 'wyjscia', osie: { tp: [0, 1, 2, 3] } } });
  await powtorz(trzecie);
  warunek(JSON.stringify(ostatni().wlasne) === '{"sl":[9,10]}' && !await strona.innerText('#dodano'), '„Powtórz” nie gubi ich, choć szablon zapisał je bez wartości z listy');
  a.osie = () => OSIE;
  a.szablony = [...SZABLONY];
  a.pozycje = a.pozycje.filter((p) => p.stan !== 'gotowe');
  a.praca = null;
}

/** A page without the stand-ins, for steps where it matters what the program itself says there is to choose from. */
async function bezAtrap(zAtrapami, { adres, api }) {
  const strona = await nowaStrona(zAtrapami.context().browser());
  await zapamietaj(api, { automat: null, automat_jedna: null });
  const os = (klucz) => strona.locator('.os').filter({ has: strona.locator(`[data-os="${klucz}"]`) });
  const pole = (klucz) => strona.locator(`[data-droga="wlasne.${klucz}"]`);
  const ile = strona.locator('#podglad-szukania .ile-szukania');
  const wartosci = (nazwa) => strona.getByRole('button', { name: `Wartości: ${nazwa}`, exact: true });
  /** What the program was asked after this step, and what it answered. */
  const poPodgladzie = async (krok) => {
    const odpowiedz = strona.waitForResponse((o) => o.url().endsWith('/api/szukanie/podglad'), { timeout: TEST_MS });
    await krok();
    const o = await odpowiedz;
    if (o.ok()) await ile.waitFor();
    await strona.locator('#wiecej').evaluate((d) => { d.open = true; });
    return { wlasne: JSON.stringify(o.request().postDataJSON().wlasne), mozliwych: (await o.json()).mozliwych };
  };
  const otworz = (co) => poPodgladzie(async () => { await strona.goto(`${adres}/#/strategie/${S}`); await strona.goto(`${adres}/#/automat${co}`); });
  const zamknij = async () => { await pustaKarta(strona); await zapamietaj(api, { automat: null, automat_jedna: null }); await strona.context().close(); };
  return { strona, os, pole, wartosci, poPodgladzie, otworz, zamknij };
}

/** Nothing from the list of an axis, only the user's own numbers: the template does what the screen did. */
async function szablonZWlasnymi(zAtrapami, serwer) {
  const { strona, os, pole, wartosci, poPodgladzie, otworz, zamknij } = await bezAtrap(zAtrapami, serwer);
  await otworz(`/nowe/${S}`);
  await poPodgladzie(() => strona.check('#szablon-wyjscia'));
  await poPodgladzie(() => strona.uncheck('[data-os="sl"]'));
  await wartosci('Stop loss').click();
  const { mozliwych } = await poPodgladzie(() => pole('sl').fill('1,25 1,75'));
  const taSama = async (o, co) => {
    const widac = await os('sl').locator('.os-gora label').innerText({ timeout: 2000 }).catch(() => 'nie ma pozycji Stop loss');
    warunek(widac.includes('Stop loss · 1,25 × ATR(14), 1,75 × ATR(14)') && o.mozliwych === mozliwych && o.wlasne === '{"sl":[1.25,1.75]}' && !await strona.innerText('#dodano'), `${co}: ${widac}, ${o.mozliwych} z ${mozliwych}`);
  };
  await strona.fill('#nazwa-szablonu', 'Moje SL');
  await taSama(await poPodgladzie(() => strona.click('#zapisz-szablon')), 'po zapisaniu szablonu ekran i zlecenie są takie same');
  await poPodgladzie(() => strona.check('#szablon-ustawienia'));
  await taSama(await poPodgladzie(() => strona.check('#szablon-moje-sl')), 'szablon wybrany z listy też');
  await zrzut(strona, 'automat-szablon-same-wlasne', true);
  await wartosci('Stop loss').click();
  await poPodgladzie(() => pole('sl').fill(''));
  const { wlasne } = await poPodgladzie(() => strona.keyboard.type('3'));
  warunek(await pole('sl').inputValue() === '3' && wlasne === '{"sl":[3]}', 'wyczyszczone pole zostaje na ekranie i pod palcami');

  await otworz('');
  await strona.click('#zmien-strategie');
  await strona.check('#strategie-wybrane');
  for (const x of [S, S2]) await poPodgladzie(() => strona.check(`[id="strategia-${x}"]`));
  await poPodgladzie(() => strona.check('#szablon-moje-sl'));
  await strona.locator('#podglad-szukania .uwaga', { hasText: 'Własne liczby z szablonu, użyte tam, gdzie pasują: Stop loss 1,25 × ATR(14), 1,75 × ATR(14).' }).waitFor();
  warunek(true, 'przy wielu strategiach zdanie mówi, co dokłada szablon');
  await zrzut(strona, 'automat-szablon-wiele-strategii', true);
  await zamknij();
  await serwer.api('szukanie/szablony/moje-sl', undefined, 'DELETE');
}

/** The hours typed in the strategy stay until the user asks for others. */
async function godzinyStrategii(zAtrapami, serwer) {
  const { strona, os, poPodgladzie, zamknij } = await bezAtrap(zAtrapami, serwer);
  const podpis = (klucz) => os(klucz).locator('.os-gora label').innerText();
  await poPodgladzie(() => strona.goto(`${serwer.adres}/#/automat/nowe/5.3-rsi-na-wsparciu`));
  await poPodgladzie(() => strona.check('#szablon-wszystko'));
  warunek(!await strona.isChecked('[data-os="godziny"]') && await strona.isChecked('[data-os="dni"]') && /zostają godziny ze strategii/.test(await podpis('godziny')), `Automat zostawia godziny strategii i mówi o tym: ${await podpis('godziny')}`);
  await os('godziny').scrollIntoViewIfNeeded();
  await zrzut(strona, 'automat-godziny-strategii');
  const bez = await strona.textContent('#podglad-szukania .ile-szukania');
  const { mozliwych } = await poPodgladzie(() => strona.check('[data-os="godziny"]'));
  warunek(!/zostają/.test(await podpis('godziny')), 'zaznaczone godziny program sprawdza');
  const po = await poPodgladzie(() => strona.uncheck('[data-os="godziny"]'));
  warunek(po.mozliwych < mozliwych && /zostają godziny ze strategii/.test(await podpis('godziny')) && bez === await strona.textContent('#podglad-szukania .ile-szukania'), 'odznaczone wracają do godzin strategii');
  await poPodgladzie(() => strona.check('#szablon-pora'));
  warunek(await strona.isChecked('[data-os="godziny"]') && await strona.isChecked('[data-os="dni"]'), 'szablon „Dopasuj godziny i dni” szuka innych, bo po to jest');
  await zamknij();
}

/** One wrong number is a mistake to correct, not a reason to forget the rest. */
async function zlaLiczbaPoPowrocie(zAtrapami, serwer) {
  const { strona, os, pole, wartosci, poPodgladzie, otworz, zamknij } = await bezAtrap(zAtrapami, serwer);
  await otworz(`/nowe/${S}`);
  await poPodgladzie(() => strona.check('#szablon-wyjscia'));
  await poPodgladzie(() => strona.uncheck('[data-os="zarzadzanie"]'));
  await wartosci('Stop loss').click();
  await wartosci('Take profit').click();
  await poPodgladzie(() => pole('sl').fill('1,25 1,75 2,25'));
  const sprawdz = async (co) => {
    await os('tp').getByText('wpisz liczby od 0,1 do 20, co 0,05').waitFor({ timeout: 5000 });
    warunek(await pole('tp').inputValue() === '1,07' && await pole('sl').inputValue() === '1,25 1,75 2,25' && !await strona.isChecked('[data-os="zarzadzanie"]') && !await strona.innerText('#dodano'), `zła liczba zostaje przy swoim polu, a reszta na miejscu: ${co}`);
    warunek(await strona.locator('#uruchom-szukanie').isDisabled(), 'start czeka na poprawienie');
  };
  await poPodgladzie(() => pole('tp').fill('1,07'));
  await sprawdz('zaraz po wpisaniu');
  await poPodgladzie(async () => { await strona.click('a[data-ekran="strategie"]'); await gotowe(strona, '**/#/strategie**'); await strona.goBack(); });
  await sprawdz('po powrocie na ekran');
  await poPodgladzie(() => strona.reload());
  await sprawdz('po odświeżeniu strony');
  await zrzut(strona, 'automat-zla-liczba-po-powrocie', true);
  await poPodgladzie(() => pole('tp').fill('1,1'));
  warunek(!await os('tp').locator('.blad-pola').count() && await strona.locator('#uruchom-szukanie').isEnabled(), 'poprawiona liczba od razu pozwala ruszyć');
  await poPodgladzie(() => pole('tp').fill('1,07'));
  await otworz(`/nowe/${S2}`);
  await strona.locator('#dodano', { hasText: 'nie pasują do tej strategii, więc wróciły domyślne' }).waitFor();
  warunek(await pole('tp').inputValue() === '' && await strona.isChecked('[data-os="zarzadzanie"]'), 'ale liczby jednej strategii dalej nie przechodzą na drugą');
  // everything turned off is a mistake that can be corrected only when the list is there
  for (const x = strona.locator('[data-os]:checked').first(); await x.count();) await x.uncheck();
  await otworz(`/nowe/${S2}`);
  await strona.getByText('Wybierz co najmniej jedną wartość do sprawdzenia.').first().waitFor();
  await poPodgladzie(() => strona.check('[data-os="tp"]', { timeout: 5000 }));
  warunek(await strona.locator('#uruchom-szukanie').isEnabled(), 'po odznaczeniu wszystkiego i powrocie jest z czego wybrać');
  await zamknij();
}

/** The list stands in the order of the program, whatever was hidden, shown or finished in between. */
async function kolejnosc(strona, { adres }, a) {
  const stare = a.pozycje;
  a.pozycje = [];
  for (const nazwa of ['Pierwsze', 'Drugie', 'Trzecie', 'Czwarte', 'Piąte', 'Szóste']) {
    const id = a.dodaj({ ...DOMYSLNE }, nazwa);
    if (a.pozycje.length <= 3) a.skoncz(id); else a.pozycje.at(-1).stan = 'wstrzymane';
  }
  a.praca = null;
  for (const i of [0, 1, 3]) a.pozycje[i].ukryte = true;
  await strona.goto(`${adres}/#/strategie/${S}`);
  await strona.goto(`${adres}/#/automat`);
  const nazwy = (lista) => strona.locator(`#${lista} [data-szukanie] strong`).allInnerTexts().then((x) => x.join(', '));
  const jest = async (gotowe_, czekaja, co) => warunek(await nazwy('gotowe-szukania') === gotowe_ && await nazwy('kolejka') === czekaja, `${co}: ${await nazwy('gotowe-szukania')}; ${await nazwy('kolejka')}`);
  await jest('Trzecie', 'Piąte, Szóste', 'bez ukrytych');
  await strona.evaluate(() => {
    window.przestawione = [];
    new MutationObserver((x) => window.przestawione.push(...x.flatMap((y) => [...y.addedNodes]).map((y) => y.querySelector('strong').textContent))).observe(document.getElementById('gotowe-szukania'), { childList: true });
  });
  await strona.check('#pokaz-ukryte-szukania');
  await jest('Trzecie, Drugie, Pierwsze', 'Czwarte, Piąte, Szóste', '„Pokaż ukryte” wstawia każde na jego miejsce');
  warunek(await strona.evaluate(() => window.przestawione.sort().join()) === 'Drugie,Pierwsze', 'i nie rusza tych, które już stały na liście');
  await wiersz(strona, 'Drugie').locator('button', { hasText: 'Przywróć' }).press('Enter');
  await wiersz(strona, 'Drugie').locator('button', { hasText: 'Ukryj' }).waitFor();
  warunek(await strona.evaluate(() => document.activeElement.closest('[data-szukanie]')?.querySelector('strong').textContent) === 'Drugie', 'po „Przywróć” fokus zostaje przy tym samym przeszukiwaniu');
  await strona.uncheck('#pokaz-ukryte-szukania');
  await jest('Trzecie, Drugie', 'Piąte, Szóste', 'przywrócone zostaje na swoim miejscu');
  await wiersz(strona, 'Piąte').locator('button', { hasText: 'Ukryj' }).focus();
  for (const i of [5, 4]) { // resumed by hand in the other order, so the older one ends later
    a.skoncz(a.pozycje[i].id);
    a.praca = null;
    await strona.locator('#gotowe-szukania', { hasText: a.pozycje[i].nazwa }).waitFor();
  }
  await jest('Szóste, Piąte, Trzecie, Drugie', '', 'skończone później nie wchodzi nad nowsze');
  warunek(await strona.evaluate(() => document.activeElement.closest('[data-szukanie]')?.querySelector('strong').textContent) === 'Piąte', 'a fokus idzie za nim');
  await strona.reload();
  await wiersz(strona, 'Szóste').waitFor();
  await jest('Szóste, Piąte, Trzecie, Drugie', '', 'po odświeżeniu kolejność jest ta sama');
  a.pozycje = stare;
}

/** What was chosen last and what is no longer there is said, not quietly replaced by something bigger. */
async function pustyWybor(strona, { adres, api }, a) {
  await pustaKarta(strona);
  await zapamietaj(api, { automat: null, automat_jedna: null });
  await strona.goto(`${adres}/#/automat`);
  await strona.click('#zmien-strategie');
  await strona.check('#strategie-wybrane');
  await strona.goto(`${adres}/#/strategie/${S}`);
  await strona.goto(`${adres}/#/automat`);
  warunek(await strona.innerText('#wybrane-strategie') === 'żadna' && await strona.isChecked('#strategie-wybrane'), '„Tylko zaznaczone” bez strategii nie wraca jako „Wszystkie”');
  warunek(await strona.locator('#uruchom-szukanie').isDisabled() && await strona.innerText('#powod-szukania') === 'Zaznacz co najmniej jedną strategię.', 'i start czeka na wybór');

  a.wyniki.dawny = zrobWynik({ id: 'dawny', zlecenie: { strategie: [S, S2], szablon: 'moj-usuniety' } });
  await strona.goto(`${adres}/#/automat/dawny`);
  await strona.click('#powtorz-szukanie');
  await strona.locator('#brak-szablonu', { hasText: 'Zapamiętanego szablonu nie ma już na liście. Zaznaczony jest „Po trochu wszystkiego”.' }).waitFor({ timeout: 5000 });
  warunek(await strona.isChecked('#szablon-wszystko'), 'po usunięciu szablonu „Powtórz” mówi, co jest zaznaczone zamiast niego');
  await obraz(strona, 'automat-brak-szablonu');
}

/** A key held down repeats itself, about thirty times a second. */
async function przytrzymane(strona, { adres }, a) {
  const trzymaj = async (klawisz) => {
    await strona.keyboard.down('Control');
    for (let i = 0; i < 20; i++) { await strona.keyboard.down(klawisz); await strona.waitForTimeout(60); }
    await strona.keyboard.up(klawisz);
    await strona.keyboard.up('Control');
    await strona.waitForTimeout(500);
  };
  await strona.goto(`${adres}/#/automat/nowe/${S}`);
  await strona.locator('#podglad-szukania strong').waitFor();
  const ile = a.zlecenia.length;
  await trzymaj('Enter');
  warunek(a.zlecenia.length === ile + 1, `przytrzymane Ctrl+Enter dodaje jedno przeszukiwanie (${a.zlecenia.length - ile})`);
  a.pozycje = a.pozycje.slice(0, -1);
  a.praca = null;
  await strona.reload();
  await strona.locator('#podglad-szukania strong').waitFor();
  const przed = a.zlecenia.length;
  await strona.focus('#uruchom-szukanie');
  for (let i = 0; i < 20; i++) { await strona.keyboard.down('Enter'); await strona.waitForTimeout(60); }
  await strona.keyboard.up('Enter');
  await strona.waitForTimeout(500);
  warunek(a.zlecenia.length === przed + 1, `przytrzymany Enter na przycisku dodaje jedno przeszukiwanie (${a.zlecenia.length - przed})`);
  a.pozycje = a.pozycje.slice(0, -1);
  a.praca = null;
  let zapisow = 0;
  const koniec = await zaklocaj(strona, 'POST', '/api/strategie', async (d) => { zapisow++; await d.fulfill({ json: { id: S } }); }, 99);
  await strona.goto(`${adres}/#/strategie/${S}`);
  await strona.locator('#nazwa').waitFor();
  await trzymaj('s');
  await koniec();
  warunek(zapisow === 1, `przytrzymane Ctrl+S zapisuje raz (${zapisow})`);
}

/** The trial mode has no years with wrong prices, so the dates of the real one are put in their place. */
async function bledneCeny(strona, { adres, api }) {
  await pustaKarta(strona);
  await zapamietaj(api, { automat: null, automat_jedna: null });
  const koniec = await zaklocaj(strona, 'GET', '/api/test', async (d) => {
    const x = await (await d.fetch()).json();
    await d.fulfill({ json: { ...x, zakres: { od: '2009-09-25', do: '2021-01-08', min: '2009-09-25', maks: '2023-12-24', skazone_od: '2021-01-07' } } });
  }, 9);
  await strona.goto(`${adres}/#/automat`);
  await strona.locator('#podglad-szukania strong').waitFor();
  const uwaga = strona.locator('#podglad-szukania .uwaga', { hasText: 'Od 07.01.2021 ceny u dostawcy mają błędy' });
  warunek(!await uwaga.count(), 'domyślny zakres kończy się przed błędnymi cenami, więc nie ma ostrzeżenia');
  await strona.click('#wiecej summary');
  await strona.fill('#data-do', '08.01.2021');
  await uwaga.waitFor({ timeout: 5000 });
  warunek((await uwaga.innerText()).includes('do sprawdzianu'), 'zakres z błędnymi cenami: ostrzeżenie mówi, że trafiają do sprawdzianu');
  await strona.click('#wiecej summary');
  await obraz(strona, 'automat-bledne-ceny');
  await strona.click('#wiecej summary');
  await strona.fill('#data-do', '07.01.2021');
  await uwaga.waitFor({ state: 'detached', timeout: 5000 });
  warunek(true, 'powrót do domyślnej daty zdejmuje ostrzeżenie');
  await koniec();
}

/** The result of a finalist says that it was picked out of many. */
async function zdanieWWyniku(strona, { adres, api }, a, wspolny) {
  const { wyniki } = await api('wyniki');
  const id = wyniki.at(-1)?.id ?? (await policz({ api }, S)).split('/')[2];
  await zaklocaj(strona, 'GET', `/api/wyniki/${id}`, async (d) => { const w = await (await d.fetch()).json(); await d.fulfill({ json: { ...w, szukanie: { id: wspolny.szukanie.split('/').pop(), konfiguracji: 500 } } }); }, 9);
  await strona.goto(`${adres}/#/wynik/${id}/0`);
  await strona.locator('#z-szukania', { hasText: 'Wybrana z 500 konfiguracji' }).waitFor();
  await strona.click('#z-szukania a');
  await strona.locator('#werdykt-szukania').waitFor();
  warunek(true, 'wynik finalisty mówi „Wybrana z 500 konfiguracji” i prowadzi do przeszukiwania');
}

/** 390 px and the dark look, with the keyboard alone. */
async function waskoIciemno(strona, { adres, api }, a, wspolny) {
  await pustaKarta(strona);
  await zapamietaj(api, { automat: null, automat_jedna: null });
  for (const [nazwa, width, height, colorScheme] of [['390', 390, 844, 'light'], ['390-ciemny', 390, 844, 'dark'], ['ciemny', 1366, 768, 'dark']]) {
    await strona.setViewportSize({ width, height });
    await strona.emulateMedia({ colorScheme });
    await strona.goto(`${adres}/#/automat`);
    await strona.locator('#podglad-szukania strong').waitFor({ timeout: CZEKAJ });
    await bezPrzewijania(strona, `Automat, ${nazwa}`);
    await obraz(strona, `automat-${nazwa}`);
    await strona.goto(`${adres}/#${wspolny.szukanie}`);
    await strona.locator('#tabela-konfiguracji [data-poz]').first().waitFor();
    await bezPrzewijania(strona, `wynik przeszukiwania, ${nazwa}`);
    if (width < 900) {
      const widac = await strona.locator('#tabela-konfiguracji thead th').evaluateAll((x) => x.filter((e) => e.offsetParent !== null).map((e) => e.innerText.replace(/ [▲▼]/, '')));
      warunek(!widac.includes('Trafność') && widac.includes('Średni wynik'), `wąska tabela nie zostawia trafności samej (${widac.join(', ')})`);
      await strona.locator('#tabela-konfiguracji [data-poz="2"]').click();
      await strona.locator('#jedna-konfiguracja').waitFor();
      await zrzut(strona, `automat-konfiguracja-${nazwa}`);
      await strona.keyboard.press('Escape');
    }
    await obraz(strona, `automat-wynik-${nazwa}`);
  }
  await strona.setViewportSize({ width: 1366, height: 768 });
  await strona.emulateMedia({ colorScheme: 'light' });

  // The same way without a mouse: Tab reaches the button, and the ring shows where one is.
  await strona.goto(`${adres}/#/automat`);
  await strona.locator('#podglad-szukania strong').waitFor({ timeout: CZEKAJ });
  let krokow = 0;
  while (await fokusNa(strona) !== 'uruchom-szukanie' && krokow++ < 60) await strona.keyboard.press('Tab');
  warunek(krokow < 60, `klawiszem Tab da się dojść do „Uruchom przeszukiwanie” (${krokow} kroków)`);
  warunek(await strona.evaluate(() => getComputedStyle(document.activeElement).outlineStyle) === 'solid', 'widać, gdzie stoi fokus');
  const bezNazwy = await strona.locator('main').evaluate((m) => [...m.querySelectorAll('input, select, button, progress')].filter((e) => !(e.labels?.length || e.getAttribute('aria-label') || e.textContent.trim())).map((e) => e.outerHTML.slice(0, 80)));
  warunek(!bezNazwy.length, `każde pole i przycisk ma nazwę dla czytnika ekranu ${bezNazwy.join('; ')}`);
}

module.exports = async ({ przegladarka, serwer, wspolny }) => {
  const strona = await nowaStrona(przegladarka);
  const a = ATRAPY ? await podstaw(strona) : null;
  await zapamietaj(serwer.api, { automat: null, automat_jedna: null });
  const wybrany = argument('--przypadek');
  const kroki = [drogaNaNoc, kolejka, drogaJednejStrategii, czytanieWyniku, ...(ATRAPY ? [wynikiInaczej, duzaTabela, ustawienia, nieaktualne, cudzeWartosci, wlasneWartosci, godzinyStrategii, kolejnosc, pustyWybor, przytrzymane, bledneCeny, zdanieWWyniku] : []), szablonZWlasnymi, zlaLiczbaPoPowrocie, waskoIciemno];
  if (a) { a.wyniki.gotowy = zrobWynik({ id: 'gotowy' }); wspolny.szukanie = '/automat/gotowy'; }
  for (const f of kroki) {
    if (wybrany && wybrany !== f.name) continue;
    console.log(`-- ${f.name}`);
    try { await f(strona, serwer, a, wspolny); } catch (e) {
      bledy.push(`${f.name}: ${e.stack || e.message}`);
      await zrzut(strona, `blad-${f.name}`).catch(() => {});
      await strona.goto('about:blank');
    }
  }
  await gotowe(strona).catch(() => {});
  await strona.context().close();
};
Object.assign(module.exports, { ATRAPY, podstaw, zrobWynik });
