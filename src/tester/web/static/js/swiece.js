import { el, svg, wymien, nowyId } from './dom.js';
import { cena, czasNY, czasPL, dzienNY, dobaNY, rozbijNY, liczba, DNI_WEJSCIA } from './format.js';
import { kroki, dopasuj, dymek, legenda } from './wykresy.js';

const ROLE = { kontekst: 'Kontekst', sygnal: 'Sygnał', potwierdzenie: 'Potwierdzenie' };
const KOLOR = { sygnal: 'var(--seria1)', potwierdzenie: 'var(--tekst)', kontekst: 'var(--cichy)' };
export const KROKI = { M1: 60, M5: 300, M15: 900, M30: 1800, H1: 3600, H4: 14400, D: 86400, W1: 604800 };
const NAJMNIEJ = 12; // candles in view at the closest zoom
const OBWODKA = 'paint-order:stroke;stroke:var(--panel);stroke-width:3px';
const jest = (v) => v !== null && v !== undefined;

const minuty = (g) => Number(g.slice(0, 2)) * 60 + Number(g.slice(3));
// A candle counts when any of its minutes does: the entry at 02:15 is in the hour candle of 02:00.
const wGodzinach = (m, ile, godziny) => godziny.some(([a, b]) => (a < b ? m >= a && m < b : m >= a || m < b) || (a - m + 1440) % 1440 < ile);

/**
 * Candles of one trade with the formation, levels and the moment each condition became known.
 *
 * `widok`: { lewo, prawo }, candles in view counted from the entry; it is kept by the caller, so older
 * candles can come in without moving the picture. `dociagnij()` is called when the view nears the oldest one.
 */
export function wykresTransakcji(dane, { wysokosc, widok, tlo, godziny = [], dni = [], dociagnij, naZmiane }) {
  const { transakcja: tr, swiece: s, pip } = dane;
  const n = s.t.length;
  if (!n) return { wezel: el('p', { class: 'pusto' }, 'Brak świec dla tej transakcji.') };
  const kontener = el('div', { class: 'wykres swiecowy' });
  const obraz = el('div', {});
  kontener.append(obraz);
  const d = dymek(kontener);
  const kroczacy = dane.kroczacy || [];
  const { czesc } = dane; // the part of the position closed on the way

  // Candles are spaced evenly, so weekends take no room. A moment maps to the candle that covers it.
  const swieca = (t) => {
    let a = 0, b = n;
    while (a < b) { const m = (a + b) >> 1; if (s.t[m] <= t) a = m + 1; else b = m; }
    return Math.max(0, a - 1);
  };
  // Where a moment of knowledge falls: on the border after the candle that closed then.
  const granica = (t) => {
    let i = 0;
    while (i < n && s.znane[i] <= t) i++;
    return i;
  };
  // A swing of a higher interval is known by its candle's opening; the extreme lies inside that candle.
  const punkt = (t, c, interwal) => {
    const krok = KROKI[interwal] || 3600;
    let i = swieca(t);
    let naj = i, blad = Infinity;
    for (; i < n && s.t[i] < t + krok; i++) {
      const e = Math.min(Math.abs(s.h[i] - c), Math.abs(s.l[i] - c), Math.abs(s.c[i] - c));
      if (e < blad) { blad = e; naj = i; }
    }
    return naj;
  };

  const wejscie = swieca(tr.wejscie_t);
  const wyjscie = swieca(tr.wyjscie_t);
  const napisCzesci = czesc && `część${czesc.procent ? ` ${liczba(czesc.procent)}%` : ''}`;
  if (!Number.isFinite(widok.lewo)) { widok.lewo = -wejscie; widok.prawo = n - wejscie; }

  // Entry hours and days of the strategy and the range of the day before the entry: background, on request.
  const godz = godziny.map((g) => g.map(minuty));
  const nrDni = DNI_WEJSCIA.filter(([kod]) => dni.includes(kod)).map(([, , nr]) => nr);
  const wPorze = ({ minuta, dzien }) => (!godz.length || wGodzinach(minuta, KROKI[dane.interwal] / 60, godz)) && (!nrDni.length || nrDni.includes(dzien));
  const czyPora = tlo && (godz.length || nrDni.length) && KROKI[dane.interwal] <= 3600 ? s.t.map((t) => wPorze(rozbijNY(t))) : null;
  let poprzedni = null;
  if (tlo && KROKI[dane.interwal] <= 14400) {
    const doby = s.t.map(dobaNY);
    const dzis = doby[wejscie];
    const wczoraj = Math.max(...doby.filter((x) => x < dzis));
    if (doby[0] < wczoraj) {
      const i = [...doby.keys()].filter((j) => doby[j] === wczoraj);
      poprzedni = { od: doby.indexOf(dzis), h: Math.max(...i.map((j) => s.h[j])), l: Math.min(...i.map((j) => s.l[j])) };
    }
  }

  let szer = 0;
  let pas = 1;
  let gotowy = null; // the drawn <svg>, for „copy as image”
  const L = 4, P = 118, G = 16 + 14 * tr.warunki.length, H = wysokosc, wys = G + H + 28;

  function przytnij() {
    const pelny = { lewo: -wejscie, prawo: n - wejscie };
    let ile = Math.min(n, Math.max(NAJMNIEJ, widok.prawo - widok.lewo));
    if (widok.lewo < pelny.lewo) widok.lewo = pelny.lewo;
    if (widok.lewo + ile > pelny.prawo) widok.lewo = pelny.prawo - ile;
    if (widok.lewo < pelny.lewo) { widok.lewo = pelny.lewo; ile = n; }
    widok.prawo = widok.lewo + ile;
  }

  function rysuj(W) {
    szer = W;
    przytnij();
    const od = wejscie + widok.lewo;
    const do_ = wejscie + widok.prawo;
    const ilePola = W - L - P;
    pas = ilePola / (do_ - od + 0.5);
    const x = (i) => L + pas * (i - od + 0.5);
    const a = Math.max(0, Math.floor(od)), b = Math.min(n, Math.ceil(do_));
    const widac = (i) => i >= od - 1 && i <= do_;
    // a centred label is moved inwards rather than cut by the edge
    const podpis = (px, tekst) => Math.max(L + tekst.length * 3.6, Math.min(L + ilePola - tekst.length * 3.6, px));
    const wPolu = (px) => Math.max(L, Math.min(L + ilePola, px));
    const cala = wejscie < do_ && wyjscie >= od; // any part of the trade in view
    const poziomy = cala ? [tr.wejscie, tr.sl, tr.tp1, tr.tp2, tr.wyjscie].filter(jest) : [];
    const formacje = tr.warunki.filter((w) => w.rola !== 'kontekst' && w.punkty.length)
      .map((w) => ({ w, p: w.punkty.map(([nazwa, t, c]) => ({ nazwa, i: punkt(t, c, w.interwal), c })) }));
    const zPunktow = formacje.flatMap((f) => f.p.filter((q) => widac(q.i)).map((q) => q.c));
    let min = Infinity, maks = -Infinity;
    for (let i = a; i < b; i++) { min = Math.min(min, s.l[i]); maks = Math.max(maks, s.h[i]); }
    for (const v of [...poziomy, ...zPunktow]) { min = Math.min(min, v); maks = Math.max(maks, v); }
    const zapas = (maks - min) * 0.05 || pip * 10;
    min -= zapas; maks += zapas;
    const y = (v) => G + H - ((v - min) / (maks - min)) * H;
    const przyciecie = nowyId('pole');
    const obrazek = svg('svg', { height: wys, viewBox: `0 0 ${W} ${wys}`, role: 'img', 'aria-label': `Świece ${dane.interwal} pary ${tr.para} z zaznaczoną formacją, wejściem, SL, celami${czesc ? ', zamkniętą częścią' : ''} i wyjściem.` },
      svg('clipPath', { id: przyciecie }, svg('rect', { x: L, y: 0, width: ilePola, height: G + H })));
    const pole = svg('g', { 'clip-path': `url(#${przyciecie})` });

    if (czyPora) {
      for (let i = a; i < b; i++) {
        if (!czyPora[i]) continue;
        let j = i;
        while (j + 1 < b && czyPora[j + 1] && s.t[j + 1] - s.t[j] === KROKI[dane.interwal]) j++;
        pole.append(svg('rect', { x: x(i) - pas / 2, y: G, width: pas * (j - i + 1), height: H, fill: 'var(--zaznaczenie)', 'fill-opacity': 0.75 }));
        i = j;
      }
    }

    const k = kroki(min, maks, 8);
    const podzialka = k.w.map((v) => {
      const napis = svg('text', { x: W - 4, y: y(v) + 4, 'text-anchor': 'end' }, cena(v, pip));
      obrazek.append(svg('line', { x1: L, x2: W - P, y1: y(v), y2: y(v), class: 'siatka' }), napis);
      return { y: y(v), napis };
    });
    const coIle = Math.max(1, Math.ceil(130 / pas));
    for (let i = Math.ceil((od + 60 / pas) / coIle) * coIle; i < b && x(i) < W - P - 40; i += coIle) {
      obrazek.append(svg('text', { x: x(i), y: wys - 8, 'text-anchor': 'middle' }, KROKI[dane.interwal] < 86400 ? czasNY(s.t[i]).replace(/\.\d{4}/, '') : dzienNY(s.t[i])));
    }
    obrazek.append(svg('text', { x: W - 4, y: wys - 8, 'text-anchor': 'end' }, 'czas NY'));

    if (poprzedni && cala) {
      for (const [v, nazwa] of [[poprzedni.h, 'szczyt poprzedniego dnia'], [poprzedni.l, 'dołek poprzedniego dnia']]) {
        if (v < min || v > maks) continue;
        const px = wPolu(x(poprzedni.od));
        pole.append(svg('line', { x1: px, x2: W - P, y1: y(v), y2: y(v), stroke: 'var(--cichy)', 'stroke-width': 1, 'stroke-dasharray': '1 4', 'stroke-linecap': 'round' }),
          svg('text', { x: Math.min(px + 4, W - P - 155), y: y(v) - 4, style: OBWODKA }, nazwa));
      }
    }

    const sygnal = tr.warunki.find((w) => w.rola === 'sygnal');
    let strefaNapis = null;
    if (sygnal?.strefa) {
      const [c1, c2] = sygnal.strefa;
      const px = x(Math.min(...sygnal.punkty.map((p) => swieca(p[1])), swieca(tr.sygnal_t)));
      pole.append(svg('rect', { x: px, y: y(c2), width: Math.max(pas, x(wyjscie) - px), height: Math.max(1, y(c1) - y(c2)), fill: 'var(--seria1)', 'fill-opacity': 0.16 }));
      strefaNapis = svg('text', { x: px, y: y(c1) + 14, style: OBWODKA }, 'strefa sygnału');
    }

    // hollow: close above open; filled: close below. Shape, not hue, tells them apart.
    const cialo = Math.max(1, Math.min(14, pas * 0.7));
    let knoty = '', puste = '', pelne = '';
    for (let i = a; i < b; i++) {
      const gora = y(Math.max(s.o[i], s.c[i]));
      const dol = y(Math.min(s.o[i], s.c[i]));
      knoty += `M${x(i)},${y(s.h[i])}V${gora}M${x(i)},${dol}V${y(s.l[i])}`;
      const prostokat = `M${x(i) - cialo / 2},${gora}h${cialo}V${Math.max(dol, gora + 1)}h${-cialo}Z`;
      if (s.c[i] >= s.o[i]) puste += prostokat; else pelne += prostokat;
    }
    pole.append(svg('path', { d: knoty, stroke: 'var(--cichy)', 'stroke-width': 1, fill: 'none' }),
      svg('path', { d: puste, stroke: 'var(--cichy)', 'stroke-width': 1, fill: 'var(--panel)' }),
      svg('path', { d: pelne, stroke: 'var(--cichy)', 'stroke-width': 1, fill: 'var(--cichy)' }));
    if (strefaNapis) pole.append(strefaNapis);

    tr.warunki.forEach((w, nr) => {
      const ty = 12 + 14 * nr;
      const nazwa = `${ROLE[w.rola]} ${w.interwal} znany`;
      const gdzie = granica(w.znane);
      if (w.znane < s.t[0] || gdzie < od) { obrazek.append(svg('text', { x: L, y: ty }, `${nazwa} wcześniej (${czasNY(w.znane)})`)); return; }
      if (gdzie > do_) { obrazek.append(svg('text', { x: W - P, y: ty, 'text-anchor': 'end' }, `${nazwa} później (${czasNY(w.znane)})`)); return; }
      const px = x(gdzie) - pas / 2;
      obrazek.append(svg('line', { x1: px, x2: px, y1: ty + 3, y2: G + H, stroke: KOLOR[w.rola], 'stroke-width': 1, 'stroke-dasharray': '3 4' }));
      const wPrawo = px < W - P - 200;
      obrazek.append(svg('text', { x: px + (wPrawo ? 4 : -4), y: ty, 'text-anchor': wPrawo ? 'start' : 'end' }, nazwa));
    });

    const opisane = [];
    for (const { w, p: surowe } of formacje) {
      const p = surowe.map((q) => ({ ...q, x: x(q.i), y: y(q.c) })).sort((q, z) => q.x - z.x);
      pole.append(svg('path', { d: p.map((q, i) => `${i ? 'L' : 'M'}${q.x},${q.y}`).join(''), fill: 'none', stroke: KOLOR[w.rola], 'stroke-width': 2, 'stroke-dasharray': w.rola === 'potwierdzenie' ? '6 3' : null, 'stroke-linejoin': 'round' }));
      p.forEach((q, i) => {
        if (!widac(q.i)) return;
        const nad = q.y <= (p[i - 1]?.y ?? p[i + 1]?.y ?? q.y);
        pole.append(svg('circle', { cx: q.x, cy: q.y, r: 4, fill: KOLOR[w.rola], stroke: 'var(--panel)', 'stroke-width': 2 }));
        // two conditions can point at the same candle: one label carries both names
        const juz = opisane.find((o) => Math.abs(o.x - q.x) < 14 && Math.abs(o.y - q.y) < 14);
        if (juz) { juz.napis.textContent += `, ${q.nazwa}`; return; }
        const napis = svg('text', { x: podpis(q.x, q.nazwa), y: q.y + (nad ? -9 : 18) + (w.rola === 'potwierdzenie' ? (nad ? -1 : 2) : 0), 'text-anchor': 'middle', class: 'wazny', style: OBWODKA }, q.nazwa);
        opisane.push({ x: q.x, y: q.y, napis });
        pole.append(napis);
      });
    }

    const etykiety = [];
    const poziom = (v, nazwa, kolor, przerywana) => {
      if (!jest(v) || !cala) return;
      pole.append(svg('line', { x1: wPolu(x(wejscie)), x2: W - P, y1: y(v), y2: y(v), stroke: kolor, 'stroke-width': 2, 'stroke-dasharray': przerywana ? '7 4' : null }));
      etykiety.push({ y: y(v), tekst: `${nazwa} ${cena(v, pip)}`, kolor });
    };
    poziom(tr.sl, 'SL', 'var(--seria2)', true);
    if (kroczacy.length && cala) {
      // stairs: the level changes only at the moment the program moved it
      let linia = '';
      kroczacy.forEach(([t, c], i) => { linia += i ? `H${x(swieca(t))}V${y(c)}` : `M${x(Math.max(wejscie, swieca(t)))},${y(c)}`; });
      pole.append(svg('path', { d: `${linia}H${x(wyjscie)}`, fill: 'none', stroke: 'var(--seria2)', 'stroke-width': 1.5, 'data-kroczacy': kroczacy.length }));
    }
    poziom(tr.tp1, jest(tr.tp2) ? 'TP1' : 'TP', 'var(--seria3)', true);
    poziom(tr.tp2, 'TP2', 'var(--seria3)', true);
    poziom(tr.wejscie, 'Wejście', 'var(--tekst)', false);
    if (widac(wejscie)) pole.append(svg('path', { d: `M${x(wejscie) - 9},${y(tr.wejscie) + (tr.kier > 0 ? 11 : -11)}l6,${tr.kier > 0 ? -10 : 10}l6,${tr.kier > 0 ? 10 : -10}Z`, fill: 'var(--tekst)', stroke: 'var(--panel)' }));
    let podWyjsciem = false;
    if (czesc && widac(swieca(czesc.t))) {
      const cx = x(swieca(czesc.t)), cy = y(czesc.cena), wx = x(wyjscie), wy = y(tr.wyjscie);
      // both labels fit when the higher price has its own above and the lower one below
      const obok = Math.abs(cx - wx) < 70 && Math.abs(cy - wy) < 26;
      const nad = obok ? cy <= wy : tr.kier > 0;
      podWyjsciem = obok && nad;
      pole.append(svg('path', { d: `M${cx},${cy - 7}l7,7l-7,7l-7,-7Z`, fill: 'var(--panel)', stroke: 'var(--tekst)', 'stroke-width': 2.5, 'data-czesc': czesc.cena }),
        svg('text', { x: podpis(cx, napisCzesci), y: cy + (nad ? -12 : 21), 'text-anchor': 'middle', class: 'wazny', style: OBWODKA }, napisCzesci));
    }
    if (widac(wyjscie)) {
      const wx = x(wyjscie), wy = y(tr.wyjscie);
      pole.append(svg('path', { d: `M${wx - 6},${wy - 6}l12,12M${wx + 6},${wy - 6}l-12,12`, stroke: 'var(--tekst)', 'stroke-width': 3, fill: 'none' }),
        svg('text', { x: podpis(wx, 'wyjście'), y: wy + (podWyjsciem ? 21 : -11), 'text-anchor': 'middle', class: 'wazny', style: OBWODKA }, 'wyjście'));
    }
    obrazek.append(pole);
    // level names must not sit on each other
    etykiety.sort((q, z) => q.y - z.y);
    etykiety.forEach((e, i) => { e.ty = Math.max(e.y, i ? etykiety[i - 1].ty + 14 : 0); });
    for (const t of podzialka) if (etykiety.some((e) => Math.abs(e.ty - t.y) < 13)) t.napis.remove();
    for (const e of etykiety) {
      obrazek.append(svg('rect', { x: W - P + 2, y: e.ty - 8, width: P - 2, height: 14, fill: 'var(--panel)' }),
        svg('rect', { x: W - P + 2, y: e.ty - 2, width: 8, height: 3, fill: e.kolor }),
        svg('text', { x: W - P + 14, y: e.ty + 3, class: 'wazny' }, e.tekst));
    }

    const krzyz = svg('line', { y1: G, y2: G + H, stroke: 'var(--tekst)', visibility: 'hidden' });
    obrazek.append(krzyz);
    obrazek.addEventListener('pointermove', (ev) => {
      if (chwyt) return;
      const r = obrazek.getBoundingClientRect();
      const i = Math.floor((ev.clientX - r.left - L) / pas + od);
      if (i < a || i >= b || ev.clientX - r.left > W - P) { zgas(); return; }
      krzyz.setAttribute('x1', x(i)); krzyz.setAttribute('x2', x(i)); krzyz.setAttribute('visibility', 'visible');
      d.pokaz(x(i), ev.clientY - r.top - 40, `${czasNY(s.t[i])} NY, w Polsce ${czasPL(s.t[i])}\notwarcie ${cena(s.o[i], pip)}\nszczyt ${cena(s.h[i], pip)}\ndołek ${cena(s.l[i], pip)}\nzamknięcie ${cena(s.c[i], pip)}`);
    });
    const zgas = () => { d.schowaj(); krzyz.setAttribute('visibility', 'hidden'); };
    obrazek.addEventListener('pointerleave', zgas);
    wymien(obraz, obrazek);
    gotowy = obrazek;
    naZmiane?.(widok, n);
    if (od < 20 && widok.ruszony) dociagnij?.();
  }

  let klatka = 0;
  const odswiez = () => { cancelAnimationFrame(klatka); klatka = requestAnimationFrame(() => szer && rysuj(szer)); };
  function przesun(ile) {
    widok.ruszony = true;
    widok.lewo += ile; widok.prawo += ile;
    const poza = -wejscie - widok.lewo;
    if (poza > 0) { widok.lewo += poza; widok.prawo += poza; }
    const zaDaleko = widok.prawo - (n - wejscie);
    if (zaDaleko > 0) { widok.lewo -= zaDaleko; widok.prawo -= zaDaleko; }
    odswiez();
  }
  /** `gdzie`: the share of the width that stays in place. */
  function przybliz(razy, gdzie = 0.5) {
    widok.ruszony = true;
    const ile = widok.prawo - widok.lewo;
    const nowe = Math.max(NAJMNIEJ, Math.min(n, ile * razy));
    widok.lewo += (ile - nowe) * gdzie;
    widok.prawo = widok.lewo + nowe;
    // zooming out at the left edge is a request for older candles
    if (razy > 1 && nowe === n) dociagnij?.();
    odswiez();
  }

  let chwyt = null;
  obraz.addEventListener('wheel', (e) => {
    e.preventDefault();
    const r = obraz.getBoundingClientRect();
    if (e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) przesun(((e.deltaX || e.deltaY) / 100) * (widok.prawo - widok.lewo) * 0.1);
    else przybliz(e.deltaY > 0 ? 1.2 : 1 / 1.2, Math.max(0, Math.min(1, (e.clientX - r.left - L) / (szer - L - P))));
  }, { passive: false });
  obraz.addEventListener('pointerdown', (e) => {
    if (e.button) return;
    chwyt = { x: e.clientX };
    obraz.setPointerCapture(e.pointerId);
    d.schowaj();
  });
  obraz.addEventListener('pointermove', (e) => {
    if (!chwyt) return;
    const o = (chwyt.x - e.clientX) / pas;
    if (Math.abs(o) < 0.2) return;
    chwyt.x = e.clientX;
    przesun(o);
  });
  for (const z of ['pointerup', 'pointercancel']) obraz.addEventListener(z, () => { chwyt = null; });

  dopasuj(obraz, rysuj);

  kontener.append(legenda([
    { nazwa: 'sygnał (punkty i strefa)', kolor: 'var(--seria1)' },
    tr.warunki.some((w) => w.rola === 'potwierdzenie') && { nazwa: 'potwierdzenie (linia przerywana)', kolor: 'var(--tekst)' },
    { nazwa: kroczacy.length ? 'SL (przerywana) i przesuwany SL (schodki)' : 'SL', kolor: 'var(--seria2)' },
    jest(tr.tp1) && { nazwa: 'TP', kolor: 'var(--seria3)' },
    czesc && { nazwa: `zamknięta ${napisCzesci} pozycji (romb)`, kolor: 'var(--tekst)' },
    czyPora && { nazwa: 'pora wejścia', kolor: 'var(--zaznaczenie)', pole: true },
  ].filter(Boolean)), el('p', { class: 'maly cichy' }, 'Świeca pusta: zamknięcie nad otwarciem. Pełna: pod otwarciem. Pionowe kreski pokazują, od kiedy program znał każdy warunek; wejście następuje dopiero po ostatniej z nich.'),
  el('ul', { class: 'maly' }, tr.warunki.map((w) => el('li', {}, `${ROLE[w.rola]} ${w.interwal}: ${w.nazwa}${w.rodzaj ? ` (${w.rodzaj})` : ''}, znany ${czasNY(w.znane)} NY`,
    w.strefa && w.rola !== 'sygnal' ? `, strefa ${cena(w.strefa[0], pip)}–${cena(w.strefa[1], pip)}` : ''))),
  el('p', { class: 'maly cichy' }, `Koszty tej transakcji: spread ${liczba(tr.koszt_spread, 2)} R, poślizg ${liczba(tr.koszt_poslizg, 2)} R, swap ${liczba(tr.koszt_swap, 2)} R.${tr.przez_luke ? ' Transakcja przeszła przez lukę w danych.' : ''}`));

  return { wezel: kontener, przesun, przybliz, ileWidac: () => widok.prawo - widok.lewo, obrazek: () => gotowy };
}

/** The drawn chart as a PNG, with its title, in the colours of the current theme. */
export async function jakoPng(obrazek, tytul) {
  const { backgroundColor: tlo, color: tusz } = getComputedStyle(obrazek.closest('dialog') || document.body);
  const [, , w, h] = obrazek.getAttribute('viewBox').split(' ').map(Number);
  const GORA = 28;
  const kopia = obrazek.cloneNode(true);
  const orginal = [...obrazek.querySelectorAll('*')];
  [...kopia.querySelectorAll('*')].forEach((x, i) => {
    // rules of the page do not reach a picture that stands alone, so what they give is written into it
    const styl = getComputedStyle(orginal[i]);
    if (x.tagName === 'text') x.setAttribute('style', `font:${styl.fontWeight} ${styl.fontSize} ${styl.fontFamily};fill:${styl.fill};paint-order:${styl.paintOrder};stroke:${styl.stroke};stroke-width:${styl.strokeWidth}`);
    else for (const a of ['stroke', 'fill']) if (styl[a]) x.setAttribute(a, styl[a]);
  });
  const calosc = svg('svg', { xmlns: 'http://www.w3.org/2000/svg', width: w, height: h + GORA, viewBox: `0 ${-GORA} ${w} ${h + GORA}` },
    svg('rect', { x: 0, y: -GORA, width: w, height: h + GORA, fill: tlo }),
    svg('text', { x: 4, y: -9, style: `font:600 14px "Segoe UI",sans-serif;fill:${tusz}` }, tytul), [...kopia.childNodes]);
  const img = new Image();
  img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(calosc))}`;
  await img.decode();
  const plotno = el('canvas', { width: w * 2, height: (h + GORA) * 2 });
  plotno.getContext('2d').drawImage(img, 0, 0, w * 2, (h + GORA) * 2);
  return new Promise((tak, nie) => { plotno.toBlob((p) => (p ? tak(p) : nie(new Error('Nie udało się zrobić obrazu.'))), 'image/png'); });
}
