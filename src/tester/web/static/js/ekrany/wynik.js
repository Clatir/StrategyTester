import { pobierz, wyslij, wyslijPlik } from '../api.js';
import { el, wymien, potwierdz, laduje } from '../dom.js';
import { liczba, r, procent, przedzial, okres, chwila, transakcji, prob, odmien } from '../format.js';
import { krzywe, slupki, przedzialObraz, osPrzedzialu, zakresOsi, liniaSpreadow } from '../wykresy.js';
import { listaTransakcji } from './transakcje.js';

export const ZNAKI = { 'Brak przewagi': 'brak', 'Obiecująca': 'dobry', 'Potwierdzona w sejfie': 'dobry' };
export const znak = (w) => el('span', { class: `znak ${ZNAKI[w] || ''}`, 'aria-hidden': 'true' });
export const opisDanych = (d) => (d === 'syntetyczne' ? 'sztuczne ceny (tryb próbny)' : 'ceny z EODHD');
const ROLE = { kontekst: 'Kontekst', sygnal: 'Sygnał', potwierdzenie: 'Potwierdzenie' };

export async function pokaz(miejsce, [id, nr = '0'], ctx) {
  if (!id) return lista(miejsce);
  return jeden(miejsce, id, Number(nr), ctx);
}

async function lista(miejsce) {
  wymien(miejsce, laduje('listę wyników'));
  const wyniki = await pobierz('/api/wyniki');
  const blad = el('p', { class: 'blad', role: 'alert' });
  const plik = el('input', { type: 'file', accept: '.json,application/json', class: 'sr', tabindex: -1, id: 'plik-wyniku', 'aria-label': 'Plik z wynikiem' });
  plik.addEventListener('change', async () => {
    const f = plik.files[0];
    plik.value = '';
    if (!f) return;
    blad.textContent = '';
    try {
      const o = await wyslijPlik('/api/wyniki/plik', await f.text());
      location.hash = `#/wynik/${o.id}/0`;
    } catch (e) { blad.textContent = e.message; }
  });
  wymien(miejsce,
    el('h1', {}, 'Wyniki'),
    el('p', {}, el('button', { type: 'button', onclick: () => plik.click() }, 'Otwórz wynik z pliku'), plik),
    blad,
    wyniki.length
      ? el('div', { class: 'blok przewijane' }, el('table', {},
        el('thead', {}, el('tr', {}, ['Kiedy', 'Strategia', 'Werdykt', 'Transakcji', 'Średnio', 'Przedział 95%', 'Zakres', 'Pary', 'Prób'].map((n, i) => el('th', { scope: 'col', class: [3, 4, 8].includes(i) ? 'l' : null }, n)))),
        el('tbody', {}, wyniki.flatMap((w) => w.strategie.map((s, i) => el('tr', {},
          el('td', {}, chwila(w.kiedy)),
          el('td', {}, el('a', { href: `#/wynik/${w.id}/${i}` }, s.nazwa), s.warianty > 1 ? el('span', { class: 'cichy maly' }, ` · wariantów: ${s.warianty - 1}`) : null),
          el('td', { style: 'white-space:nowrap' }, znak(s.werdykt), s.werdykt),
          el('td', { class: 'l' }, liczba(s.n)),
          el('td', { class: 'l' }, r(s.srednia)),
          el('td', {}, przedzial(s.przedzial.od, s.przedzial.do)),
          el('td', { style: 'white-space:nowrap' }, okres(...w.okna)),
          el('td', {}, w.zakres.pary.length === 5 ? 'wszystkie' : w.zakres.pary.join(', '), w.dane === 'syntetyczne' ? el('div', { class: 'cichy maly' }, 'sztuczne ceny') : null),
          el('td', { class: 'l' }, liczba(w.proby))))))))
      : el('p', { class: 'pusto' }, 'Nie ma jeszcze żadnego wyniku. ', el('a', { href: '#/test' }, 'Uruchom test'), ' albo otwórz wynik z pliku.'));
  return {};
}

function miara(nazwa, wartosc, objasnienie, klasa) {
  return el('div', { class: klasa }, el('dt', {}, nazwa), el('dd', {}, el('span', { class: 'wartosc' }, wartosc), el('span', { class: 'objasnienie' }, objasnienie)));
}

function zdanieWerdyktu(s) {
  if (s.werdykt === 'Obiecująca' && !s.powody.length) return 'Obiecująca: spełniła wszystkie warunki protokołu. To opis przeszłości, nie obietnica.';
  if (s.werdykt === 'Potwierdzona w sejfie') return 'Potwierdzona w sejfie: wynik z ostatnich trzech lat zmieścił się w przedziale z testu. To nadal nie jest obietnica.';
  return `${s.werdykt}: ${s.powody.join('; ')}.`;
}

function miary(s, w) {
  return el('dl', { class: 'miary' },
    miara('Średni wynik na transakcję', r(s.srednia), `Przedział 95%: ${przedzial(s.przedzial.od, s.przedzial.do)}. Tyle mógłby wyjść przy innym układzie tygodni.`, 'glowna'),
    miara('Suma', r(s.suma, 1), 'Wszystkie transakcje razem. 1 R to kwota ryzykowana w jednej transakcji (od wejścia do SL).'),
    miara('Największe obsunięcie', r(s.n ? -s.obsuniecie : null, 1), 'Największy spadek od dotychczasowego szczytu krzywej.'),
    miara('Trafność', s.n ? `${procent(s.trafne * 100)} przy średnio ${r(s.srednia)}` : '–', 'Jaka część transakcji skończyła się plusem. Bez średniego wyniku niewiele mówi.', 'mniejsza'),
    miara('Lepsza od losowych strategii', s.losowe.lepsza_od === null ? '–' : `od ${procent(s.losowe.lepsza_od)}`,
      `Porównanie z ${liczba(w.ile_losowych)} strategiami, które wchodzą w przypadkowych chwilach (średnio ${r(s.losowe.srednia)}). Potrzeba 95%.`),
    miara('p po poprawce Holma', s.n ? liczba(s.p_holm, 3) : '–',
      `Jak łatwo o taki wynik bez żadnej przewagi, gdy badano ${liczba(w.rodzina)} ${odmien(w.rodzina, 'strategię', 'strategie', 'strategii')}. Im mniej, tym lepiej; próg to 0,05.`),
    miara('DSR (Deflated Sharpe Ratio)', liczba(s.dsr, 2), 'Od 0 do 1. Uwzględnia liczbę prób: im bliżej 1, tym mniej to wygląda na szczęśliwy traf.'));
}

function wklad(s) {
  if (!s.wklad.length) return el('p', { class: 'cichy' }, 'Ten wynik nie ma policzonego wkładu klocków.');
  const os = zakresOsi(s.wklad.map((k) => k.roznica));
  return el('div', { class: 'przewijane' }, el('table', {},
    el('thead', {}, el('tr', {},
      el('th', { scope: 'col' }, 'Klocek'),
      el('th', { scope: 'col', class: 'l' }, 'Bez niego'),
      el('th', { scope: 'col', style: 'width:32%;min-width:11rem' }, 'Różnica z przedziałem 95%', osPrzedzialu(os)),
      el('th', { scope: 'col', class: 'l' }, 'Różnica'),
      el('th', { scope: 'col' }, 'Ocena'))),
    el('tbody', {}, s.wklad.map((k) => {
      const nazwa = (k.rola === 'sygnal' ? s.definicja.sygnal : s.definicja[k.rola].find((x) => x.klocek === k.klocek && x.interwal === k.interwal));
      return el('tr', {},
        el('td', {}, `${ROLE[k.rola]} ${k.interwal}: ${ctxNazwy.get(nazwa?.klocek || k.klocek) || k.klocek}`,
          k.losowo ? el('div', { class: 'cichy maly' }, 'porównanie z losowymi chwilami wejścia') : null),
        el('td', { class: 'l' }, r(k.bez_srednia), el('div', { class: 'cichy maly' }, transakcji(k.bez_n))),
        el('td', {}, przedzialObraz(k.roznica, os)),
        el('td', { class: 'l' }, r(k.roznica.srednia), el('div', { class: 'cichy maly' }, przedzial(k.roznica.od, k.roznica.do))),
        el('td', {}, k.ocena));
    }))));
}

let ctxNazwy = new Map();

function podzial(s) {
  if (!s.n) return el('p', { class: 'cichy' }, 'Nie było transakcji, więc nie ma czego dzielić.');
  const p = s.podzial;
  const jak = (nazwa, grupy, naglowek) => el('div', {}, el('h3', {}, naglowek), slupki(grupy, { opis: `Średni wynik w R: ${naglowek}` }),
    el('details', {}, el('summary', { class: 'maly' }, 'Pokaż liczby'), el('div', { class: 'przewijane' }, el('table', {},
      el('thead', {}, el('tr', {}, [nazwa, 'Transakcji', 'Średnio', 'Razem'].map((n, i) => el('th', { scope: 'col', class: i ? 'l' : null }, n)))),
      el('tbody', {}, grupy.filter((g) => g.n).map((g) => el('tr', {}, el('td', {}, g.etykieta), el('td', { class: 'l' }, liczba(g.n)), el('td', { class: 'l' }, r(g.srednia)), el('td', { class: 'l' }, r(g.suma, 1)))))))));
  const godziny = Array.from({ length: 24 }, (_, h) => {
    const g = p.godzina.find((x) => x.grupa === h);
    return { n: 0, ...g, etykieta: `${String(h).padStart(2, '0')}:00`, krotka: String(h) };
  });
  const nazwane = (grupy) => grupy.map((g) => ({ ...g, etykieta: String(g.grupa) }));
  return [
    el('p', { class: 'maly cichy' }, 'Słupek to średni wynik na transakcję: w górę od zera zysk, w dół strata. Pod słupkiem liczba transakcji. Małe grupy mówią bardzo mało.'),
    el('div', { class: 'trzy' }, jak('Rok', nazwane(p.rok), 'Lata'), jak('Para', nazwane(p.para), 'Pary'), jak('Kierunek', nazwane(p.kierunek), 'Kierunek')),
    jak('Godzina', godziny, 'Godzina wejścia (czas nowojorski)'),
  ];
}

function koszty(s) {
  const k = s.koszty;
  const prog = k.prog_spreadu;
  const proguTekst = !prog ? '–' : prog.razy === 0 ? 'traci nawet bez spreadu' : prog.wiecej ? `zarabia jeszcze przy × ${liczba(prog.razy, 0, 1)}` : `× ${liczba(prog.razy, 0, 2)} założonego`;
  const sr = k.srednio_w_r;
  return [
    el('dl', { class: 'miary', style: 'border:0;margin-top:0;padding:0' },
      miara('Przy kosztach większych o połowę', r(k.razy_1_5), 'Spread, poślizg i swap razy 1,5. Do werdyktu wynik musi zostać powyżej zera.'),
      miara('Spread, przy którym przestaje zarabiać', proguTekst, 'Wielokrotność spreadu założonego dla każdej pary.'),
      miara('Bez kosztów (tylko do porównania)', r(k.bez), 'Tego wyniku nie da się osiągnąć na rynku. Pokazuje, ile zabierają koszty.', 'mniejsza'),
      miara('Koszt jednej transakcji', sr ? r(sr.spread + sr.poslizg + sr.swap).replace('+', '') : '–', sr ? `Średnio: spread ${liczba(sr.spread, 2)} R, poślizg ${liczba(sr.poslizg, 2)} R, swap ${liczba(sr.swap, 2)} R.` : 'Nie było transakcji.', 'mniejsza')),
    k.spready ? [el('h3', { style: 'margin-top:1rem' }, 'Średni wynik przy różnych spreadach'), liniaSpreadow(k.spready, { opis: 'Średni wynik w R przy wielokrotnościach założonego spreadu' })] : null,
  ];
}

function okna(s) {
  const wiele = s.warianty.length > 1;
  const suma = (o) => Object.entries(o).filter(([, v]) => v).map(([k, v]) => `${k}: ${liczba(v)}`).join(', ') || 'nic';
  const th = (n, l) => el('th', { scope: 'col', class: l ? 'l' : null }, n);
  return [
    wiele
      ? [el('p', { class: 'maly cichy' }, 'W każdym oknie program bierze wariant, który był najlepszy wcześniej. Wynik strategii to tylko transakcje z okien testu.'),
        el('div', { class: 'przewijane' }, el('table', {},
          el('thead', {}, el('tr', {}, th('Okno testu'), th('Wybrany wariant'), th('Nauka: transakcji', 1), th('Nauka: średnio', 1), th('Test: transakcji', 1), th('Test: średnio', 1))),
          el('tbody', {}, s.okna.map((o) => el('tr', {}, el('td', {}, okres(o.od, o.do)), el('td', {}, o.opis),
            el('td', { class: 'l' }, liczba(o.nauka_n)), el('td', { class: 'l' }, r(o.nauka_srednia)), el('td', { class: 'l' }, liczba(o.n)), el('td', { class: 'l' }, r(o.srednia)))))))]
      : el('p', {}, 'Strategia bez wariantów: nie było czego wybierać, więc cały zakres jest testem.'),
    el('h3', { style: 'margin-top:1rem' }, wiele ? 'Warianty na całym zakresie' : 'Od sygnału do transakcji'),
    el('div', { class: 'przewijane' }, el('table', {},
      el('thead', {}, el('tr', {}, th('Wariant'), th('Transakcji', 1), th('Średnio', 1), th('Droga od sygnału'), th('Zlecenia, które nie stały się transakcją'))),
      el('tbody', {}, s.warianty.map((v, i) => el('tr', {}, el('td', {}, v.opis, wiele && i === s.koncowy ? el('div', { class: 'cichy maly' }, 'ta wersja poszłaby do sejfu') : null),
        el('td', { class: 'l' }, liczba(v.n)), el('td', { class: 'l' }, r(v.srednia)), el('td', { class: 'maly' }, suma(v.lejek)),
        el('td', { class: 'maly' }, suma(v.odrzucone), v.otwarte ? `, otwarte na końcu danych: ${liczba(v.otwarte)}` : '')))))),
  ];
}

function zalozenia(w, s) {
  const k = w.koszty;
  const g = s.definicja.godziny;
  const poz = (t, d) => el('div', {}, el('dt', {}, t), el('dd', {}, d));
  return el('aside', { class: 'blok zalozenia', 'aria-label': 'Założenia' },
    el('h2', {}, 'Założenia'),
    el('dl', {},
      poz('Dane', opisDanych(w.dane)),
      poz('Zakres danych', okres(w.zakres.od, w.zakres.do)),
      poz('Wynik liczony od', okres(w.okna[0][0], w.okna.at(-1)[1])),
      poz('Pary', w.zakres.pary.join(', ')),
      poz('Spread, pipsy', w.zakres.pary.map((p) => `${p} ${liczba(k.spread[p], 0, 2)}`).join(', ')),
      poz('Poślizg i swap', `poślizg ${liczba(k.poslizg, 0, 2)} pipsa, swap ${liczba(k.swap, 0, 2)} pipsa za noc (w środę × 3)`),
      poz('Około 17:00 NY', `bez wejść, spread × ${liczba(k.mnoznik_1700, 0, 1)}`),
      poz('Ceny ze świec M1', k.wykres === 'mid' ? 'środek widełek (mid)' : 'bid'),
      poz('SL i TP w jednej świecy M1', 'liczone jako strata'),
      poz('Godziny wejścia (NY)', g.length ? g.map((x) => x.join('–')).join(' i ') : 'cała doba'),
      poz('Koniec pozycji', 'najpóźniej piątek 16:00 NY'),
      poz('Policzono', `${chwila(w.kiedy)}, ziarno ${w.ziarno}, wersja zasad ${w.kod}`)),
    el('p', { class: 'maly cichy' }, 'Koszty to założenia, a nie dane brokera. Wynik z przeszłości niczego nie obiecuje.'));
}

async function jeden(miejsce, id, nr, ctx) {
  wymien(miejsce, laduje('wynik'));
  const [w, klocki] = await Promise.all([pobierz(`/api/wyniki/${encodeURIComponent(id)}`), pobierz('/api/klocki')]);
  ctxNazwy = new Map(klocki.klocki.map((k) => [k.id, k.nazwa]));
  const s = w.strategie[nr];
  if (!s) throw new Error('Nie ma takiej strategii w tym wyniku.');
  const adres = `/api/wyniki/${encodeURIComponent(id)}/${nr}`;
  const transakcjeMiejsce = el('div', {}, laduje('transakcje'));
  const krzywaMiejsce = el('div', {}, laduje('krzywą'));
  const bladSejfu = el('p', { class: 'blad', role: 'alert' });
  let sejfOd = null;

  const sejf = () => {
    if (s.sejf) {
      const x = s.sejf;
      return el('section', { class: 'blok', id: 'sejf', 'aria-label': 'Sejf' }, el('h2', {}, 'Wynik z sejfu'),
        el('p', {}, `${okres(w.sejf.od, w.sejf.do)}: dane, których test wcześniej nie widział.`),
        el('dl', { class: 'miary' }, miara('Transakcji', liczba(x.n), 'W sejfie.'), miara('Średnio', r(x.srednia), `Przedział 95%: ${przedzial(x.od, x.do)}.`),
          miara('Suma', r(x.suma, 1), 'Razem w sejfie.'), miara('Największe obsunięcie', r(-x.obsuniecie, 1), 'Spadek od szczytu w sejfie.')));
    }
    if (s.werdykt !== 'Obiecująca' || !w.sejf_mozliwy) return null;
    const guzik = el('button', {
      type: 'button', class: 'glowny',
      onclick: async () => {
        if (!await potwierdz('Otworzyć sejf?', 'Sejf to ostatnie trzy lata cen, których żaden test nie widział. Otwiera się go tylko raz, dla wszystkich obiecujących strategii z tego wyniku naraz. Potem niczego nie da się poprawić i sprawdzić jeszcze raz.', 'Otwórz sejf, tylko raz')) return;
        guzik.disabled = true;
        bladSejfu.textContent = '';
        try { const p = await wyslij(`/api/wyniki/${encodeURIComponent(id)}/sejf`); sejfOd = p.od; await ctx.odswiez(); }
        catch (e) { bladSejfu.textContent = e.message; guzik.disabled = false; }
      },
    }, 'Otwórz sejf');
    return el('section', { class: 'blok', id: 'sejf', 'aria-label': 'Sejf' }, el('h2', {}, 'Sejf'),
      el('p', {}, 'Strategia przeszła test. Ostatnie sprawdzenie to ostatnie trzy lata cen, zamknięte do tej pory. Można to zrobić tylko raz.'), guzik, bladSejfu);
  };

  const skocz = (nazwa, cel) => el('button', { type: 'button', class: 'maly', onclick: () => { const x = document.getElementById(cel); x.scrollIntoView({ block: 'start' }); x.focus({ preventScroll: true }); } }, nazwa);
  const sekcja = (sid, tytul, ...tresc) => el('section', { class: 'blok', id: sid, tabindex: -1, 'aria-label': tytul }, el('h2', {}, tytul), tresc);

  wymien(miejsce, el('div', { class: 'wynik-uklad' },
    el('div', { class: 'wynik-glowne' },
      el('p', { class: 'maly' }, el('a', { href: '#/wynik' }, 'Wszystkie wyniki'), ' · ', el('a', { href: '#/porownanie' }, 'Porównaj')),
      el('h1', {}, s.nazwa),
      w.strategie.length > 1 ? el('nav', { class: 'skoki', 'aria-label': 'Strategie w tym wyniku' }, w.strategie.map((x, i) => el('a', { class: 'przycisk maly', href: `#/wynik/${id}/${i}`, 'aria-current': i === nr ? 'page' : null, style: i === nr ? 'font-weight:700' : null }, x.nazwa))) : null,
      el('div', { class: 'blok' },
        el('p', { class: 'werdykt', id: 'werdykt' }, znak(s.werdykt), zdanieWerdyktu(s)),
        el('p', { class: 'cichy', id: 'ile' }, `${transakcji(s.n)} · ${prob(w.proby)} w liczniku w chwili testu · ${opisDanych(w.dane)}`),
        miary(s, w),
        el('details', { style: 'margin-top:.8rem' }, el('summary', {}, 'Zasady tej strategii'), el('p', {}, s.opis))),
      sejf(),
      el('div', { class: 'skoki' }, skocz('Krzywa', 'krzywa'), skocz('Klocki', 'klocki'), skocz('Podział', 'podzial'), skocz('Koszty', 'koszty'), skocz('Okna i warianty', 'okna'), skocz('Transakcje', 'transakcje')),
      sekcja('krzywa', 'Krzywa wyniku i obsunięcie', krzywaMiejsce),
      sekcja('klocki', 'Co daje każdy klocek', el('p', { class: 'maly cichy' }, 'Różnica to średni wynik z klockiem minus średni wynik bez niego. Gdy przedział przecina zero, nie widać, żeby klocek coś zmieniał.'), wklad(s)),
      sekcja('podzial', 'Wynik w podziale', podzial(s)),
      sekcja('koszty', 'Koszty', koszty(s)),
      sekcja('okna', 'Okna testu i warianty', okna(s)),
      sekcja('transakcje', 'Transakcje', transakcjeMiejsce),
      sekcja('eksport', 'Zapisz na dysk', el('div', { class: 'przyciski' },
        el('a', { class: 'przycisk', href: `${adres}/transakcje.csv`, download: true }, 'Transakcje (CSV)'),
        el('a', { class: 'przycisk', href: `${adres}/strategia.json`, download: true }, 'Plik ustawień strategii'),
        el('a', { class: 'przycisk', href: `/api/wyniki/${encodeURIComponent(id)}/plik`, download: true }, 'Cały wynik')))),
    zalozenia(w, s)));

  ctx.naStan((p) => {
    if (sejfOd && p.od === sejfOd && p.stan === 'gotowe') { sejfOd = null; wymien(miejsce); jeden(miejsce, id, nr, ctx); }
    if (sejfOd && p.od === sejfOd && p.stan === 'blad') bladSejfu.textContent = p.komunikat;
  });

  const zaladuj = async () => {
    try {
      const t = await pobierz(`${adres}/transakcje`);
      wymien(krzywaMiejsce, krzywe([{ nazwa: s.nazwa, kolor: 'var(--seria1)', t: t.wyjscie_t || [], r: t.r || [] }], { opis: 'Wynik narastająco w R i obsunięcie po czasie zamknięcia transakcji.' }),
        el('p', { class: 'maly cichy' }, 'Oś pozioma to czas zamknięcia transakcji. Pod spodem, ile brakowało do poprzedniego szczytu.'));
      wymien(transakcjeMiejsce, listaTransakcji(t, adres));
    } catch (e) {
      for (const x of [krzywaMiejsce, transakcjeMiejsce]) wymien(x, el('p', { class: 'blad', role: 'alert' }, e.message), el('button', { type: 'button', onclick: zaladuj }, 'Spróbuj jeszcze raz'));
    }
  };
  zaladuj();
  return {};
}
