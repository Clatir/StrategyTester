import { el, svg, wymien } from './dom.js';
import { cena, czasNY, liczba } from './format.js';
import { kroki, dopasuj, dymek, legenda } from './wykresy.js';

const ROLE = { kontekst: 'Kontekst', sygnal: 'Sygnał', potwierdzenie: 'Potwierdzenie' };
const KOLOR = { sygnal: 'var(--seria1)', potwierdzenie: 'var(--tekst)', kontekst: 'var(--cichy)' };

/** Candles of one trade with the formation, levels and the moment each condition became known. */
export function wykresTransakcji(dane, wysokosc) {
  const { transakcja: tr, swiece: s, pip } = dane;
  const n = s.t.length;
  const kontener = el('div', { class: 'wykres' });
  if (!n) return el('p', { class: 'pusto' }, 'Brak świec dla tej transakcji.');
  const obraz = el('div', {});
  kontener.append(obraz);
  const d = dymek(kontener);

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
    const krok = { M5: 300, M15: 900, M30: 1800, H1: 3600, H4: 14400, D: 86400 }[interwal] || 3600;
    let i = swieca(t);
    let naj = i, blad = Infinity;
    for (; i < n && s.t[i] < t + krok; i++) {
      const e = Math.min(Math.abs(s.h[i] - c), Math.abs(s.l[i] - c), Math.abs(s.c[i] - c));
      if (e < blad) { blad = e; naj = i; }
    }
    return naj;
  };

  dopasuj(obraz, (W) => {
    const L = 4, P = 118, G = 16 + 14 * tr.warunki.length, H = wysokosc, wys = G + H + 28;
    const pas = (W - L - P) / (n + 1);
    const x = (i) => L + pas * (i + 0.5);
    const poziomy = [tr.wejscie, tr.sl, tr.tp1, tr.tp2, tr.wyjscie].filter((v) => v !== null && v !== undefined);
    const zPunktow = tr.warunki.filter((w) => w.rola !== 'kontekst').flatMap((w) => w.punkty.map((p) => p[2]));
    let min = Math.min(...s.l, ...poziomy, ...zPunktow);
    let maks = Math.max(...s.h, ...poziomy, ...zPunktow);
    const zapas = (maks - min) * 0.05 || pip * 10;
    min -= zapas; maks += zapas;
    const y = (v) => G + H - ((v - min) / (maks - min)) * H;
    const obrazek = svg('svg', { height: wys, viewBox: `0 0 ${W} ${wys}`, role: 'img', 'aria-label': `Świece ${dane.interwal} pary ${tr.para} z zaznaczoną formacją, wejściem, SL, celami i wyjściem.` });

    const k = kroki(min, maks, 8);
    const podzialka = k.w.map((v) => {
      const napis = svg('text', { x: W - 4, y: y(v) + 4, 'text-anchor': 'end' }, cena(v, pip));
      obrazek.append(svg('line', { x1: L, x2: W - P, y1: y(v), y2: y(v), class: 'siatka' }), napis);
      return { y: y(v), napis };
    });
    const coIle = Math.ceil(130 / pas);
    for (let i = Math.floor(coIle / 2); i < n; i += coIle) {
      obrazek.append(svg('text', { x: x(i), y: wys - 8, 'text-anchor': 'middle' }, czasNY(s.t[i]).replace(/\.\d{4}/, '')));
    }

    const sygnal = tr.warunki.find((w) => w.rola === 'sygnal');
    const wejscie = swieca(tr.wejscie_t);
    const wyjscie = swieca(tr.wyjscie_t);
    let strefaNapis = null;
    if (sygnal?.strefa) {
      const [a, b] = sygnal.strefa;
      const od = x(Math.min(...sygnal.punkty.map((p) => swieca(p[1])), swieca(tr.sygnal_t)));
      obrazek.append(svg('rect', { x: od, y: y(b), width: Math.max(pas, x(wyjscie) - od), height: Math.max(1, y(a) - y(b)), fill: 'var(--seria1)', 'fill-opacity': 0.16 }));
      strefaNapis = svg('text', { x: od, y: y(a) + 14, style: 'paint-order:stroke;stroke:var(--panel);stroke-width:4px' }, 'strefa sygnału');
    }

    // hollow: close above open; filled: close below. Shape, not hue, tells them apart.
    const cialo = Math.max(1, Math.min(14, pas * 0.7));
    let knoty = '', puste = '', pelne = '';
    for (let i = 0; i < n; i++) {
      const gora = y(Math.max(s.o[i], s.c[i]));
      const dol = y(Math.min(s.o[i], s.c[i]));
      knoty += `M${x(i)},${y(s.h[i])}V${gora}M${x(i)},${dol}V${y(s.l[i])}`;
      const prostokat = `M${x(i) - cialo / 2},${gora}h${cialo}V${Math.max(dol, gora + 1)}h${-cialo}Z`;
      if (s.c[i] >= s.o[i]) puste += prostokat; else pelne += prostokat;
    }
    obrazek.append(svg('path', { d: knoty, stroke: 'var(--cichy)', 'stroke-width': 1, fill: 'none' }),
      svg('path', { d: puste, stroke: 'var(--cichy)', 'stroke-width': 1, fill: 'var(--panel)' }),
      svg('path', { d: pelne, stroke: 'var(--cichy)', 'stroke-width': 1, fill: 'var(--cichy)' }));

    if (strefaNapis) obrazek.append(strefaNapis);

    tr.warunki.forEach((w, nr) => {
      const ty = 12 + 14 * nr;
      if (w.znane < s.t[0]) {
        obrazek.append(svg('text', { x: L, y: ty }, `${ROLE[w.rola]} ${w.interwal} znany już przed pierwszą świecą (${czasNY(w.znane)})`));
        return;
      }
      const px = L + pas * granica(w.znane);
      obrazek.append(svg('line', { x1: px, x2: px, y1: ty + 3, y2: G + H, stroke: KOLOR[w.rola], 'stroke-width': 1, 'stroke-dasharray': '3 4' }));
      const wPrawo = px < W - P - 200;
      obrazek.append(svg('text', { x: px + (wPrawo ? 4 : -4), y: ty, 'text-anchor': wPrawo ? 'start' : 'end' },
        `${ROLE[w.rola]} ${w.interwal} znany`));
    });

    const opisane = [];
    for (const w of tr.warunki) {
      if (w.rola === 'kontekst' || !w.punkty.length) continue;
      const p = w.punkty.map(([nazwa, t, c]) => ({ nazwa, x: x(punkt(t, c, w.interwal)), y: y(c), c }));
      p.sort((a, b) => a.x - b.x);
      obrazek.append(svg('path', { d: p.map((q, i) => `${i ? 'L' : 'M'}${q.x},${q.y}`).join(''), fill: 'none', stroke: KOLOR[w.rola], 'stroke-width': 2, 'stroke-dasharray': w.rola === 'potwierdzenie' ? '6 3' : null, 'stroke-linejoin': 'round' }));
      p.forEach((q, i) => {
        const nad = q.y <= (p[i - 1]?.y ?? p[i + 1]?.y ?? q.y);
        obrazek.append(svg('circle', { cx: q.x, cy: q.y, r: 4, fill: KOLOR[w.rola], stroke: 'var(--panel)', 'stroke-width': 2 }));
        // two conditions can point at the same candle: one label carries both names
        const juz = opisane.find((o) => Math.abs(o.x - q.x) < 14 && Math.abs(o.y - q.y) < 14);
        if (juz) { juz.napis.textContent += `, ${q.nazwa}`; return; }
        const napis = svg('text', { x: q.x, y: q.y + (nad ? -9 : 18) + (w.rola === 'potwierdzenie' ? (nad ? -1 : 2) : 0), 'text-anchor': 'middle', class: 'wazny', style: 'paint-order:stroke;stroke:var(--panel);stroke-width:3px' }, q.nazwa);
        opisane.push({ x: q.x, y: q.y, napis });
        obrazek.append(napis);
      });
    }

    const etykiety = [];
    const poziom = (v, nazwa, kolor, przerywana) => {
      if (v === null || v === undefined) return;
      obrazek.append(svg('line', { x1: x(wejscie), x2: W - P, y1: y(v), y2: y(v), stroke: kolor, 'stroke-width': 2, 'stroke-dasharray': przerywana ? '7 4' : null }));
      etykiety.push({ y: y(v), tekst: `${nazwa} ${cena(v, pip)}`, kolor });
    };
    poziom(tr.sl, 'SL', 'var(--seria2)', true);
    poziom(tr.tp1, tr.tp2 === null ? 'TP' : 'TP1', 'var(--seria3)', true);
    poziom(tr.tp2, 'TP2', 'var(--seria3)', true);
    poziom(tr.wejscie, 'Wejście', 'var(--tekst)', false);
    obrazek.append(svg('path', { d: `M${x(wejscie) - 9},${y(tr.wejscie) + (tr.kier > 0 ? 11 : -11)}l6,${tr.kier > 0 ? -10 : 10}l6,${tr.kier > 0 ? 10 : -10}Z`, fill: 'var(--tekst)', stroke: 'var(--panel)' }));
    const wx = x(wyjscie), wy = y(tr.wyjscie);
    obrazek.append(svg('path', { d: `M${wx - 6},${wy - 6}l12,12M${wx + 6},${wy - 6}l-12,12`, stroke: 'var(--tekst)', 'stroke-width': 3, fill: 'none' }),
      svg('text', { x: wx, y: wy - 11, 'text-anchor': 'middle', class: 'wazny', style: 'paint-order:stroke;stroke:var(--panel);stroke-width:3px' }, 'wyjście'));
    // level names must not sit on each other
    etykiety.sort((a, b) => a.y - b.y);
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
      const b = obrazek.getBoundingClientRect();
      const i = Math.floor((ev.clientX - b.left - L) / pas);
      if (i < 0 || i >= n) { d.schowaj(); krzyz.setAttribute('visibility', 'hidden'); return; }
      krzyz.setAttribute('x1', x(i)); krzyz.setAttribute('x2', x(i)); krzyz.setAttribute('visibility', 'visible');
      d.pokaz(x(i), ev.clientY - b.top - 40, `${czasNY(s.t[i])} (NY)\notwarcie ${cena(s.o[i], pip)}\nszczyt ${cena(s.h[i], pip)}\ndołek ${cena(s.l[i], pip)}\nzamknięcie ${cena(s.c[i], pip)}`);
    });
    obrazek.addEventListener('pointerleave', () => { d.schowaj(); krzyz.setAttribute('visibility', 'hidden'); });
    wymien(obraz, obrazek);
  });

  kontener.append(legenda([
    { nazwa: 'sygnał (punkty i strefa)', kolor: 'var(--seria1)' },
    tr.warunki.some((w) => w.rola === 'potwierdzenie') && { nazwa: 'potwierdzenie (linia przerywana)', kolor: 'var(--tekst)' },
    { nazwa: 'SL', kolor: 'var(--seria2)' },
    tr.tp1 !== null && { nazwa: 'TP', kolor: 'var(--seria3)' },
  ].filter(Boolean)), el('p', { class: 'maly cichy' }, 'Świeca pusta: zamknięcie nad otwarciem. Pełna: pod otwarciem. Pionowe kreski pokazują, od kiedy program znał każdy warunek; wejście następuje dopiero po ostatniej z nich.'),
  el('ul', { class: 'maly' }, tr.warunki.map((w) => el('li', {}, `${ROLE[w.rola]} ${w.interwal}: ${w.nazwa}${w.rodzaj ? ` (${w.rodzaj})` : ''}, znany ${czasNY(w.znane)} NY`,
    w.strefa && w.rola !== 'sygnal' ? `, strefa ${cena(w.strefa[0], pip)}–${cena(w.strefa[1], pip)}` : ''))),
  el('p', { class: 'maly cichy' }, `Koszty tej transakcji: spread ${liczba(tr.koszt_spread, 2)} R, poślizg ${liczba(tr.koszt_poslizg, 2)} R, swap ${liczba(tr.koszt_swap, 2)} R.${tr.przez_luke ? ' Transakcja przeszła przez lukę w danych.' : ''}`));
  return kontener;
}
