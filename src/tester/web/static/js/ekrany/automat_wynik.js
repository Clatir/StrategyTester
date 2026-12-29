import { pobierz, wyslij } from '../api.js';
import { el, wymien, pole, raz, dialog, ogloś } from '../dom.js';
import { liczba, r, procent, przedzial, okres, dzienGranicy, chwila, doPola, odmien, zostalo, dlugo } from '../format.js';
import { przedzialObraz, zakresOsi } from '../wykresy.js';
import { MIARY, znak, opisDanych } from '../miary.js';
import { wspomnij, zapamietaj } from '../pamiec.js';
import { pasuje } from '../szukaj.js';

const WIERSZ = 30;
const PROG_PRZYPADKU = 0.05; // the same level at which the verdict stops blaming chance
export const WYBRANE = 'automat_wybrane'; // per search: the mark of the values chosen for it, made by the form
const zapisane = new Map(); // finalist -> strategy made of it; a second click must not make another copy

// --- words shared with the form

export const konfiguracji = (n) => `${liczba(n)} ${odmien(n, 'konfiguracja', 'konfiguracje', 'konfiguracji')}`;
const rok = (t) => dzienGranicy(t).slice(-4);
/** As `slownie` in szukanie/wybor.py, whose years stand in the verdict: the first days of the next year do not count as one. */
export function lata([od, do_]) {
  const [a, b] = [rok(od), rok(do_ - 60 * 86400)];
  return a < b ? `${a}–${b}` : a;
}
/** The first sentence is the answer, the rest explains it. */
function zdania(t) {
  const [, pierwsze, reszta] = t.match(/^(.+?[.”])\s+(?=\p{Lu})(.*)$/su) || [null, t, ''];
  return [pierwsze, reszta];
}
const ilePoliczono = (p) => `${liczba(p.policzone)} z ${liczba(p.wszystkich)}`;
export function opisPozycji(p) {
  const dopisek = p.komunikat ? ` ${p.komunikat}` : '';
  if (p.stan === 'czeka') return `Czeka na swoją kolej${p.policzone ? `, policzono ${ilePoliczono(p)}` : ''}.${dopisek}`;
  if (p.stan === 'wstrzymane') return `Wstrzymane, policzono ${ilePoliczono(p)}. ${p.komunikat || 'Ruszy od tego miejsca.'}`;
  if (p.stan === 'blad') return p.komunikat || 'Nie udało się policzyć.';
  if (p.stan === 'gotowe') return zdania(p.naglowek || 'Gotowe.')[0];
  // only this stage counts configurations; the check before it and the final test have nothing to count
  const czesci = [p.etap.startsWith('Przesiew') && p.policzone < p.wszystkich ? `${p.etap}: ${ilePoliczono(p)}` : p.etap];
  if (Number.isFinite(p.zostalo_s)) czesci.push(p.zostalo_s < 5400 ? zostalo(p.zostalo_s) : `zostało ${dlugo(p.zostalo_s)}`);
  return `${czesci.join(' · ')}${dopisek && '.'}${dopisek}`;
}
export const ileProcent = (p) => (p.wszystkich ? Math.floor((p.policzone / p.wszystkich) * 100) : 0);

// --- the result

export async function pokazWynik(miejsce, id, ctx) {
  const adres = `/api/szukanie/${encodeURIComponent(id)}`;
  const w = await pobierz(adres);
  ctx.wstaw();
  if (w.pozycja) return wTrakcie(miejsce, w.pozycja, adres, ctx);

  const k = w.konfiguracje;
  const gdzie = new Map(k.nr.map((nr, i) => [nr, i]));
  const wiele = w.podstawy.length > 1;
  const nazwaPodstawy = (i) => w.podstawy[k.podstawa[i]]?.nazwa ?? '';
  const [przesiew, sprawdzian] = [lata(w.lata.przesiew), lata(w.lata.sprawdzian)];
  const pierwsza = w.finalisci.find((f) => f.werdykt === 'Obiecująca'); // three main buttons side by side would point nowhere
  const [glowne, reszta] = zdania(w.werdykt.naglowek);

  const sekcja = (sid, tytul, ...tresc) => el('section', { class: 'blok', id: sid, 'aria-label': tytul }, el('h2', {}, tytul), tresc);
  wymien(miejsce,
    el('p', { class: 'maly' }, el('a', { href: '#/automat' }, 'Automat: ustawienia i kolejka')),
    el('h1', { tabindex: -1 }, `Wynik przeszukiwania: ${w.nazwa}`),
    el('div', { class: 'blok' },
      el('p', { class: 'werdykt', id: 'werdykt-szukania' }, znak(pierwsza ? 'Obiecująca' : 'Brak przewagi'), glowne),
      reszta ? el('p', {}, reszta) : null,
      w.werdykt.notatka ? el('p', { class: 'uwaga', id: 'notatka-szukania' }, w.werdykt.notatka) : null,
      el('p', { class: 'cichy', id: 'ile-szukania' }, [
        w.policzono < w.planowano ? `Policzono ${liczba(w.policzono)} z ${liczba(w.planowano)} konfiguracji` : konfiguracji(w.policzono),
        `przesiew ${przesiew}`, `sprawdzian ${sprawdzian}`, opisDanych(w.dane), chwila(w.kiedy)].join(' · ')),
      el('div', { class: 'przyciski' }, el('button', { type: 'button', id: 'powtorz-szukanie', onclick: () => powtorz(w, ctx) }, 'Powtórz z tymi ustawieniami'))),
    sekcja('finalisci', 'Finaliści', finalisci()),
    sekcja('przypadek', 'Czy to przypadek', przypadek(w.przypadek)),
    sekcja('konfiguracje', `Wszystkie konfiguracje (${liczba(k.nr.length)})`, tabela()),
    sekcja('ustawienia-szukania', 'Ustawienia tego przeszukiwania', ustawienia(w)));

  // --- the few that were tested on the later years

  function finalisci() {
    if (!w.finalisci.length) return el('p', { class: 'pusto', id: 'bez-finalistow' }, `Żadna konfiguracja nie weszła do sprawdzianu, więc lata ${sprawdzian} zostały nietknięte. Powody stoją w ostatniej kolumnie tabeli niżej.`);
    const os = zakresOsi(w.finalisci.flatMap((f) => [f.przesiew, f.sprawdzian]).map((m) => ({ od: m.dol, do: m.gora, srednia: m.srednia })));
    return [
      el('p', { class: 'maly cichy' }, `Najlepsze konfiguracje z lat ${przesiew} policzone jeszcze raz na latach ${sprawdzian}, których program nie używał do wyboru. Liczy się prawa kolumna.`),
      el('div', { class: 'finalisci' }, w.finalisci.map((f) => finalista(f, os))),
      // said once: under every finalist it would be the same three sentences again
      el('div', { class: 'maly cichy opisy-finalistow' },
        el('p', {}, el('strong', {}, 'Po odjęciu szczęścia wyboru: '), 'najlepsza z wielu zawsze zawdzięcza coś przypadkowi. Tyle zostaje z wyniku przesiewu po poprawce.'),
        w.finalisci.some((f) => f.sasiedzi.wszystkich) ? el('p', {}, el('strong', {}, 'Podobne ustawienia na plusie: '), 'różnią się od tej konfiguracji jedną rzeczą. Im więcej na plusie, tym mniej wynik zależy od jednej liczby.') : null,
        el('p', {}, el('strong', {}, 'Lata na plusie w przesiewie: '), 'im więcej, tym równiej rozkładał się wynik.')),
    ];
  }

  function finalista(f, os) {
    const i = gdzie.get(f.nr);
    const wiersz = (nazwa, ile) => el('tr', {}, el('th', { scope: 'row' }, nazwa), [f.przesiew, f.sprawdzian].map((m) => el('td', {}, m.n ? ile(m) : '–')));
    const zIlu = (nazwa, x) => (x.wszystkich ? [nazwa, `${liczba(x.na_plusie)} z ${liczba(x.wszystkich)}`] : null);
    const miejsceZapisu = el('span', { class: 'zapis-finalisty' });
    const blad = el('p', { class: 'blad', role: 'alert' });
    const klucz = `${id}/${f.nr}`;
    const pokazZapis = (fokus) => {
      const s = zapisane.get(klucz);
      const guzik = s ? el('a', { class: 'przycisk', id: `otworz-${f.nr}`, href: `#/strategie/${s}` }, 'Otwórz zapisaną strategię')
        : el('button', {
          type: 'button', id: `zapisz-${f.nr}`, class: f === pierwsza ? 'glowny' : null, 'aria-label': `Zapisz jako strategię: nr ${f.nr}, ${f.opis}`,
          onclick: raz(async () => {
            blad.textContent = '';
            try { zapisane.set(klucz, (await wyslij(`${adres}/zapisz-strategie`, { nr: f.nr })).id); } catch (e) { blad.textContent = e.message; return; }
            if (!ctx.zywy()) return;
            pokazZapis(true);
            ogloś('Zapisano jako strategię. Jest na liście na ekranie „Strategie”.');
          }),
        }, 'Zapisz jako strategię');
      wymien(miejsceZapisu, guzik);
      if (fokus) guzik.focus();
    };
    pokazZapis(false);
    return el('article', { class: 'warunek finalista', 'data-nr': f.nr, 'aria-label': `Finalista nr ${f.nr}` },
      el('h3', {}, `Nr ${liczba(f.nr)} · ${f.opis}`),
      wiele || w.zlecenie.pary_osobno ? el('p', { class: 'cichy maly' }, [wiele ? nazwaPodstawy(i) : null, w.zlecenie.pary_osobno ? pary(k.pary[i]) : null].filter(Boolean).join(' · ')) : null,
      el('p', { class: 'werdykt-finalisty' }, znak(f.werdykt), f.werdykt),
      el('table', {},
        el('thead', {}, el('tr', {}, el('td', {}), el('th', { scope: 'col' }, 'Przesiew', el('span', { class: 'druga-linia' }, przesiew)), el('th', { scope: 'col' }, 'Sprawdzian', el('span', { class: 'druga-linia' }, sprawdzian)))),
        el('tbody', {},
          wiersz(MIARY.srednia.nazwa, (m) => el('strong', { class: 'sredni' }, r(m.srednia, 2, 0))),
          wiersz(MIARY.przedzial.nazwa, (m) => [przedzialObraz({ od: m.dol, do: m.gora, srednia: m.srednia }, os), el('span', { class: 'maly' }, przedzial(m.dol, m.gora))]),
          wiersz(MIARY.transakcji.nazwa, (m) => liczba(m.n)),
          wiersz(MIARY.trafnosc.nazwa, (m) => procent(m.trafnosc * 100)))),
      el('dl', { class: 'skrot-finalisty' }, [['Po odjęciu szczęścia wyboru', r(f.sciagnieta, 2, 0)], zIlu('Podobne ustawienia na plusie', f.sasiedzi), zIlu('Lata na plusie w przesiewie', f.lata)].filter(Boolean)
        .map(([nazwa, ile]) => el('div', {}, el('dt', {}, nazwa), el('dd', {}, ile)))),
      el('div', { class: 'przyciski' }, miejsceZapisu, el('a', { class: 'przycisk', href: `#/wynik/${f.wynik_id}/${f.wynik_nr}`, 'aria-label': `Pełny wynik sprawdzianu: nr ${f.nr}` }, 'Pełny wynik')), blad);
  }

  // --- every configuration, the weak ones too

  function tabela() {
    const n = k.nr.length;
    const powod = (i) => (k.powod[i] === null ? 'finalista' : k.powod[i]);
    // „prawie to samo co nr 213” is one reason, whatever the number
    const rodzajPowodu = (i) => powod(i).replace(/\s*(co\s+)?nr\s+\d+.*$/, '');
    const KOLUMNY = [
      ['nr', 'Nr', (i) => k.nr[i], (i) => liczba(k.nr[i]), 'l k-nr'],
      wiele ? ['podstawa', 'Strategia', (i) => nazwaPodstawy(i), nazwaPodstawy, 'k-podstawa szeroka'] : null,
      ['opis', 'Co zmienione', (i) => k.opis[i], (i) => k.opis[i], 'k-opis'],
      w.zlecenie.pary_osobno ? ['pary', 'Pary', (i) => pary(k.pary[i]), (i) => pary(k.pary[i]), 'k-pary szeroka'] : null,
      ['srednia', MIARY.srednia.nazwa, (i) => k.srednia[i], (i) => r(k.srednia[i], 2, 0), 'l k-srednia'],
      ['dol', MIARY.przedzial.nazwa, (i) => k.dol[i], (i) => przedzial(k.dol[i], k.gora[i]), 'k-przedzial szeroka'],
      ['n', MIARY.transakcji.nazwa, (i) => k.n[i], (i) => liczba(k.n[i]), 'l k-n szeroka'],
      ['trafnosc', MIARY.trafnosc.nazwa, (i) => k.trafnosc[i], (i) => (k.n[i] ? procent(k.trafnosc[i] * 100) : '–'), 'l k-trafnosc szeroka'],
      ['powod', 'Odrzucona, bo', (i) => powod(i), powod, 'k-powod szeroka'],
    ].filter(Boolean);
    let sortuj = { po: 'srednia', rosnaco: false };
    let widoczne = [];
    let czeka = false;

    // One lucky trade would be the best configuration of all, so results with too few trades say nothing here.
    const dosc = (i) => k.n[i] > 0 && !/^za mało/.test(powod(i));
    const zNich = [...Array(n).keys()].filter(dosc).sort((a, b) => k.srednia[b] - k.srednia[a]);
    const naPlusie = zNich.filter((i) => k.srednia[i] > 0).length;
    const OD_TRANSAKCJI = ['srednia', 'dol', 'trafnosc'];
    const ramka = el('div', { class: 'wirtualna', tabindex: -1 });
    const cialo = el('tbody', {});
    const glowa = el('tr', { 'aria-rowindex': 1 });
    const t = el('table', { id: 'tabela-konfiguracji', 'aria-label': 'Wszystkie konfiguracje' }, el('colgroup', {}, KOLUMNY.map((x) => el('col', { class: x[4] }))), el('thead', {}, glowa), cialo);
    ramka.append(t);
    const ile = el('span', { id: 'ile-konfiguracji', role: 'status' });

    const szukaj = el('input', { type: 'search', id: 'szukaj-konfiguracji', autocomplete: 'off', placeholder: 'numer albo słowo z opisu', oninput: () => odNowa() });
    const wyborZ = (kid, nazwa, wszystkie, opcje) => pole(nazwa, el('select', { id: kid, onchange: () => odNowa() }, el('option', { value: '' }, wszystkie), opcje.map(([v, x]) => el('option', { value: String(v) }, x))));
    const powody = [...new Set([...Array(n).keys()].map(rodzajPowodu))].sort((a, b) => a.localeCompare(b, 'pl'));
    const poleStrategii = wiele ? wyborZ('konf-strategia', 'Strategia', 'wszystkie', w.podstawy.map((x, i) => [i, x.nazwa])) : null;
    const polePowodu = wyborZ('konf-powod', 'Odrzucona, bo', 'wszystkie', powody.map((x) => [x, x]));
    const wartoscPola = (p) => p?.querySelector('select').value ?? '';

    function odNowa() { ramka.scrollTop = 0; przelicz(); }
    function przelicz() {
      const wartosc = KOLUMNY.find((x) => x[0] === sortuj.po)[2];
      const [ktora, dlaczego] = [wartoscPola(poleStrategii), wartoscPola(polePowodu)];
      widoczne = [...Array(n).keys()].filter((i) => (ktora === '' || k.podstawa[i] === Number(ktora)) && (dlaczego === '' || rodzajPowodu(i) === dlaczego)
        && (!szukaj.value.trim() || pasuje(szukaj.value, `nr ${k.nr[i]}`, k.opis[i], nazwaPodstawy(i))));
      const z = sortuj.rosnaco ? 1 : -1;
      const pusta = (x) => x === null || x === undefined;
      widoczne.sort((a, b) => {
        const [x, y] = [wartosc(a), wartosc(b)];
        // configurations without a trade go to the end in both directions
        if (pusta(x) || pusta(y)) return pusta(x) - pusta(y) || a - b;
        if (OD_TRANSAKCJI.includes(sortuj.po) && dosc(a) !== dosc(b)) return dosc(a) ? -1 : 1;
        return (typeof x === 'string' ? x.localeCompare(y, 'pl', { numeric: true }) : x - y) * z || a - b;
      });
      const m = widoczne.length;
      ile.textContent = !m ? 'Nic nie pasuje do wyboru.' : m === n ? konfiguracji(n) : `${liczba(m)} z ${liczba(n)} konfiguracji`;
      t.setAttribute('aria-rowcount', m + 1);
      wymien(glowa, KOLUMNY.map(([co, nazwa, , , klasa]) => el('th', { scope: 'col', class: klasa, 'aria-sort': sortuj.po === co ? (sortuj.rosnaco ? 'ascending' : 'descending') : null },
        el('button', { type: 'button', 'data-sort': co, onclick: () => {
          sortuj = { po: co, rosnaco: sortuj.po === co ? !sortuj.rosnaco : !['srednia', 'dol', 'n', 'trafnosc'].includes(co) };
          odNowa();
          glowa.querySelector(`[data-sort="${co}"]`).focus();
        } }, `${nazwa}${sortuj.po === co ? (sortuj.rosnaco ? ' ▲' : ' ▼') : ''}`))));
      rysuj();
    }

    // Only the rows in view exist: five thousand stay quick.
    function rysuj() {
      czeka = false;
      const od = Math.max(0, Math.floor(ramka.scrollTop / WIERSZ) - 8);
      const do_ = Math.min(widoczne.length, od + 40);
      // one cell: a colspan over the columns that a narrow screen hides would make them again, empty
      const odstep = (h) => el('tr', { class: 'odstep', 'aria-hidden': 'true', style: `height:${h}px` }, el('td', {}));
      const fokus = document.activeElement?.closest?.('#tabela-konfiguracji [data-poz]')?.dataset.poz;
      wymien(cialo, od ? odstep(od * WIERSZ) : null,
        widoczne.slice(od, do_).map((i, j) => el('tr', { 'data-poz': od + j, 'aria-rowindex': od + j + 2, class: k.powod[i] === null ? 'finalista-wiersz' : null, onclick: () => otworz(od + j) },
          KOLUMNY.map(([co, , , tekst, klasa]) => el('td', { class: klasa },
            co === 'nr' ? el('button', { type: 'button', 'aria-label': `Pokaż konfigurację nr ${k.nr[i]}` }, tekst(i)) : tekst(i))))),
        do_ < widoczne.length ? odstep((widoczne.length - do_) * WIERSZ) : null);
      if (fokus !== undefined) cialo.querySelector(`[data-poz="${fokus}"] button`)?.focus({ preventScroll: true });
    }
    ramka.addEventListener('scroll', () => { if (!czeka) { czeka = true; requestAnimationFrame(rysuj); } }, { passive: true });
    ramka.addEventListener('keydown', (e) => {
      const krok = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      const wiersz = e.target.closest('[data-poz]');
      if (!krok || !wiersz) return;
      e.preventDefault();
      cialo.querySelector(`[data-poz="${Math.max(0, Math.min(widoczne.length - 1, Number(wiersz.dataset.poz) + krok))}"] button`)?.focus();
    });

    function otworz(poz) {
      const i = widoczne[poz];
      const m = { n: k.n[i], srednia: k.srednia[i], trafne: k.trafnosc[i] };
      const poz_ = (nazwa, tresc) => el('tr', {}, el('th', { scope: 'row' }, nazwa), el('td', {}, tresc));
      dialog({
        tytul: `Konfiguracja nr ${k.nr[i]}`,
        tresc: el('table', { id: 'jedna-konfiguracja' }, el('tbody', {},
          poz_('Strategia', nazwaPodstawy(i)), poz_('Co zmienione', k.opis[i]), poz_('Pary', pary(k.pary[i])),
          poz_(`Średni wynik ${przesiew}`, m.n ? r(m.srednia, 2, 0) : '–'), poz_(MIARY.przedzial.nazwa, przedzial(k.dol[i], k.gora[i])), poz_(MIARY.transakcji.nazwa, liczba(m.n)),
          poz_(MIARY.trafnosc.nazwa, MIARY.trafnosc.pokaz(m)),
          poz_(k.powod[i] === null ? 'Dalej' : 'Odrzucona, bo', k.powod[i] === null ? 'finalista, sprawdzona na późniejszych latach' : [k.powod[i], wyjasnienie(k.powod[i])]))),
        przyciski: (z) => el('button', { type: 'button', autofocus: true, onclick: z }, 'Zamknij'),
      }).addEventListener('close', () => cialo.querySelector(`[data-poz="${poz}"] button`)?.focus({ preventScroll: true }));
    }

    przelicz();
    return [
      zNich.length ? el('p', { id: 'rozklad' }, `Dość transakcji do oceny miało ${liczba(zNich.length)} z ${liczba(n)} konfiguracji. Na plusie w latach ${przesiew}: ${liczba(naPlusie)}. Najlepsza miała średnio ${r(k.srednia[zNich[0]], 2, 0)}, środkowa ${r(k.srednia[zNich[zNich.length >> 1]], 2, 0)}, najsłabsza ${r(k.srednia[zNich.at(-1)], 2, 0)}.`) : el('p', { id: 'rozklad' }, 'Żadna konfiguracja nie miała dość transakcji do oceny.'),
      el('div', { class: 'rzad filtry' }, pole('Szukaj', szukaj), poleStrategii, polePowodu, el('a', { class: 'przycisk', id: 'csv-szukania', href: `${adres}/konfiguracje.csv`, download: true }, 'Pobierz CSV')),
      el('p', { class: 'maly nad-wierszami' }, ile, el('span', { class: 'cichy' }, ' · Wszystkie liczby są z przesiewu, po kosztach. Kliknij wiersz, żeby zobaczyć całą konfigurację.')),
      ramka,
    ];
  }

  return {};
}

const pary = (p) => [p].flat().join(', ');

const WYJASNIENIA = [
  [/^strata/, 'Po kosztach średnio nie zarabiała.'],
  [/^za mało/, 'Przy tak małej liczbie transakcji sprawdzian niczego by nie rozstrzygnął, nawet gdy średni wynik wygląda dobrze.'],
  [/^prawie to samo/, 'Zyski i straty wypadały w tych samych tygodniach, więc sprawdzian nie powiedziałby nic nowego.'],
];
const wyjasnienie = (powod) => {
  const x = WYJASNIENIA.find(([wzor]) => wzor.test(powod));
  return x ? el('span', { class: 'cichy maly druga-linia' }, x[1]) : null;
};

function przypadek(p) {
  if (!p) return el('p', { class: 'cichy' }, 'Za mało transakcji, żeby to policzyć.');
  return [
    el('p', { id: 'ile-na-sto' }, `Tak dobry najlepszy wynik przesiewu trafia się przez przypadek w ${p.na_100 < 1 ? 'mniej niż 1' : liczba(p.na_100)} na 100 przeszukiwań tej wielkości.`),
    el('p', { class: 'maly cichy' }, p.p > PROG_PRZYPADKU
      ? 'To często, więc sam dobry wynik przesiewu niczego jeszcze nie dowodzi. Werdykt zależy tylko od sprawdzianu.'
      : 'To rzadko, ale werdykt i tak zależy tylko od sprawdzianu.'),
  ];
}

function ustawienia(w) {
  const z = w.zlecenie;
  const kosztow = z.koszty?.spread;
  const poz = (t, d) => el('div', {}, el('dt', {}, t), el('dd', {}, d));
  return el('dl', { class: 'ustawienia-szukania' },
    poz('Przesiew', okres(...w.lata.przesiew)), poz('Sprawdzian', okres(...w.lata.sprawdzian)),
    poz('Pary', [Array.isArray(z.pary) ? z.pary.join(', ') : 'wszystkie', z.pary_osobno ? ', każda osobno' : '']),
    kosztow ? poz('Spread, pipsy', Object.entries(kosztow).filter(([p]) => !Array.isArray(z.pary) || z.pary.includes(p)).map(([p, v]) => `${p} ${doPola(v)}`).join(', ')) : null,
    Number.isFinite(z.koszty?.poslizg) ? poz('Poślizg i swap', `poślizg ${doPola(z.koszty.poslizg)} pipsa, swap ${doPola(z.koszty.swap)} pipsa za noc`) : null,
    poz('Policzono', `${chwila(w.kiedy)}, ziarno ${w.zlecenie.ziarno ?? 0}, wersja zasad ${w.kod_zasad}`));
}

/** The form opens with the settings of this search; nothing starts by itself. */
function powtorz({ id, zlecenie: z }, ctx) {
  zapamietaj('automat', {
    strategie: z.strategie, szablon: z.szablon, osie: z.osie, wlasne: z.wlasne ?? null, odcisk: wspomnij(WYBRANE)?.[id], limit: z.limit, pary: z.pary, pary_osobno: z.pary_osobno,
    od: z.od, do: z.do, koszty: Object.keys(z.koszty || {}).length ? z.koszty : null, finalistow: z.finalistow,
  });
  ctx.idz('#/automat');
}

// --- a search that is not finished yet

function wTrakcie(miejsce, pozycja, adres, ctx) {
  const opis = el('p', { id: 'stan-szukania' }, opisPozycji(pozycja)); // not a live region: it changes every second
  const pasek = el('progress', { max: 100, value: ileProcent(pozycja), 'aria-label': 'Postęp przeszukiwania', hidden: !['trwa', 'wstrzymane'].includes(pozycja.stan) });
  wymien(miejsce, el('h1', { tabindex: -1 }, pozycja.nazwa),
    el('div', { class: 'blok postep-szukania' }, opis, pasek,
      el('p', {}, 'Wynik pojawi się tutaj sam, gdy wszystko będzie policzone. ', el('a', { href: '#/automat' }, 'Wróć do kolejki'), '.')));
  let pytam = false;
  ctx.naStan(async () => {
    if (pytam) return;
    pytam = true;
    try {
      const w = await pobierz(adres);
      if (!w.pozycja) { ctx.odNowa(); return; }
      const t = opisPozycji(w.pozycja);
      if (opis.textContent !== t) opis.textContent = t;
      pasek.value = ileProcent(w.pozycja);
    } catch (e) { if (e.status > 0) opis.textContent = e.message; } finally { pytam = false; }
  });
  return {};
}
