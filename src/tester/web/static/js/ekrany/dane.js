import { pobierz, wyslij, usun } from '../api.js';
import { el, pole, wybor, wymien, potwierdz, raz, bladPola } from '../dom.js';
import { liczba, dzien, dzienIso, czasNY, odmien } from '../format.js';
import { guzikFolderu } from '../bledy.js';
import { panelPostepu, wstawPanel } from '../postep.js';

const dlugosc = (m) => (m >= 1440 ? `${liczba(m / 1440, 1)} ${Number.isInteger(m / 1440) ? odmien(m / 1440, 'dzień', 'dni', 'dni') : 'dnia'}` : m >= 60 ? `${liczba(m / 60, 1)} godz.` : `${liczba(m)} min`);
const zakresy = (z) => z.map(([a, b]) => `${dzienIso(a)} – ${dzienIso(b)}`).join(', ');
let moje = 0; // start time of the download that this screen has started

export async function pokaz(miejsce, _, ctx) {
  let d = await pobierz('/api/dane');
  ctx.wstaw();
  const probny = Boolean(ctx.stan?.probny);
  const stanMiejsce = el('div', {});
  const postep = el('div', { id: 'postep-danych' });
  const bladPobierania = el('p', { class: 'blad', role: 'alert' });
  const powod = el('p', { class: 'maly cichy', id: 'powod-pobierania' });
  const zaznaczone = new Set();
  let trwa = false;

  async function pobieraj(pary) {
    if (!pary.length) { bladPobierania.textContent = 'Zaznacz niżej co najmniej jedną parę.'; return; }
    await zacznij('/api/dane/pobierz', { pary });
  }
  async function zacznij(adres, tresc) {
    bladPobierania.textContent = '';
    try { moje = (await wyslij(adres, tresc)).od; await ctx.odswiez(); }
    catch (e) { bladPobierania.textContent = e.message; }
  }

  function para(p) {
    const s = p.stan;
    const pozycje = s ? [['Zakres', `${dzien(s.od)} – ${dzien(s.do)}`], ['Świec M1', liczba(s.swiece)], ['Lata zdatne do wejść', liczba(s.lata_do_wejsc, 1)], ['Luki w tygodniu handlu', liczba(s.luki_razem)], ['Dni wyłączone z wejść', liczba(s.dni_niepewne)]] : [];
    return el('section', { class: 'blok', 'aria-label': p.para },
      el('div', { class: 'dialog-gora' }, el('h2', {}, p.para),
        wybor('Zaznacz do pobrania', { id: `pobierz-${p.para}`, checked: zaznaczone.has(p.para), onchange: (e) => { if (e.target.checked) zaznaczone.add(p.para); else zaznaczone.delete(p.para); bladPobierania.textContent = ''; } })),
      p.blad ? el('p', { class: 'blad' }, p.blad) : null,
      s ? el('dl', { class: 'miary bez-linii' }, pozycje.map(([n, v]) => el('div', {}, el('dt', {}, n), el('dd', {}, v))))
        : p.blad ? null : el('p', { class: 'cichy' }, p.pobrane.length ? 'Ceny są pobrane, ale jeszcze nie sprawdzone. Pobierz braki, żeby je sprawdzić.' : `Nie ma jeszcze żadnych cen. ${d.klucz ? 'Pobierz braki.' : 'Zapisz klucz i pobierz braki.'}`),
      p.pobrane.length ? el('p', { class: 'maly' }, `Pobrane: ${zakresy(p.pobrane)}.`) : null,
      p.brakuje.length ? el('details', {}, el('summary', {}, `Brakuje ${liczba(p.brakuje_dni)} ${odmien(p.brakuje_dni, 'dnia', 'dni', 'dni')}`), el('p', { class: 'maly' }, zakresy(p.brakuje))) : p.pobrane.length ? el('p', { class: 'maly cichy' }, 'Nie brakuje żadnego zakresu.') : null,
      s ? el('details', {}, el('summary', {}, 'Luki według lat i najdłuższe luki'),
        el('p', { class: 'maly' }, Object.entries(s.luki_wg_lat).map(([rok, n]) => `${rok}: ${liczba(n)}`).join(' · ')),
        el('div', { class: 'przewijane' }, el('table', {}, el('thead', {}, el('tr', {}, el('th', { scope: 'col' }, 'Początek luki (NY)'), el('th', { scope: 'col', class: 'l' }, 'Długość'))),
          el('tbody', {}, s.luki.map((l) => el('tr', {}, el('td', {}, czasNY(l.od)), el('td', { class: 'l' }, dlugosc(l.minuty)))))))) : null);
  }

  const zuzycie = el('p', { id: 'zuzycie' });
  const bladStanu = el('p', { class: 'blad', role: 'alert' });
  function rysujStan() {
    zuzycie.textContent = d.blad_limitu ? `Nie wiadomo, ile dziś zużyto z limitu ${liczba(d.limit)} wywołań. ${d.blad_limitu}` : `Dzisiejsze zużycie limitu: ${liczba(d.wywolania)} z ${liczba(d.limit)} wywołań.`;
    bladStanu.textContent = d.blad_stanu || '';
    wymien(stanMiejsce, bladStanu, el('div', { class: 'pary' }, d.pary.map(para)));
  }

  const stanMakro = el('p', { id: 'stan-makro' });
  function rysujMakro() {
    const [stopy, cot] = ['stopa_', 'cot_'].map((p) => Object.entries(d.makro).filter(([n]) => n.startsWith(p)).map(([n, x]) => [n.slice(p.length), x]));
    // One currency can end years before the others, so every one is named.
    const doKiedy = (x) => x.map(([w, kiedy]) => `${w} ${dzienIso(kiedy)}`).join(', ');
    stanMakro.className = d.blad_makro ? 'blad' : 'maly';
    stanMakro.textContent = d.blad_makro || (stopy.length ? `Stopy są do: ${doKiedy(stopy)}. Raporty COT do: ${doKiedy(cot)}.` : 'Nie są jeszcze pobrane.');
  }
  const pobierzMakro = el('button', { type: 'button', id: 'pobierz-makro', onclick: raz(() => zacznij('/api/dane/pobierz-makro', {})) }, 'Pobierz stopy i COT');

  const stanKlucza = el('p', { role: 'status', id: 'stan-klucza' });
  const poleKlucza = el('input', { type: 'password', id: 'klucz', autocomplete: 'off', disabled: probny, oninput: () => bladPola(poleKlucza, '') });
  // The key is not kept anywhere else, so this is the one removal on the screens that cannot be taken back.
  const usunKlucz = el('button', {
    type: 'button', id: 'usun-klucz',
    onclick: raz(async () => {
      if (!await potwierdz('Usunąć klucz?', 'Programu nie da się o niego potem zapytać: żeby znowu pobierać ceny, trzeba go skopiować z konta EODHD. Pobrane świece zostają.', 'Usuń klucz')) return;
      try { await usun('/api/klucz'); d.klucz = false; klucz(); rysujStan(); poleKlucza.focus(); } catch (e) { stanKlucza.textContent = e.message; }
    }),
  }, 'Usuń klucz');
  const zapisz = el('button', { type: 'submit', class: 'glowny', disabled: probny }, 'Zapisz i sprawdź');
  function klucz() {
    stanKlucza.textContent = d.blad_klucza || (d.klucz ? 'Klucz jest zapisany na tym komputerze.' : 'Nie ma zapisanego klucza.');
    usunKlucz.hidden = !d.klucz;
    stanGuzikow();
  }
  let sprawdza = false;
  const formularz = el('form', {
    novalidate: true,
    onsubmit: async (e) => {
      e.preventDefault();
      if (sprawdza) return;
      if (!poleKlucza.value.trim()) { bladPola(poleKlucza, 'Wklej klucz ze swojego konta EODHD.'); poleKlucza.focus(); return; }
      sprawdza = true;
      zapisz.setAttribute('aria-disabled', 'true');
      stanKlucza.textContent = 'Sprawdzam klucz…';
      try {
        await wyslij('/api/klucz', { klucz: poleKlucza.value });
        poleKlucza.value = '';
        d = await pobierz('/api/dane');
        if (ctx.zywy()) { klucz(); rysujStan(); stanKlucza.textContent = 'Klucz działa i jest zapisany na tym komputerze.'; }
      } catch (x) { klucz(); bladPola(poleKlucza, x.message); }
      sprawdza = false;
      zapisz.removeAttribute('aria-disabled');
    },
  }, el('div', { class: 'rzad od-gory pole-klucza' }, pole('Klucz API z konta EODHD', poleKlucza), el('div', { class: 'przyciski do-pola' }, zapisz, usunKlucz)), stanKlucza);

  const guziki = [
    el('button', { type: 'button', class: 'glowny', id: 'pobierz-wszystkie', 'aria-describedby': 'powod-pobierania', onclick: raz(() => pobieraj(d.pary.map((p) => p.para))) }, 'Pobierz braki dla wszystkich par'),
    el('button', { type: 'button', id: 'pobierz-wybrane', 'aria-describedby': 'powod-pobierania', onclick: raz(() => pobieraj([...zaznaczone])) }, 'Pobierz braki dla zaznaczonych'),
  ];
  function stanGuzikow() {
    const t = probny ? '' : trwa ? 'Poczekaj, aż skończy się trwająca praca, albo ją przerwij.' : !d.klucz && !d.blad_klucza ? 'Najpierw zapisz klucz.' : '';
    for (const g of guziki) g.disabled = probny || Boolean(t);
    pobierzMakro.disabled = probny || trwa;
    powod.textContent = t;
  }

  const panel = panelPostepu({ id: 'przerwij-pobieranie' });
  let pokazane = '';
  async function stanPracy(p, koniec) {
    trwa = p.stan === 'trwa';
    stanGuzikow();
    const klucz_ = `${p.od}-${p.stan}`;
    if (trwa && p.rodzaj === 'dane') {
      wstawPanel(postep, panel, el('p', {}, el('strong', {}, p.opis)));
      panel.pokaz(p);
    } else if (klucz_ !== pokazane) {
      const fokus = postep.contains(document.activeElement);
      wymien(postep, p.rodzaj === 'dane' && p.od === moje ? el('p', { class: p.stan === 'blad' ? 'blad' : null }, p.stan === 'gotowe' ? 'Pobrane i sprawdzone.' : p.stan === 'przerwane' ? 'Przerwano. To, co już pobrane, zostaje.' : p.komunikat) : null);
      if (fokus) guziki[0].focus();
    }
    pokazane = klucz_;
    if (koniec && p.rodzaj === 'dane') {
      try { d = await pobierz('/api/dane'); if (ctx.zywy()) { rysujStan(); rysujMakro(); stanGuzikow(); } } catch (e) { bladPobierania.textContent = e.message; }
    }
  }

  wymien(miejsce,
    el('h1', { tabindex: -1 }, 'Dane'),
    probny ? el('p', { class: 'blok', id: 'dane-probne' }, el('strong', {}, 'W trybie próbnym niczego się nie pobiera. '), 'Testy działają na sztucznych cenach, które program tworzy sam. Żeby pobrać prawdziwe ceny, uruchom program zwyczajnie, bez trybu próbnego.') : null,
    el('div', { class: 'dwie' },
      el('div', { class: 'blok' }, el('h2', {}, 'Klucz API'),
        el('p', { class: 'maly cichy' }, 'Klucz zostaje tylko na tym komputerze. Program nigdzie go nie pokazuje i nie zapisuje w wynikach.'), formularz),
      el('div', { class: 'blok' }, el('h2', {}, 'Pobieranie'), zuzycie,
        el('div', { class: 'przyciski' }, guziki), powod, bladPobierania, postep,
        el('p', { class: 'maly' }, 'Folder z danymi: ', el('code', { class: 'sciezka' }, d.folder)),
        el('div', { class: 'przyciski' }, guzikFolderu('dane', 'Otwórz folder z danymi'), guzikFolderu('wyniki', 'Otwórz folder z wynikami')))),
    probny ? null : el('section', { class: 'blok', 'aria-labelledby': 'naglowek-makro' }, el('h2', { id: 'naglowek-makro' }, 'Stopy procentowe i raporty COT'),
      el('p', { class: 'maly cichy' }, 'Czytają je strategie 11.1–11.4 i klocki z grupy „Dane spoza wykresu”. Pochodzą z banków centralnych i z CFTC, więc klucz nie jest potrzebny.'),
      stanMakro, el('div', { class: 'przyciski' }, pobierzMakro)),
    probny ? null : stanMiejsce);
  rysujStan();
  rysujMakro();
  klucz();
  ctx.naStan(stanPracy);
  return {};
}
