import { pobierz, wyslij, usun, BladApi } from '../api.js';
import { el, pole, wybor, wymien, raz, bladPola, wWidoku, potwierdz, ogloś, nowyId } from '../dom.js';
import { liczba, naLiczbe, naDate, doPola, dzienIso, przesunDzien, odmien, strategii, chwila, dlugo } from '../format.js';
import { wspomnij, zapamietaj } from '../pamiec.js';
import { pasuje, wedlugNurtu } from '../szukaj.js';
import { nieczytelne } from '../bledy.js';
import { liczbyZTekstu, przyklad } from '../liczby.js';
import { pokazWynik, konfiguracji, lata, opisPozycji, ileProcent, WYBRANE } from './automat_wynik.js';

const NAJWYZSZY_KOSZT = 50;
const NAJMNIEJSZY_SPREAD = 0.1;
const NAJDLUZEJ_GODZIN = 168; // a week
const NAJWIECEJ_FINALISTOW = 5;
const PAMIETANYCH_WYBOROW = 200; // everything the screens remember has to fit in 64 KB
const ZOSTAJE = { godziny: 'zostają godziny ze strategii', dni: 'zostają dni ze strategii' };
const GRUPY = { ustawienia: 'Ustawienia klocków', interwaly: 'Interwały', wyjscia: 'SL, TP i czas trzymania', pora: 'Godziny i dni', klocki: 'Dodawanie i podmiana klocków' };
const Z_SZABLONU = 'szablon'; // in place of a mark: values that came just now with the user's template
let widok = null; // what was shown here last: 'formularz' or the id of a search

export async function pokaz(miejsce, [co, ktora], ctx) {
  const teraz = co && co !== 'nowe' ? co : 'formularz';
  const e = teraz === 'formularz' ? await formularz(miejsce, ktora, ctx) : await pokazWynik(miejsce, co, ctx);
  const inny = widok !== teraz;
  widok = teraz;
  return inny ? { ...e, przewin: 0 } : e;
}

const radio = (grupa, id, tekst, opis, atrybuty) => el('label', { class: 'wybor' }, el('input', { type: 'radio', name: grupa, id, ...atrybuty }),
  el('span', {}, tekst, opis ? el('span', { class: 'cichy maly druga-linia' }, opis) : null));

async function formularz(miejsce, wskazana, ctx) {
  const [sz, ust, lista, katalog] = await Promise.all([pobierz('/api/szukanie'), pobierz('/api/test'), pobierz('/api/strategie'), pobierz('/api/klocki')]);
  ctx.wstaw();
  const dobre = lista.filter((s) => s.definicja);
  const jest = (x) => dobre.some((s) => s.id === x);
  const zniknela = Boolean(wskazana) && !jest(wskazana);
  // Coming from „Strategie” means one strategy; that visit has its own memory, so that „everything overnight”
  // from the menu stays two clicks away.
  let jedna = zniknela ? null : wskazana || null;
  if (zniknela) ctx.zastap('#/automat');

  const dom = {
    ...sz.domyslne, od: ust.zakres.od, do: ust.zakres.do, koszty: ust.koszty,
    ...(jedna ? { szablon: (sz.szablony.find((s) => s.id === 'ustawienia' || s.nazwa.startsWith('Dostrój')) || {}).id ?? sz.domyslne.szablon, limit: { ...sz.domyslne.limit, konfiguracje: Math.min(...sz.limity.konfiguracje) } } : {}),
  };
  const z = wspomnij(jedna ? 'automat_jedna' : 'automat') || {};
  // A remembered choice that is partly gone stays smaller. Turning it into „all” would order fifty strategies in place of one.
  // An empty choice stays empty for the same reason.
  const zapamietane = !jedna && Array.isArray(z.strategie) ? z.strategie : null;
  const brakuje = (zapamietane || []).filter((x) => !jest(x)).length;
  const brakSzablonu = Boolean(z.szablon) && !sz.szablony.some((s) => s.id === z.szablon);
  const w = {
    strategie: jedna ? new Set([jedna]) : zapamietane ? new Set(zapamietane.filter(jest)) : 'wszystkie',
    szablon: brakSzablonu ? dom.szablon : z.szablon || dom.szablon,
    osie: brakSzablonu ? null : z.osie ?? null,
    wlasne: brakSzablonu ? {} : z.wlasne ?? {}, // per axis: numbers typed by the user
    odcisk: z.odcisk ?? null, // of the values behind the numbers in `osie` and of the axes in `wlasne`
    ile: Number.isInteger(z.limit?.konfiguracje) ? z.limit.konfiguracje : dom.limit.konfiguracje,
    minuty: Number.isFinite(z.limit?.minuty) ? z.limit.minuty : dom.limit.minuty ?? null,
    odznaczone: new Set(z.odznaczone || (Array.isArray(z.pary) ? ust.pary.map((p) => p.para).filter((p) => !z.pary.includes(p)) : [])),
    osobno: z.pary_osobno ?? dom.pary_osobno,
    od: z.od || dom.od, do: z.do || dom.do,
    koszty: { ...structuredClone(dom.koszty), ...structuredClone(z.koszty || {}) },
    finalistow: z.finalistow ?? dom.finalistow,
  };
  w.koszty.spread = { ...dom.koszty.spread, ...w.koszty.spread };
  let szablony = sz.szablony;

  const wszystkie = () => w.strategie === 'wszystkie';
  const wybrane = () => (wszystkie() ? dobre : dobre.filter((s) => w.strategie.has(s.id)));
  const zDanymi = ust.pary.filter((p) => p.sa_dane).map((p) => p.para);
  const pary = () => zDanymi.filter((p) => !w.odznaczone.has(p));
  const maWlasne = () => Object.keys(w.wlasne).length > 0;
  const inneKoszty = () => JSON.stringify(w.koszty) !== JSON.stringify(dom.koszty);
  // What is as it was is left out, so the program fills it in itself.
  const zlecenie = () => ({
    strategie: wszystkie() ? 'wszystkie' : [...w.strategie],
    szablon: w.szablon, osie: w.osie, wlasne: w.wlasne, limit: { konfiguracje: w.ile, minuty: w.minuty },
    pary: pary().length === ust.pary.length ? null : pary(), pary_osobno: w.osobno, finalistow: w.finalistow,
    ...(w.od === dom.od ? {} : { od: w.od }), ...(w.do === dom.do ? {} : { do: w.do }), ...(inneKoszty() ? { koszty: w.koszty } : {}),
  });

  const blad = el('p', { class: 'blad', role: 'alert' });
  const dodano = el('p', { role: 'status', id: 'dodano' });
  const podsumowanie = el('div', { id: 'podglad-szukania', 'aria-live': 'polite' });
  const powod = el('p', { id: 'powod-szukania' });
  const wKolejce = el('p', { class: 'maly cichy', id: 'stanie-w-kolejce' });
  const start = el('button', { type: 'button', class: 'glowny', id: 'uruchom-szukanie', title: 'Ctrl+Enter', 'aria-describedby': 'powod-szukania stanie-w-kolejce', onclick: raz(rozpocznij) }, 'Uruchom przeszukiwanie');
  const formatka = el('div', {});
  let zegar = 0;
  let pytanie = 0;
  let zServera = ''; // a reason that only the program knows
  let poleZServera = null; // the field where that reason stands
  let policzono = null; // the last answer about what the search would do
  let ruch = false;
  const niedopisane = new Set(); // axes with a list of numbers that cannot be read yet

  // --- what is wrong, and what the search will do

  function powodStartu() {
    if (!zDanymi.length) return 'Najpierw pobierz ceny na ekranie „Dane”.';
    if (!dobre.length) return 'Najpierw ułóż strategię.';
    if (!wybrane().length) return 'Zaznacz co najmniej jedną strategię.';
    if (!pary().length) return 'Zaznacz co najmniej jedną parę.';
    if (!dobraLiczba(w.ile)) return 'Wpisz, ile konfiguracji policzyć.';
    if (niedopisane.size) return `Popraw własne wartości: ${[...niedopisane].join(', ')}.`;
    const zle = formatka.querySelector('[aria-invalid]');
    if (zle) return wiecej.contains(zle) && !wiecej.open ? 'Popraw zaznaczone pola w „Więcej ustawień”.' : 'Popraw zaznaczone pola.';
    return zServera;
  }
  function stanStartu() {
    const t = powodStartu();
    start.disabled = Boolean(t);
    powod.textContent = t;
    wKolejce.textContent = !t && ruch ? 'Coś się teraz liczy. To przeszukiwanie stanie w kolejce i ruszy samo.' : '';
  }

  const zmienione = () => [
    [w.osie !== null || maWlasne(), 'wartości'], [pary().length !== zDanymi.length || w.osobno !== dom.pary_osobno, 'pary'], [w.od !== dom.od || w.do !== dom.do, 'daty'],
    [inneKoszty(), 'koszty'], [w.finalistow !== dom.finalistow, 'finaliści'], [w.minuty !== (dom.limit.minuty ?? null), 'limit czasu'],
  ].filter(([x]) => x).map(([, nazwa]) => nazwa);

  function zmieniono() {
    if (jedna && !(w.strategie instanceof Set && w.strategie.size === 1 && w.strategie.has(jedna))) {
      jedna = null; // another choice than the one brought here belongs to the memory of this screen
      ctx.zastap('#/automat');
    }
    zapamietaj(jedna ? 'automat_jedna' : 'automat', {
      ...(jedna ? {} : { strategie: wszystkie() ? null : [...w.strategie] }),
      szablon: w.szablon, osie: w.osie, wlasne: maWlasne() ? w.wlasne : null, odcisk: w.osie || maWlasne() ? w.odcisk : null, limit: { konfiguracje: w.ile, minuty: w.minuty }, odznaczone: [...w.odznaczone], pary_osobno: w.osobno,
      od: w.od === dom.od ? null : w.od, do: w.do === dom.do ? null : w.do, koszty: inneKoszty() ? w.koszty : null, finalistow: w.finalistow,
    });
    const inne = zmienione();
    zmienioneOpis.textContent = inne.length ? ` · zmienione: ${inne.join(', ')}` : ' · pary, daty, koszty, limit czasu, własny szablon';
    domyslneG.hidden = !inne.length && (Boolean(jedna) || wszystkie()) && w.szablon === dom.szablon && w.ile === dom.limit.konfiguracje;
    zServera = '';
    // Any change can remove a reason given by the program, also a change in another field: it has to be asked again.
    if (poleZServera && document.getElementById(`${poleZServera.k.id}-blad`)?.textContent === poleZServera.powod) bladPola(poleZServera.k, '');
    poleZServera = null;
    blad.textContent = dodano.textContent = '';
    stanStartu();
    clearTimeout(zegar);
    pytanie++;
    if (powodStartu()) wymien(podsumowanie);
    else zegar = setTimeout(podglad, 250);
  }

  /** True when an answer came and it is about what is chosen on the screen. */
  async function podglad() {
    const moje = ++pytanie;
    let o;
    const dlugoTrwa = setTimeout(() => { if (moje === pytanie) wymien(podsumowanie, el('p', { class: 'cichy' }, 'Sprawdzam, ile to potrwa…')); }, podsumowanie.firstChild ? 1000 : 0);
    try { o = await wyslij('/api/szukanie/podglad', zlecenie()); } catch (e) {
      clearTimeout(dlugoTrwa);
      if (moje !== pytanie || !ctx.zywy()) return false;
      wymien(podsumowanie);
      // numbers that this strategy does not have, or an axis that it no longer has
      const cudze = (e.pole === 'osie' && w.osie && Object.keys(w.osie).length) || (e.pole === 'wlasne' && maWlasne());
      if (cudze || (e.osie && !przyjmijOsie(e.osie))) return domyslneWartosci();
      if (e.status > 0) { przyPolu(e); stanStartu(); }
      return false;
    }
    clearTimeout(dlugoTrwa);
    if (moje !== pytanie || !ctx.zywy()) return false;
    if (!przyjmijOsie(o.osie)) return domyslneWartosci();
    policzono = o;
    if (!o.konfiguracji) zServera = 'Przy tych ustawieniach nie ma czego zmieniać. Wybierz inny szablon.';
    stanStartu();
    const teraz = ctx.stan?.proby;
    const wiecej = o.mozliwych > o.konfiguracji;
    // the usual range ends where the wrong prices begin
    const bledne = ust.zakres.skazone_od && w.do > ust.zakres.do ? `Od ${dzienIso(ust.zakres.skazone_od)} ceny u dostawcy mają błędy, a ten okres trafia do sprawdzianu. Domyślna data „Do” go omija.` : null;
    const uwagi = [bledne, ...o.ostrzezenia].filter(Boolean);
    wymien(podsumowanie,
      el('p', { class: 'ile-szukania' }, el('strong', {}, `${konfiguracji(o.konfiguracji)}, ${dlugo(o.sekund)}`), wiecej ? el('span', { class: 'cichy' }, ` Możliwych jest ${liczba(o.mozliwych)}.`) : null),
      el('p', {}, `Przesiew: ${lata(o.lata.przesiew)}. Sprawdzian: ${lata(o.lata.sprawdzian)}.`),
      el('p', {}, `Licznik prób wzrośnie o ok. ${liczba(o.nowych_prob)}${Number.isFinite(teraz) ? ` (teraz ${liczba(teraz)})` : ''} i już nie spadnie.`),
      uwagi.length ? el('div', { class: 'uwaga' }, uwagi.map((t) => el('p', {}, t))) : null);
    return true;
  }
  /** Draws what the program says can be changed. False: the values on the screen are about something else. */
  function przyjmijOsie(nowe) {
    if (w.odcisk === Z_SZABLONU) w.odcisk = odcisk(w.osie, nowe);
    if ((w.osie || maWlasne()) && nowe.length && w.odcisk !== odcisk(w.osie, nowe)) return false;
    osieDla = kogo();
    rysujOsie(nowe);
    return true;
  }
  /** The numbers were chosen in another strategy, or in this one before it was changed. */
  function domyslneWartosci() {
    w.osie = rysunekOsi = null;
    w.wlasne = {};
    niedopisane.clear();
    zmieniono();
    dodano.textContent = 'Zaznaczone wcześniej wartości nie pasują do tej strategii, więc wróciły domyślne.';
    return false;
  }

  function przyPolu(e) {
    let droga = String(e.pole || '');
    let k = null;
    while (droga && !k) {
      k = formatka.querySelector(`[data-droga="${CSS.escape(droga)}"]`);
      droga = droga.split('.').slice(0, -1).join('.');
    }
    if (!k) { zServera = e.message; return null; }
    k.closest('details')?.setAttribute('open', '');
    const zwiniete = k.closest('.wartosci[hidden]');
    if (zwiniete) formatka.querySelector(`[aria-controls="${zwiniete.id}"]`).click();
    if (!k.id) k.id = nowyId();
    bladPola(k, e.message);
    poleZServera = { k, powod: e.message };
    return k;
  }

  // --- which strategies

  const opisStrategii = el('span', { id: 'wybrane-strategie' });
  const zmienG = el('button', { type: 'button', class: 'maly', id: 'zmien-strategie', 'aria-expanded': 'false', 'aria-controls': 'wybor-strategii', onclick: () => {
    wyborStrategii.hidden = !wyborStrategii.hidden;
    zmienG.setAttribute('aria-expanded', String(!wyborStrategii.hidden));
    zmienG.textContent = wyborStrategii.hidden ? 'Zmień' : 'Zwiń';
    if (!wyborStrategii.hidden) wWidoku(listaStrategii, listaStrategii.querySelector('input:checked'));
  } }, 'Zmień');
  function opiszStrategie() {
    const x = wybrane();
    const gotowych = dobre.filter((s) => s.wbudowana).length;
    const wlasnych = dobre.length - gotowych;
    const czesci = [gotowych ? `${liczba(gotowych)} ${odmien(gotowych, 'gotowa', 'gotowe', 'gotowych')}` : '', wlasnych ? `${liczba(wlasnych)} ${odmien(wlasnych, 'własna', 'własne', 'własnych')}` : ''].filter(Boolean);
    wymien(opisStrategii, wszystkie() ? [el('strong', {}, 'Wszystkie'), ` (${czesci.join(', ')})`]
      : !x.length ? 'żadna'
        : x.length < 4 ? el('strong', {}, x.map((s) => s.definicja.nazwa).join(', ')) : [el('strong', {}, strategii(x.length)), `: ${x.slice(0, 2).map((s) => s.definicja.nazwa).join(', ')} i ${liczba(x.length - 2)} ${odmien(x.length - 2, 'inna', 'inne', 'innych')}`]);
  }
  const listaStrategii = el('div', { class: dobre.length > 10 ? 'wybor-strategii' : null });
  const szukaj = el('input', { type: 'search', id: 'szukaj-strategii', autocomplete: 'off', placeholder: 'nazwa albo słowo z opisu', oninput: () => rysujStrategie() });
  const widoczne = () => dobre.filter((s) => (!wszystkie() && w.strategie.has(s.id)) || pasuje(szukaj.value, s.definicja.nazwa, s.opis));
  function rysujStrategie() {
    tylkoWybrane.hidden = wszystkie();
    if (wszystkie()) return;
    const x = widoczne();
    wymien(listaStrategii, !x.length ? el('p', { class: 'cichy' }, szukaj.value.trim() ? 'Nic nie pasuje. Zmień szukane słowo.' : 'Lista strategii jest pusta.') : wedlugNurtu(x, katalog.klocki).map(([nurt, jego]) => [el('h3', {}, nurt), jego.map((s) => wybor(s.definicja.nazwa, {
      id: `strategia-${s.id}`, checked: w.strategie.has(s.id),
      onchange: (e) => { if (e.target.checked) w.strategie.add(s.id); else w.strategie.delete(s.id); innaStrategia(); },
    }))]));
  }
  // what the user's own template brings stays with it, also for another strategy
  const wlasneSzablonu = () => szablony.find((s) => s.id === w.szablon)?.zlecenie?.wlasne ?? {};
  function odNowaWartosci() { niedopisane.clear(); w.osie = null; w.wlasne = wlasneSzablonu(); w.odcisk = Z_SZABLONU; }
  function innaStrategia() { odNowaWartosci(); opiszStrategie(); zmieniono(); }
  const tylkoWybrane = el('div', {},
    el('div', { class: 'rzad' }, pole('Szukaj strategii', szukaj), el('div', { class: 'przyciski' },
      el('button', { type: 'button', class: 'maly', id: 'zaznacz-widoczne', onclick: () => { for (const s of widoczne()) w.strategie.add(s.id); rysujStrategie(); innaStrategia(); } }, 'Zaznacz widoczne'),
      el('button', { type: 'button', class: 'maly', id: 'odznacz-strategie', onclick: () => { w.strategie = new Set(); rysujStrategie(); innaStrategia(); } }, 'Odznacz wszystkie'))),
    listaStrategii);
  const wyborStrategii = el('div', { id: 'wybor-strategii', hidden: true },
    radio('zakres-strategii', 'strategie-wszystkie', 'Wszystkie strategie', 'także te, które dojdą później', { checked: wszystkie(), onchange: () => { w.strategie = 'wszystkie'; rysujStrategie(); innaStrategia(); } }),
    radio('zakres-strategii', 'strategie-wybrane', 'Tylko zaznaczone', null, { checked: !wszystkie(), onchange: () => { w.strategie = new Set(); rysujStrategie(); innaStrategia(); } }),
    tylkoWybrane);

  // --- what to change and how much of it

  const listaSzablonow = el('div', {});
  const bladSzablonu = el('p', { class: 'blad', role: 'alert' });
  function rysujSzablony() {
    wymien(listaSzablonow, szablony.map((s) => el('div', { class: 'szablon' },
      radio('szablon', `szablon-${s.id}`, s.nazwa, s.opis, { checked: s.id === w.szablon, onchange: () => wybierzSzablon(s) }),
      s.wlasny ? el('button', { type: 'button', class: 'maly', id: `usun-szablon-${s.id}`, 'aria-label': `Usuń szablon ${s.nazwa}`, onclick: raz(() => usunSzablon(s)) }, 'Usuń') : null)));
  }
  /** The user's own template brings back also the pairs, dates, costs and limits it was saved with. */
  function wybierzSzablon(s) {
    w.szablon = s.id;
    odNowaWartosci();
    zmieniono();
    if (!s.zlecenie) return;
    zapamietaj(jedna ? 'automat_jedna' : 'automat', { ...s.zlecenie, szablon: s.id, osie: null, odcisk: Z_SZABLONU, ...(jedna ? {} : { strategie: wszystkie() ? null : [...w.strategie] }) });
    ctx.odNowa();
  }
  async function usunSzablon(s) {
    if (!await potwierdz('Usunąć szablon?', `Szablonu „${s.nazwa}” nie da się przywrócić. Wyniki przeszukiwań zostają.`, 'Usuń szablon')) return;
    bladSzablonu.textContent = '';
    try { await usun(`/api/szukanie/szablony/${encodeURIComponent(s.id)}`); } catch (e) { bladSzablonu.textContent = e.message; return; }
    if (!ctx.zywy()) return;
    szablony = szablony.filter((x) => x.id !== s.id);
    if (w.szablon === s.id) { w.szablon = dom.szablon; odNowaWartosci(); }
    rysujSzablony();
    zmieniono();
    listaSzablonow.querySelector('input:checked')?.focus();
  }

  /** A field for a number. The frame of an error comes when the field is left, not in the middle of typing. */
  function poleLiczby({ etykieta, id, droga, wartosc, jednostka, domyslna, dobra, zla, ustaw, pusta = false, opis }) {
    const uwaga = el('p', { class: 'pomoc' });
    const opisz = (v) => { uwaga.textContent = opis || (domyslna === undefined || v === domyslna ? '' : `domyślnie ${doPola(domyslna)}`); };
    const i = el('input', {
      id, class: 'liczba', inputmode: 'decimal', autocomplete: 'off', value: doPola(wartosc), 'data-droga': droga,
      oninput: () => {
        const brak = !i.value.trim();
        const v = brak && pusta ? null : naLiczbe(i.value);
        ustaw(Number.isNaN(v) ? i.value : v);
        opisz(v);
        if (v === null || dobra(v)) bladPola(i, '');
        else if (brak) bladPola(i, zla);
        zmieniono();
      },
      onchange: () => { bladPola(i, (pusta && !i.value.trim()) || dobra(naLiczbe(i.value)) ? '' : zla); zmieniono(); },
    });
    opisz(wartosc);
    const p = pole(etykieta, i, jednostka ? el('span', { class: 'cichy' }, jednostka) : null);
    p.append(uwaga);
    if (wartosc !== null && !dobra(wartosc)) bladPola(i, zla);
    return p;
  }
  const dobraLiczba = (v) => Number.isInteger(v) && v >= 1 && v <= sz.limity.maks;
  const zlaLiczba = `Wpisz liczbę od 1 do ${liczba(sz.limity.maks)}.`;
  const gotowe = sz.limity.konfiguracje;
  const wlasnaIle = el('input', {
    id: 'ile-wlasne', class: 'liczba krotkie', inputmode: 'numeric', autocomplete: 'off', 'aria-label': 'Własna liczba konfiguracji', 'data-droga': 'limit.konfiguracje',
    value: gotowe.includes(w.ile) ? '' : doPola(w.ile),
    oninput: () => { document.getElementById('ile-inne').checked = true; w.ile = naLiczbe(wlasnaIle.value); if (dobraLiczba(w.ile)) bladPola(wlasnaIle, ''); zmieniono(); },
    onchange: () => { bladPola(wlasnaIle, dobraLiczba(naLiczbe(wlasnaIle.value)) ? '' : zlaLiczba); zmieniono(); },
  });
  const ileKonfiguracji = el('fieldset', { 'data-droga': 'limit' }, el('legend', {}, 'Ile konfiguracji'),
    gotowe.map((n, i) => radio('ile', `ile-${n}`, `Do ${liczba(n)}${i === gotowe.length - 1 ? ', na noc' : ''}`, null, { checked: w.ile === n, onchange: () => { w.ile = n; bladPola(wlasnaIle, ''); zmieniono(); } })),
    el('div', { class: 'zmiana wlasna-liczba' }, radio('ile', 'ile-inne', 'Własna liczba', null, { checked: !gotowe.includes(w.ile), onchange: () => { wlasnaIle.focus(); w.ile = naLiczbe(wlasnaIle.value); bladPola(wlasnaIle, dobraLiczba(w.ile) ? '' : zlaLiczba); zmieniono(); } }), wlasnaIle),
    el('p', { class: 'maly cichy' }, 'Więcej konfiguracji to więcej szans na dobry wynik przez przypadek, dlatego o werdykcie decydują osobne lata.'));

  // --- more settings: values

  const osieMiejsce = el('div', { id: 'osie', 'data-droga': 'osie' });
  let osie = [];
  let osieDla = null; // the template and the strategies that `osie` is about
  let rysunekOsi = null;
  const kogo = () => JSON.stringify([w.szablon, zlecenie().strategie]);
  /** A short mark of the strategy and of the chosen values in words: under the same number another strategy has another value. */
  function odcisk(numery, zListy = osie) {
    // no numbers mean the usual values, and the program writes the usual ones down as no numbers
    const jego = (o) => (numery ? numery[o.klucz] || [] : domyslne(o));
    const slowa = zListy.filter((o) => jego(o).length || w.wlasne[o.klucz]).map((o) => [o.klucz, jego(o).map((i) => o.wartosci[i]), ...(w.wlasne[o.klucz] ? [o.nazwa, w.wlasne[o.klucz]] : [])]);
    let h = 0;
    for (const znak of JSON.stringify([zlecenie().strategie, slowa])) h = Math.imul(h ^ znak.codePointAt(0), 16777619);
    return h;
  }
  /** Rebuilt only when there are other things to change; the answer that follows a click must not take the focus away. */
  function rysujOsie(nowe) {
    const klucz = JSON.stringify([w.szablon, wszystkie() ? '' : [...w.strategie], nowe.map((o) => [o.klucz, o.wartosci, o.domyslnie])]);
    if (rysunekOsi === klucz) return;
    rysunekOsi = klucz;
    osie = nowe;
    if (!osie.length) {
      wymien(osieMiejsce, el('p', { class: 'maly cichy' }, wybrane().length === 1 ? 'W tym szablonie nie ma wartości do wyboru.' : 'Przy wielu strategiach program dobiera wartości sam. Wybierzesz je, gdy zaznaczysz jedną strategię.'));
      return;
    }
    const nazwy = [...new Set(osie.map((o) => o.grupa))];
    wymien(osieMiejsce,
      el('p', { class: 'maly cichy' }, 'Obecna wartość jest zawsze w zestawie. Odznacz to, czego program ma nie zmieniać.'),
      nazwy.map((g) => el('div', {}, el('h3', {}, GRUPY[g] || g), osie.filter((o) => o.grupa === g).map(jednaOs))),
      el('p', {}, el('button', { type: 'button', class: 'maly', id: 'osie-domyslne', onclick: () => { odNowaWartosci(); rysunekOsi = null; rysujOsie(osie); zmieniono(); document.getElementById('osie-domyslne').focus(); } }, 'Przywróć domyślne wartości')));
  }
  // some values are another idea and not a tuning of this one, so the program leaves them alone until asked
  const domyslne = (o) => (o.domyslnie === false ? [] : [...o.wartosci.keys()]);
  const wlaczone = (o) => new Set(w.osie ? w.osie[o.klucz] || [] : domyslne(o));
  function ustawOs(o, ktore) {
    const pelne = Object.fromEntries(osie.map((x) => [x.klucz, x === o ? [...ktore].sort((a, b) => a - b) : [...wlaczone(x)]]));
    w.osie = osie.every((x) => pelne[x.klucz].length === domyslne(x).length) ? null : Object.fromEntries(Object.entries(pelne).filter(([, v]) => v.length));
    w.odcisk = odcisk(w.osie);
    zmieniono();
  }
  function ustawWlasne(o, liczby) {
    const { [o.klucz]: _, ...reszta } = w.wlasne;
    w.wlasne = liczby.length ? { ...reszta, [o.klucz]: liczby } : reszta;
    w.odcisk = odcisk(w.osie);
  }
  function jednaOs(o) {
    const id = nowyId('os');
    const zapisz = (liczby) => liczby.map(doPola).join(' ');
    const calosc = el('input', { type: 'checkbox', id: `${id}-cala`, 'data-os': o.klucz, onchange: () => {
      const liczby = calosc.checked ? wlasneSzablonu()[o.klucz] : []; // what the user's template has here comes back
      if (wlasne && liczby) { wlasne.value = zapisz(liczby); bladPola(wlasne, ''); wpisane(); }
      ustawOs(o, calosc.checked ? new Set(o.wartosci.keys()) : new Set());
      pokazStan();
    } });
    const pojedyncze = o.wartosci.map((t, i) => wybor(t, { onchange: (e) => { const x = wlaczone(o); if (e.target.checked) x.add(i); else x.delete(i); ustawOs(o, x); pokazStan(); } }));
    const wlasne = o.pole ? el('input', {
      id: `${id}-wlasne`, autocomplete: 'off', placeholder: przyklad(o.pole), value: zapisz(w.wlasne[o.klucz] || []), 'data-droga': `wlasne.${o.klucz}`,
      oninput: () => { if (!wpisane()) bladPola(wlasne, ''); zmieniono(); pokazStan(); },
      onchange: () => { const zle = wpisane(); if (zle) bladPola(wlasne, zle); },
    }) : null;
    /** Takes over what is typed; the answer is what is wrong with it. */
    function wpisane() {
      const x = liczbyZTekstu(wlasne.value);
      if (x.zle) niedopisane.add(o.nazwa); else niedopisane.delete(o.nazwa);
      ustawWlasne(o, x.liczby);
      return x.zle;
    }
    // written like the values of the list, where some have the unit in them; the list may be empty in the user's template
    const jednostka = (o.pole?.jednostka || '').replace(/^(?=[^%])/, ' ');
    const zJednostka = !o.wartosci.length || o.wartosci[0].endsWith(jednostka) ? jednostka : '';
    const poleWlasnych = wlasne ? pole('Własne wartości', wlasne) : null;
    poleWlasnych?.append(el('p', { class: 'pomoc' }, `Od ${doPola(o.pole.min)} do ${doPola(o.pole.maks)}, co ${doPola(o.pole.krok)}${o.pole.jednostka ? ` (${o.pole.jednostka})` : ''}. Dojdą do zaznaczonych.`));
    const lista_ = el('div', { class: 'wartosci', id: `${id}-wartosci`, hidden: true }, el('div', { class: 'formacje' }, pojedyncze), poleWlasnych);
    const swoja = o.klucz in ZOSTAJE && wybrane()[0]?.definicja[o.klucz]?.length; // the user gave them, so the program says why it leaves them alone
    const skrot = el('span', { class: 'cichy maly' });
    const guzik = el('button', { type: 'button', class: 'maly', 'aria-expanded': 'false', 'aria-controls': `${id}-wartosci`, 'aria-label': `Wartości: ${o.nazwa}`, onclick: () => { lista_.hidden = !lista_.hidden; guzik.setAttribute('aria-expanded', String(!lista_.hidden)); } }, 'Wartości');
    function pokazStan() {
      const x = wlaczone(o);
      const moje = w.wlasne[o.klucz] || [];
      calosc.checked = x.size + moje.length > 0;
      calosc.indeterminate = calosc.checked && x.size < o.wartosci.length;
      pojedyncze.forEach((p, i) => { p.querySelector('input').checked = x.has(i); });
      const t = [...[...x].sort((a, b) => a - b).map((i) => o.wartosci[i]), ...moje.map((x) => `${doPola(x)}${zJednostka}`)];
      skrot.textContent = !t.length ? ` · ${o.domyslnie !== false ? 'bez zmian' : swoja ? ZOSTAJE[o.klucz] : 'domyślnie wyłączone'}` : ` · ${t.slice(0, 5).join(', ')}${t.length > 5 ? ` i jeszcze ${liczba(t.length - 5)}` : ''}`;
    }
    pokazStan();
    return el('div', { class: 'os' }, el('div', { class: 'os-gora' }, el('label', { class: 'wybor' }, calosc, el('span', {}, o.nazwa, skrot)), guzik), lista_);
  }

  // --- more settings: pairs, dates, costs, limits

  const naEkran = (co) => (naDate(w[co]) ? dzienIso(co === 'do' ? przesunDzien(w.do, -1) : w.od) : w[co]);
  const granice = { od: ust.zakres.min, do: przesunDzien(ust.zakres.maks, -1) };
  const daty = {};
  // The program counts up to midnight before `do`; on the screen „Do” is the last day that is counted.
  function sprawdzDaty() {
    const d = { od: naDate(daty.od.value), do: naDate(daty.do.value) };
    const powody = {};
    for (const [co, nazwa] of [['od', 'Od'], ['do', 'Do']]) {
      if (!daty[co].value.trim()) powody[co] = `Podaj datę „${nazwa}”.`;
      else if (!d[co]) powody[co] = `Wpisz datę w postaci ${dzienIso(granice[co])}.`;
      else if (d[co] < granice.od) powody[co] = `Najwcześniej ${dzienIso(granice.od)}.`;
      else if (d[co] > granice.do) powody[co] = `Najpóźniej ${dzienIso(granice.do)}.${ust.zakres.skazone_od ? ' Późniejsze lata są w sejfie.' : ''}`;
    }
    if (!powody.od && !powody.do && d.od > d.do) powody.do = 'Data „Do” jest wcześniejsza niż „Od”.';
    for (const co of ['od', 'do']) bladPola(daty[co], powody[co] || '');
    w.od = d.od || daty.od.value;
    w.do = d.do ? przesunDzien(d.do, 1) : daty.do.value;
  }
  const data = (co, etykieta) => {
    daty[co] = el('input', {
      id: `data-${co}`, class: 'data', value: naEkran(co), placeholder: 'DD.MM.RRRR', maxlength: 10, inputmode: 'numeric', autocomplete: 'off', 'data-droga': co,
      oninput: () => {
        if (naDate(daty[co].value) || !daty[co].value.trim() || daty[co].getAttribute('aria-invalid')) sprawdzDaty();
        else w[co] = daty[co].value;
        zmieniono();
      },
      onchange: () => { sprawdzDaty(); daty[co].value = naEkran(co); zmieniono(); },
    });
    return pole(etykieta, daty[co]);
  };
  const koszt = (etykieta, id, droga, od, wez, ustaw) => poleLiczby({
    etykieta, id, droga: `koszty.${droga}`, wartosc: wez(w.koszty), domyslna: wez(dom.koszty), jednostka: 'pips', ustaw,
    dobra: (v) => typeof v === 'number' && v >= od && v <= NAJWYZSZY_KOSZT, zla: `Wpisz liczbę od ${doPola(od)} do ${NAJWYZSZY_KOSZT}, np. 1,2.`,
  });

  const nazwaSzablonu = el('input', { id: 'nazwa-szablonu', autocomplete: 'off', maxlength: 80, 'data-droga': 'nazwa', oninput: () => bladPola(nazwaSzablonu, '') });
  const poZapisieSzablonu = el('p', { class: 'maly', role: 'status' });
  const zapiszSzablon = el('button', { type: 'button', id: 'zapisz-szablon', onclick: raz(async () => {
    poZapisieSzablonu.textContent = '';
    const nazwa = nazwaSzablonu.value.trim();
    if (!nazwa) { bladPola(nazwaSzablonu, 'Podaj nazwę szablonu.'); nazwaSzablonu.focus(); return; }
    try {
      const { id } = await wyslij('/api/szukanie/szablony', { nazwa, zlecenie: zlecenie() });
      const nowe = (await pobierz('/api/szukanie')).szablony;
      if (!ctx.zywy()) return;
      szablony = nowe;
      w.szablon = id;
      w.osie = null;
      nazwaSzablonu.value = '';
      rysujSzablony();
      zmieniono();
      poZapisieSzablonu.textContent = `Zapisano szablon „${nazwa}”. Jest na liście „Co zmieniać”.`;
    } catch (e) { bladPola(nazwaSzablonu, e.message); nazwaSzablonu.focus(); }
  }) }, 'Zapisz jako szablon');

  const zmienioneOpis = el('span', { class: 'cichy maly', id: 'zmienione' });
  const domyslneG = el('button', { type: 'button', class: 'maly', id: 'domyslne-szukania', onclick: () => { zapamietaj(jedna ? 'automat_jedna' : 'automat', null); ctx.odNowa(); } }, 'Przywróć domyślne');
  const bezDanych = ust.pary.filter((p) => !p.sa_dane);
  const wiecej = el('details', { id: 'wiecej', ontoggle: () => stanStartu() }, el('summary', {}, 'Więcej ustawień', zmienioneOpis),
    el('fieldset', {}, el('legend', {}, 'Wartości do sprawdzenia'), osieMiejsce),
    el('fieldset', { 'data-droga': 'pary', id: 'pary' }, el('legend', {}, 'Pary'),
      el('div', { class: 'formacje' }, ust.pary.map((p) => wybor(p.sa_dane ? p.para : `${p.para} (brak danych)`, {
        id: `para-${p.para}`, checked: p.sa_dane && !w.odznaczone.has(p.para), disabled: !p.sa_dane,
        onchange: (e) => { if (e.target.checked) w.odznaczone.delete(p.para); else w.odznaczone.add(p.para); bladPola(document.getElementById('pary'), ''); zmieniono(); },
      }))),
      bezDanych.length ? el('p', {}, 'Dla części par nie ma jeszcze cen. ', el('a', { href: '#/dane' }, 'Pobierz je na ekranie „Dane”'), '.') : null,
      wybor(['Sprawdź też każdą parę osobno', el('span', { class: 'cichy maly druga-linia' }, 'Każda konfiguracja liczy się wtedy razem i na każdej parze z osobna. Na jednej parze transakcji jest mało, więc rzadko wystarcza ich do werdyktu.')],
        { id: 'pary-osobno', checked: w.osobno, onchange: (e) => { w.osobno = e.target.checked; zmieniono(); } })),
    el('fieldset', {}, el('legend', {}, 'Zakres dat'),
      el('div', { class: 'rzad od-gory' }, data('od', 'Od'), data('do', 'Do')),
      el('p', { class: 'maly cichy' }, 'Program dzieli ten zakres na pół: wcześniejsze lata to przesiew, późniejsze to sprawdzian. Granicy nie da się przesunąć, bo wybór wygodnego podziału też byłby szukaniem szczęścia.')),
    el('fieldset', {}, el('legend', {}, 'Koszty'),
      el('div', { class: 'rzad od-gory' },
        Object.keys(dom.koszty.spread).map((p) => koszt(`Spread ${p}`, `spread-${p}`, `spread.${p}`, NAJMNIEJSZY_SPREAD, (k) => k.spread[p], (x) => { w.koszty.spread[p] = x; })),
        koszt('Poślizg', 'poslizg', 'poslizg', 0, (k) => k.poslizg, (x) => { w.koszty.poslizg = x; }),
        koszt('Swap za noc', 'swap', 'swap', 0, (k) => k.swap, (x) => { w.koszty.swap = x; }))),
    el('fieldset', {}, el('legend', {}, 'Limity'),
      el('div', { class: 'rzad od-gory' },
        poleLiczby({
          etykieta: 'Przesiew najdłużej', id: 'godziny-przesiewu', droga: 'limit.minuty', wartosc: w.minuty === null ? null : w.minuty / 60, jednostka: 'godz.', pusta: true,
          opis: 'Puste pole: bez limitu. Po tym czasie wynik powstanie z tego, co już policzono.', zla: `Wpisz liczbę godzin do ${NAJDLUZEJ_GODZIN}, np. 6 albo 1,5.`,
          dobra: (v) => typeof v === 'number' && v > 0 && v <= NAJDLUZEJ_GODZIN, ustaw: (v) => { w.minuty = typeof v === 'number' ? Math.max(1, Math.round(v * 60)) : v; },
        }),
        pole('Finalistów najwyżej', el('select', { id: 'finalistow', 'data-droga': 'finalistow', value: String(w.finalistow), onchange: (e) => { w.finalistow = Number(e.target.value); zmieniono(); } },
          Array.from({ length: NAJWIECEJ_FINALISTOW }, (_, i) => el('option', { value: String(i + 1) }, i + 1))))),
      el('p', { class: 'maly cichy' }, 'Każdy finalista zostaje w rachunku na zawsze i podnosi poprzeczkę następnym strategiom.')),
    el('fieldset', {}, el('legend', {}, 'Własny szablon'),
      el('div', { class: 'rzad od-gory' }, pole('Nazwa szablonu', nazwaSzablonu), el('div', { class: 'do-pola' }, zapiszSzablon)), poZapisieSzablonu,
      el('p', { class: 'maly cichy' }, 'Szablon pamięta wszystko, co tu ustawiono, oprócz wyboru strategii. Pojawi się na liście „Co zmieniać”.')));

  // --- running

  async function rozpocznij(e) {
    if (e?.detail > 1 || powodStartu()) return; // the second half of a double click would add the same search again
    blad.textContent = dodano.textContent = '';
    // The user's template keeps values too, and the program writes both down in the order as numbers.
    const wartosci = wybrane().length === 1 && (w.osie || maWlasne() || szablony.find((s) => s.id === w.szablon)?.wlasny);
    if (wartosci && osieDla !== kogo()) { // nobody has said yet what the remembered numbers mean now
      clearTimeout(zegar);
      if (!await podglad() || powodStartu()) return;
    }
    const slad = wartosci && odcisk(w.osie);
    try {
      const { id } = await wyslij('/api/szukanie', zlecenie());
      if (wartosci) zapamietaj(WYBRANE, Object.fromEntries([...Object.entries(wspomnij(WYBRANE) || {}), [id, slad]].slice(-PAMIETANYCH_WYBOROW)));
      if (!ctx.zywy()) return;
      await Promise.all([kolejka.odswiez(true), ctx.odswiez()]);
      dodano.textContent = `Dodano do kolejki: ${kolejka.nazwa(id) || 'przeszukiwanie'}.`;
    } catch (x) {
      const k = przyPolu(x);
      if (k) (k.matches('input, select') ? k : k.querySelector('input, select, button'))?.focus();
      else blad.textContent = x.message;
      zServera = '';
      stanStartu();
    }
  }
  const kolejka = listaSzukan(sz.pozycje, ctx);

  rysujStrategie();
  opiszStrategie();
  rysujSzablony();
  wymien(formatka, el('div', { class: 'dwie automat' },
    el('div', { class: 'blok' },
      el('fieldset', { 'data-droga': 'strategie', id: 'strategie-szukania' }, el('legend', {}, 'Strategie'), el('div', { class: 'przyciski' }, opisStrategii, zmienG), wyborStrategii),
      el('fieldset', { 'data-droga': 'szablon', id: 'szablony' }, el('legend', {}, 'Co zmieniać'), listaSzablonow, bladSzablonu),
      ileKonfiguracji, wiecej),
    el('div', {},
      el('div', { class: 'blok' }, el('h2', {}, 'Start'),
        el('div', { class: 'przed-startem' }, podsumowanie, powod),
        el('div', { class: 'przyciski' }, start, domyslneG, wKolejce), blad, dodano,
        el('p', { class: 'maly cichy' }, 'Komputer nie zaśnie, dopóki program liczy. Klapę laptopa zostaw otwartą. Po zamknięciu programu przeszukiwanie ruszy następnym razem od miejsca, w którym stanęło.')),
      kolejka.wezel)));

  wymien(miejsce,
    el('h1', { tabindex: -1 }, 'Automat'),
    zniknela ? el('p', { class: 'uwaga', role: 'status' }, 'Nie ma już tej strategii na liście. Wybierz inną.') : null,
    brakuje ? el('p', { class: 'uwaga', role: 'status', id: 'brakuje-strategii' }, `${brakuje === 1 ? 'Jednej' : liczba(brakuje)} strategii z ostatniego wyboru nie ma już na liście. ${wybrane().length ? 'Zaznaczone są pozostałe.' : 'Zaznacz inne.'}`) : null,
    brakSzablonu ? el('p', { class: 'uwaga', role: 'status', id: 'brak-szablonu' }, `Zapamiętanego szablonu nie ma już na liście. Zaznaczony jest „${sz.szablony.find((s) => s.id === w.szablon).nazwa}”.`) : null,
    nieczytelne(sz.nieczytelne || [], { co: 'wyniki', jeden: 'Nie wczytano 1 przeszukiwania.', wiele: 'Nie wczytano przeszukiwań', uwaga: 'Pozostałe działają. Próby z tych przeszukiwań zostają w liczniku.' }),
    dobre.length ? null : el('p', { class: 'pusto' }, 'Nie ma jeszcze żadnej strategii. ', el('a', { href: '#/strategie/nowa' }, 'Ułóż pierwszą na ekranie „Strategie”'), '.'),
    el('p', { class: 'wstep' }, 'Program sam układa konfiguracje i liczy je na wcześniejszych latach (przesiew). Kilka najlepszych testuje potem na latach, których do wyboru nie używał (sprawdzian).'),
    formatka);
  sprawdzDaty();
  if (!gotowe.includes(w.ile) && !dobraLiczba(w.ile)) bladPola(wlasnaIle, zlaLiczba);
  if (wiecej.querySelector('[aria-invalid]')) wiecej.open = true; // a remembered value that no longer fits
  zmieniono();

  ctx.naStan((p, koniec) => {
    const teraz = p.stan === 'trwa';
    if (teraz !== ruch) { ruch = teraz; stanStartu(); }
    kolejka.odswiez();
    if (koniec && policzono) zegar = setTimeout(podglad, 0); // the counter of trials has grown
  });
  return { uruchom: () => start.click(), zamknij: () => clearTimeout(zegar) };
}

// --- the queue and what is ready

function listaSzukan(poczatkowe, ctx) {
  const wiersze = new Map();
  const kolejka = el('ul', { class: 'szukania', id: 'kolejka' });
  const gotowe = el('ul', { class: 'szukania', id: 'gotowe-szukania' });
  const pustaKolejka = el('p', { class: 'cichy', id: 'pusta-kolejka' }, 'Nic nie czeka. Uruchomione przeszukiwanie pokaże tu swój postęp.');
  const blokGotowych = el('div', { class: 'blok' }, el('h2', {}, 'Gotowe'), gotowe);
  const tytul = el('h2', { tabindex: -1 }, 'Kolejka');
  const bladListy = el('p', { class: 'blad', role: 'alert' });
  const ukryte = el('p', { id: 'ukryte-szukanie', role: 'status' });
  const pokazUkrytych = wybor('', { id: 'pokaz-ukryte-szukania', onchange: () => rysuj(ostatnie) });
  let ostatnie = [];
  let trwaPytanie = null;

  function wiersz(p) {
    const opis = el('p', { class: 'opis-szukania' });
    const pasek = el('progress', { max: 100, 'aria-label': `Postęp: ${p.nazwa}` });
    const przyciski = el('div', { class: 'przyciski' });
    const blad = el('p', { class: 'blad', role: 'alert' });
    const wezel = el('li', { 'data-szukanie': p.id }, el('div', { class: 'szukanie-gora' }, el('strong', {}, p.nazwa), przyciski), opis, pasek, blad);
    let stan = null;
    let zestaw = null; // of buttons
    const akcja = (tekst, wTrakcie, f, atrybuty) => el('button', {
      type: 'button', class: 'maly', 'aria-label': `${tekst}: ${p.nazwa}`, ...atrybuty,
      onclick: raz(async (e) => {
        const g = e.currentTarget;
        blad.textContent = '';
        if (wTrakcie) g.textContent = wTrakcie;
        try { if (await f() === false) return; await odswiez(true); } catch (x) { blad.textContent = x.message; g.textContent = tekst; }
      }),
    }, tekst);
    const wyslijDo = (co) => () => wyslij(`/api/szukanie/${encodeURIComponent(p.id)}/${co}`);
    const ukryj = () => akcja('Ukryj', null, async () => { await wyslijDo('ukryj')(); pokazUkryte(p, wezel.parentElement); });
    const zListy = (ukryty) => (ukryty ? akcja('Przywróć', null, () => wyslij(`/api/szukanie/${encodeURIComponent(p.id)}/ukryj`, { ukryty: false })) : ukryj());
    const wstrzymaj = () => akcja('Wstrzymaj', 'Wstrzymuję…', async () => {
      await wyslijDo('wstrzymaj')();
      // it stops only between two portions, and until then the button should not come back
      for (await odswiez(true); stan === 'trwa' && ctx.zywy(); await odswiez(true)) await new Promise((t) => { setTimeout(t, 700); });
    });
    const PRZYCISKI = {
      trwa: () => [wstrzymaj()],
      'czeka od nowa': () => [wstrzymaj()], // it has already begun, so its trials count and it can no longer be removed
      czeka: () => [akcja('Usuń', null, async () => await potwierdz('Usunąć z kolejki?', `„${p.nazwa}” jeszcze nie ruszyło, więc nic nie przepadnie poza ustawieniami.`, 'Usuń z kolejki') && usun(`/api/szukanie/${encodeURIComponent(p.id)}`))],
      wstrzymane: (u) => [akcja('Wznów', null, wyslijDo('wznow')), zListy(u)],
      blad: (u) => [akcja('Spróbuj ponownie', null, wyslijDo('wznow')), zListy(u)],
      gotowe: (u) => [el('a', { class: 'przycisk maly', href: `#/automat/${p.id}`, 'aria-label': `Zobacz wynik: ${p.nazwa}` }, 'Zobacz wynik'), zListy(u)],
    };
    return {
      wezel,
      nazwa: p.nazwa,
      pokaz(x) {
        const t = `${opisPozycji(x)}${x.stan === 'gotowe' ? ` · ${chwila(x.kiedy)}` : ''}`;
        if (opis.textContent !== t) opis.textContent = t;
        opis.classList.toggle('blad', x.stan === 'blad');
        pasek.hidden = !(x.stan === 'trwa' || (x.stan === 'wstrzymane' && x.policzone));
        pasek.value = ileProcent(x);
        const klucz = x.stan === 'czeka' && (x.policzone || x.etap) ? 'czeka od nowa' : x.stan;
        if (zestaw === `${klucz} ${x.ukryty}`) return;
        if (stan && stan !== x.stan && ['blad', 'wstrzymane'].includes(x.stan)) ogloś(`${p.nazwa}. ${t}`);
        stan = x.stan;
        zestaw = `${klucz} ${x.ukryty}`;
        const fokus = przyciski.contains(document.activeElement);
        wymien(przyciski, (PRZYCISKI[klucz] || (() => []))(x.ukryty));
        if (fokus) (przyciski.firstChild || tytul).focus();
      },
    };
  }

  /** Hidden by mistake comes back with one click, so hiding does not ask first. */
  function pokazUkryte(p, lista) {
    const przywroc = el('button', { type: 'button', class: 'maly', 'aria-label': `Przywróć: ${p.nazwa}`, onclick: raz(async () => {
      bladListy.textContent = '';
      try { await wyslij(`/api/szukanie/${encodeURIComponent(p.id)}/ukryj`, { ukryty: false }); await odswiez(true); } catch (e) { bladListy.textContent = e.message; return; }
      ukryte.remove();
      wymien(ukryte);
      (wiersze.get(p.id)?.wezel.querySelector('a, button') || tytul).focus();
    }) }, 'Przywróć');
    wymien(ukryte, `Ukryto: ${p.nazwa}. `, przywroc);
    lista.before(ukryte);
    przywroc.focus();
  }

  /** Only what is out of its place moves. */
  function uloz(lista, wezly) {
    let nastepny = lista.firstChild;
    for (const x of wezly) {
      if (x === nastepny) nastepny = x.nextSibling;
      else lista.insertBefore(x, nastepny);
    }
  }

  function rysuj(wszystkie) {
    ostatnie = wszystkie;
    const ilu = wszystkie.filter((p) => p.ukryty).length;
    pokazUkrytych.querySelector('span').textContent = `Pokaż ukryte (${liczba(ilu)})`;
    const pole = pokazUkrytych.querySelector('input');
    if (!ilu && pole === document.activeElement) tytul.focus();
    if (!ilu) pole.checked = false; // out of sight, it would keep the next hidden one on the list
    pokazUkrytych.hidden = !ilu;
    const pozycje = wszystkie.filter((p) => !p.ukryty || pole.checked);
    const obecne = new Set(pozycje.map((p) => p.id));
    for (const [id, x] of wiersze) {
      if (obecne.has(id)) continue;
      const fokus = x.wezel.contains(document.activeElement);
      x.wezel.remove();
      wiersze.delete(id);
      if (fokus) tytul.focus();
    }
    for (const p of pozycje) if (!wiersze.has(p.id)) wiersze.set(p.id, wiersz(p));
    const zFokusem = pozycje.map((p) => wiersze.get(p.id).wezel).find((x) => x.contains(document.activeElement));
    const wezly = (saGotowe) => pozycje.filter((p) => (p.stan === 'gotowe') === saGotowe).map((p) => wiersze.get(p.id).wezel);
    uloz(gotowe, wezly(true).reverse()); // the program gives the oldest first
    uloz(kolejka, wezly(false));
    for (const p of pozycje) wiersze.get(p.id).pokaz(p);
    if (zFokusem && !zFokusem.contains(document.activeElement)) (zFokusem.querySelector('a, button') || tytul).focus(); // moving a node drops the focus
    pustaKolejka.hidden = Boolean(kolejka.firstChild);
    blokGotowych.hidden = !gotowe.firstChild && !blokGotowych.contains(ukryte);
  }

  /** One question at a time: the state of the program comes every second, and an answer can take longer. */
  async function odswiez(poZmianie) {
    if (trwaPytanie && poZmianie) await trwaPytanie; // asked before the change, so it does not know about it
    trwaPytanie ??= pobierz('/api/szukanie').then((x) => {
      if (!ctx.zywy()) return;
      bladListy.textContent = '';
      rysuj(x.pozycje);
    }).catch((e) => {
      if (!(e instanceof BladApi)) throw e;
      if (e.status > 0) bladListy.textContent = `Nie udało się odświeżyć kolejki. ${e.message}`; // no answer at all is said by the bar at the top
    }).finally(() => { trwaPytanie = null; });
    await trwaPytanie;
  }

  rysuj(poczatkowe);
  return {
    wezel: el('div', {}, el('div', { class: 'blok' }, tytul, bladListy, pustaKolejka, kolejka), blokGotowych, pokazUkrytych),
    odswiez, nazwa: (id) => wiersze.get(id)?.nazwa,
  };
}
