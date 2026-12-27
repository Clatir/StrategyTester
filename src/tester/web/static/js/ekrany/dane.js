import { pobierz, wyslij, usun } from '../api.js';
import { el, pole, wybor, wymien, potwierdz, laduje } from '../dom.js';
import { liczba, dzien, dzienIso, czas } from '../format.js';

const DNI_LUK = (m) => (m >= 1440 ? `${liczba(m / 1440, 1)} dnia` : m >= 60 ? `${liczba(m / 60, 1)} godz.` : `${liczba(m)} min`);
const zakresy = (z) => z.map(([a, b]) => `${dzienIso(a)} – ${dzienIso(b)}`).join(', ');

export async function pokaz(miejsce, _, ctx) {
  wymien(miejsce, laduje('stan danych'));
  const probny = ctx.stan?.probny;
  let d = await pobierz('/api/dane');
  const stanMiejsce = el('div', {});
  const postep = el('div', { 'aria-live': 'polite' });
  const bladPobierania = el('p', { class: 'blad', role: 'alert' });
  const zaznaczone = new Set();
  let moje = null;

  async function pobieraj(pary) {
    bladPobierania.textContent = '';
    try { moje = (await wyslij('/api/dane/pobierz', { pary })).od; await ctx.odswiez(); }
    catch (e) { bladPobierania.textContent = e.message; }
  }

  function para(p) {
    const s = p.stan;
    return el('section', { class: 'blok', 'aria-label': p.para },
      el('div', { class: 'dialog-gora' }, el('h2', {}, p.para),
        wybor('Zaznacz do pobrania', { id: `pobierz-${p.para}`, checked: zaznaczone.has(p.para), onchange: (e) => { if (e.target.checked) zaznaczone.add(p.para); else zaznaczone.delete(p.para); } })),
      s ? el('dl', { class: 'miary', style: 'border:0;margin:0;padding:0' },
        ...[['Zakres', `${dzien(s.od)} – ${dzien(s.do)}`], ['Świec M1', liczba(s.swiece)], ['Lata zdatne do wejść', liczba(s.lata_do_wejsc, 1)], ['Luki w tygodniu handlu', liczba(s.luki_razem)], ['Dni wyłączone z wejść', liczba(s.dni_niepewne)]]
          .map(([n, v]) => el('div', {}, el('dt', {}, n), el('dd', {}, v))))
        : el('p', { class: 'cichy' }, p.pobrane.length ? 'Dane są pobrane, ale jeszcze nie sprawdzone. Pobierz braki, żeby je sprawdzić.' : 'Nie ma jeszcze żadnych świec. Zapisz klucz i pobierz braki.'),
      p.pobrane.length ? el('p', { class: 'maly' }, `Pobrane: ${zakresy(p.pobrane)}.`) : null,
      p.brakuje.length ? el('details', {}, el('summary', {}, `Brakujące zakresy: ${liczba(p.brakuje.length)} (razem dni: ${liczba(p.brakuje_dni)})`), el('p', { class: 'maly' }, zakresy(p.brakuje))) : el('p', { class: 'maly cichy' }, p.pobrane.length ? 'Nie brakuje żadnego zakresu.' : ''),
      s ? el('details', {}, el('summary', {}, 'Luki według lat i najdłuższe luki'),
        el('p', { class: 'maly' }, Object.entries(s.luki_wg_lat).map(([rok, n]) => `${rok}: ${liczba(n)}`).join(' · ')),
        el('div', { class: 'przewijane' }, el('table', {}, el('thead', {}, el('tr', {}, el('th', { scope: 'col' }, 'Początek luki (UTC)'), el('th', { scope: 'col', class: 'l' }, 'Długość'))),
          el('tbody', {}, s.luki.map((l) => el('tr', {}, el('td', {}, `${dzien(l.od)} ${new Date(l.od * 1000).toISOString().slice(11, 16)}`), el('td', { class: 'l' }, DNI_LUK(l.minuty)))))))) : null);
  }

  function rysujStan() {
    wymien(stanMiejsce, el('div', { class: 'pary' }, d.pary.map(para)));
  }

  const bladKlucza = el('p', { class: 'blad', role: 'alert' });
  const stanKlucza = el('p', { role: 'status' });
  const poleKlucza = el('input', { type: 'password', id: 'klucz', autocomplete: 'off', size: 32, disabled: probny });
  const usunKlucz = el('button', {
    type: 'button',
    onclick: async () => {
      if (!await potwierdz('Usunąć klucz?', 'Bez klucza nie da się pobierać danych. Pobrane świece zostają.', 'Usuń klucz')) return;
      try { await usun('/api/klucz'); d.klucz = false; klucz(); } catch (e) { bladKlucza.textContent = e.message; }
    },
  }, 'Usuń klucz');
  const zapisz = el('button', { type: 'submit', class: 'glowny', disabled: probny }, 'Zapisz i sprawdź');
  function klucz() {
    stanKlucza.textContent = d.klucz ? 'Klucz jest zapisany na tym komputerze.' : 'Nie ma zapisanego klucza.';
    usunKlucz.disabled = !d.klucz;
  }
  const formularz = el('form', {
    onsubmit: async (e) => {
      e.preventDefault();
      bladKlucza.textContent = '';
      zapisz.disabled = true;
      stanKlucza.textContent = 'Sprawdzam klucz…';
      try {
        await wyslij('/api/klucz', { klucz: poleKlucza.value });
        poleKlucza.value = '';
        d = await pobierz('/api/dane');
        klucz();
        stanKlucza.textContent = 'Klucz działa i jest zapisany na tym komputerze.';
      } catch (x) { klucz(); bladKlucza.textContent = x.message; }
      zapisz.disabled = false;
    },
  }, el('div', { class: 'rzad' }, pole('Klucz API z konta EODHD', poleKlucza), zapisz, usunKlucz), bladKlucza, stanKlucza);
  klucz();

  const guziki = [
    el('button', { type: 'button', class: 'glowny', id: 'pobierz-wszystkie', disabled: probny, onclick: () => pobieraj(d.pary.map((p) => p.para)) }, 'Pobierz braki dla wszystkich par'),
    el('button', { type: 'button', id: 'pobierz-wybrane', disabled: probny, onclick: () => { if (zaznaczone.size) pobieraj([...zaznaczone]); else bladPobierania.textContent = 'Zaznacz najpierw co najmniej jedną parę niżej.'; } }, 'Pobierz braki dla zaznaczonych'),
  ];

  ctx.naStan(async (p) => {
    for (const g of guziki) g.disabled = probny || p.stan === 'trwa';
    if (p.stan === 'trwa' && p.rodzaj === 'dane') {
      wymien(postep, el('p', {}, el('strong', {}, 'Pobieranie trwa. '), `${p.etap} · ${liczba(Math.round(p.udzial * 100))}% · ${czas(p.sekundy)}`),
        el('button', { type: 'button', onclick: () => wyslij('/api/praca/przerwij').catch((e) => { bladPobierania.textContent = e.message; }) }, 'Przerwij'));
    } else if (moje && p.od === moje) {
      moje = null;
      wymien(postep, el('p', { class: p.stan === 'blad' ? 'blad' : '' }, p.stan === 'gotowe' ? 'Pobrane i sprawdzone.' : p.stan === 'przerwane' ? 'Przerwano. To, co już pobrane, zostaje.' : p.komunikat));
      try { d = await pobierz('/api/dane'); rysujStan(); } catch (e) { bladPobierania.textContent = e.message; }
    }
  });

  wymien(miejsce,
    el('h1', {}, 'Dane'),
    probny ? el('p', { class: 'blok', id: 'dane-probne' }, el('strong', {}, 'W trybie próbnym niczego się nie pobiera. '), 'Testy działają na sztucznych cenach, które program tworzy sam. Żeby pobrać prawdziwe ceny, uruchom program zwyczajnie, bez trybu próbnego.') : null,
    el('div', { class: 'dwie' },
      el('div', { class: 'blok' }, el('h2', {}, 'Klucz API'),
        el('p', { class: 'maly cichy' }, 'Klucz zostaje tylko na tym komputerze. Program nigdzie go nie pokazuje i nie zapisuje w wynikach.'), formularz),
      el('div', { class: 'blok' }, el('h2', {}, 'Pobieranie'),
        el('p', {}, `Dzisiejsze zużycie limitu: ${liczba(d.wywolania)} z ${liczba(d.limit)} wywołań.`),
        el('p', { class: 'maly' }, 'Folder z danymi: ', el('code', { style: 'overflow-wrap:anywhere' }, d.folder)),
        el('div', { class: 'przyciski' }, guziki), bladPobierania, postep)),
    probny ? null : stanMiejsce);
  rysujStan();
  if (ctx.stan?.praca) for (const f of ctx.sluchacze) f(ctx.stan.praca, false);
}
