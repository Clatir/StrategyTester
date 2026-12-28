import { el, svg, wymien } from './dom.js';
import { liczba, r, dzien, dzienNY, czasNY, transakcji } from './format.js';

export function kroki(min, maks, ile = 5) {
  const rozpietosc = maks - min || 1;
  const surowy = rozpietosc / ile;
  const rzad = 10 ** Math.floor(Math.log10(surowy));
  const krok = [1, 2, 2.5, 5, 10].map((x) => x * rzad).find((x) => x >= surowy);
  const w = [];
  for (let v = Math.ceil(min / krok - 1e-9) * krok; v <= maks + krok * 1e-6; v += krok) w.push(Math.abs(v) < krok / 1e6 ? 0 : v);
  let miejsc = 0;
  while (miejsc < 4 && Math.abs(krok * 10 ** miejsc - Math.round(krok * 10 ** miejsc)) > 1e-6) miejsc++;
  return { w, miejsc };
}

// Redraws at the real width, so text and line weights never get stretched.
// Returns a function that draws again at the same width.
export function dopasuj(kontener, rysuj) {
  let szerokosc = 0;
  const o = new ResizeObserver(() => {
    const s = Math.floor(kontener.clientWidth);
    if (s && s !== szerokosc) { szerokosc = s; rysuj(s); }
  });
  o.observe(kontener);
  return () => { if (szerokosc) rysuj(szerokosc); };
}

export function dymek(kontener) {
  const d = el('div', { class: 'podpowiedz', hidden: true });
  kontener.append(d);
  return {
    pokaz(x, y, tekst) {
      d.textContent = tekst;
      d.hidden = false;
      const prawo = x + 14 + d.offsetWidth > kontener.clientWidth;
      d.style.left = `${Math.max(0, prawo ? x - d.offsetWidth - 14 : x + 14)}px`;
      d.style.top = `${Math.max(0, y)}px`;
    },
    schowaj() { d.hidden = true; },
  };
}

export function legenda(pozycje) {
  return el('ul', { class: 'legenda' }, pozycje.map((p) => el('li', {},
    el('span', { class: p.pole ? 'kreska pole-tla' : 'kreska', style: `background:${p.kolor}`, 'aria-hidden': 'true' }), p.nazwa)));
}

function skumuluj(t, rr) {
  let suma = 0;
  let szczyt = 0;
  return t.map((chwila, i) => {
    suma += rr[i];
    szczyt = Math.max(szczyt, suma);
    return { t: chwila, r: rr[i], suma, dol: suma - szczyt };
  });
}

const rok = (y) => Date.UTC(y, 0, 1) / 1000;

function osCzasu(g, x, od, do_, y0, y1, szerokosc) {
  const pierwszy = new Date(od * 1000).getUTCFullYear() + 1;
  const ostatni = new Date(do_ * 1000).getUTCFullYear();
  const co = Math.max(1, Math.ceil((ostatni - pierwszy + 1) / Math.max(2, szerokosc / 70)));
  for (let y = pierwszy; y <= ostatni; y += co) {
    const px = x(rok(y));
    g.append(svg('line', { x1: px, x2: px, y1: y0, y2: y1, class: 'siatka' }),
      svg('text', { x: px, y: y1 + 15, 'text-anchor': 'middle' }, String(y)));
  }
}

/** The deepest fall, with its size and day, next to the place where it happened. */
function podpiszObsuniecie(s, p, x, y2, W, P) {
  const naj = p.reduce((a, b) => (b.dol < a.dol ? b : a));
  if (naj.dol >= 0) return;
  const [px, py] = [x(naj.t), y2(naj.dol)];
  const wPrawo = px < W - P - 190;
  s.append(svg('circle', { cx: px, cy: py, r: 4, fill: 'var(--seria2)', stroke: 'var(--panel)', 'stroke-width': 2 }),
    svg('text', { x: px + (wPrawo ? 8 : -8), y: py + 3, 'text-anchor': wPrawo ? 'start' : 'end', class: 'wazny', 'data-obsuniecie': true, style: 'paint-order:stroke;stroke:var(--panel);stroke-width:3px' },
      `największe ${r(naj.dol, 1)}, ${dzienNY(naj.t)}`));
}

/** Cumulative R over closing time, and under it the fall from the last peak, on one time axis. */
export function krzywe(serie, { opis }) {
  const kontener = el('div', { class: 'wykres' });
  const dane = serie.map((s) => ({ ...s, p: skumuluj(s.t, s.r) })).filter((s) => s.p.length);
  if (!dane.length) {
    kontener.append(el('p', { class: 'pusto' }, 'Nie było żadnej transakcji, więc nie ma czego narysować.'));
    return kontener;
  }
  const od = Math.min(...dane.map((s) => s.p[0].t));
  const koniec = Math.max(...dane.map((s) => s.p.at(-1).t));
  const chwile = [...new Set(dane.flatMap((s) => s.p.map((p) => p.t)))].sort((a, b) => a - b);
  const ostatni = (p, t) => {
    let a = 0, b = p.length;
    while (a < b) { const m = (a + b) >> 1; if (p[m].t <= t) a = m + 1; else b = m; }
    return a - 1;
  };
  const obraz = el('div', {});
  kontener.append(obraz);
  const d = dymek(kontener);

  dopasuj(obraz, (W) => {
    // names at the ends of the lines need room only where there is more than one line and a wide enough chart
    const podpisy = dane.length > 1 && W > 640;
    const L = 54, P = podpisy ? 150 : 10, G = 22, H = 250, ODSTEP = 34, H2 = 110;
    const wys = G + H + ODSTEP + H2 + 24;
    const x = (t) => L + ((t - od) / Math.max(1, koniec - od)) * (W - L - P);
    const wszystkie = dane.flatMap((s) => s.p);
    let min = 0, maks = 0, dol = 0;
    for (const p of wszystkie) { min = Math.min(min, p.suma); maks = Math.max(maks, p.suma); dol = Math.min(dol, p.dol); }
    const y = (v) => G + H - ((v - min) / Math.max(1e-9, maks - min)) * H;
    // a little air under the deepest point, for its label
    const y2 = (v) => G + H + ODSTEP + (v / Math.min(-1e-9, dol * 1.12)) * H2;
    const s = svg('svg', { height: wys, viewBox: `0 0 ${W} ${wys}`, role: 'img', tabindex: 0, 'aria-label': `${opis} Strzałki w lewo i w prawo przesuwają celownik.` });
    for (const [skala, a, b, ile, tytul, gora] of [[y, min, maks, 5, 'Wynik narastająco, R', G], [y2, Math.min(dol, -1e-9), 0, 3, 'Obsunięcie od szczytu, R', G + H + ODSTEP]]) {
      const k = kroki(a, b, ile);
      for (const v of k.w) {
        s.append(svg('line', { x1: L, x2: W - P, y1: skala(v), y2: skala(v), class: v === 0 ? 'zero' : 'siatka' }),
          svg('text', { x: L - 8, y: skala(v) + 4, 'text-anchor': 'end' }, liczba(v, k.miejsc)));
      }
      s.append(svg('text', { x: 0, y: gora - 9, class: 'wazny' }, tytul));
    }
    osCzasu(s, x, od, koniec, G, G + H + ODSTEP + H2, W - L);
    for (const seria of dane) {
      // stairs: the result changes only when a trade closes
      let linia = `M${x(od)},${y(0)}`;
      let spad = `M${x(od)},${y2(0)}`;
      for (const p of seria.p) {
        linia += `H${x(p.t)}V${y(p.suma)}`;
        spad += `H${x(p.t)}V${y2(p.dol)}`;
      }
      if (dane.length === 1) s.append(svg('path', { d: `${spad}V${y2(0)}Z`, fill: 'var(--seria2)', 'fill-opacity': 0.22 }));
      s.append(svg('path', { d: spad, fill: 'none', stroke: dane.length === 1 ? 'var(--seria2)' : seria.kolor, 'stroke-width': 1.5 }),
        svg('path', { d: linia, fill: 'none', stroke: seria.kolor, 'stroke-width': 2, 'stroke-linejoin': 'round' }));
    }
    if (dane.length === 1) podpiszObsuniecie(s, dane[0].p, x, y2, W, P);
    if (podpisy) {
      const konce = dane.map((sr) => ({ y: y(sr.p.at(-1).suma), x: x(sr.p.at(-1).t), sr })).sort((a, b) => a.y - b.y);
      konce.forEach((e, i) => {
        e.ty = Math.max(e.y, i ? konce[i - 1].ty + 15 : G);
        const nazwa = e.sr.krotka || e.sr.nazwa;
        s.append(svg('line', { x1: e.x, y1: e.y, x2: W - P + 8, y2: e.ty, stroke: e.sr.kolor, 'stroke-width': 1 }),
          svg('text', { x: W - P + 12, y: e.ty + 4, class: 'wazny' }, nazwa.length > 20 ? `${nazwa.slice(0, 19)}…` : nazwa));
      });
    }
    const krzyz = svg('line', { y1: G, y2: G + H + ODSTEP + H2, stroke: 'var(--tekst)', 'stroke-width': 1, visibility: 'hidden' });
    const kropki = dane.map((sr) => svg('circle', { r: 4, fill: sr.kolor, stroke: 'var(--panel)', 'stroke-width': 2, visibility: 'hidden' }));
    s.append(krzyz, ...kropki);
    let wskazany = -1;
    const celuj = (i) => {
      wskazany = Math.max(0, Math.min(chwile.length - 1, i));
      const t = chwile[wskazany];
      krzyz.setAttribute('x1', x(t)); krzyz.setAttribute('x2', x(t)); krzyz.setAttribute('visibility', 'visible');
      const linie = [dane.length > 1 ? dzien(t) : `${czasNY(t)} (NY)`];
      dane.forEach((sr, n) => {
        const j = ostatni(sr.p, t);
        const p = j < 0 ? { suma: 0, dol: 0 } : sr.p[j];
        kropki[n].setAttribute('cx', x(t)); kropki[n].setAttribute('cy', y(p.suma)); kropki[n].setAttribute('visibility', 'visible');
        if (dane.length > 1) linie.push(`${sr.nazwa}\n  razem ${r(p.suma)}, obsunięcie ${r(p.dol)}`);
        else linie.push(`Razem ${r(p.suma)}`, `Obsunięcie ${r(p.dol)}`, `Ta transakcja ${r(p.r)}`, `Po ${transakcji(j + 1)}`);
      });
      d.pokaz(x(t), G, linie.join('\n'));
    };
    const zgas = () => { d.schowaj(); krzyz.setAttribute('visibility', 'hidden'); for (const k of kropki) k.setAttribute('visibility', 'hidden'); };
    s.addEventListener('pointermove', (e) => {
      const px = e.clientX - s.getBoundingClientRect().left;
      const t = od + ((px - L) / (W - L - P)) * (koniec - od);
      const i = ostatni(chwile.map((c) => ({ t: c })), t);
      celuj(i < 0 ? 0 : chwile[i + 1] !== undefined && chwile[i + 1] - t < t - chwile[i] ? i + 1 : i);
    });
    s.addEventListener('pointerleave', zgas);
    s.addEventListener('blur', zgas);
    s.addEventListener('keydown', (e) => {
      const skok = e.shiftKey ? 10 : 1;
      if (e.key === 'ArrowRight') celuj(wskazany + skok);
      else if (e.key === 'ArrowLeft') celuj(wskazany < 0 ? chwile.length - 1 : wskazany - skok);
      else if (e.key === 'Escape') zgas();
      else return;
      e.preventDefault();
    });
    wymien(obraz, s);
  });
  return kontener;
}

/**
 * Mean R per group as bars around zero; the number of trades stands under every bar.
 * `naKlik(grupa)` makes every bar a button; `wybrana()` tells which group is chosen now.
 */
export function slupki(grupy, { opis, naKlik, wybrana }) {
  const kontener = el('div', { class: 'wykres' });
  const obraz = el('div', {});
  kontener.append(obraz);
  const d = dymek(kontener);
  const jest = grupy.filter((g) => g.n);
  const odNowa = dopasuj(obraz, (W) => {
    const teraz = wybrana?.();
    const L = 46, G = 26, H = 130;
    const pas = (W - L) / grupy.length;
    const nazwa = (g) => String(g.krotka ?? g.etykieta);
    // names wider than their bar go to two lines, all of them, so that the counts stay in one row
    const dwie = grupy.some((g) => nazwa(g).length * 6.8 > pas - 4 && nazwa(g).includes(' '));
    const podzielona = (t) => { const i = t.lastIndexOf(' '); return dwie && i > 0 ? [t.slice(0, i), t.slice(i + 1)] : [t]; };
    const ileY = G + H + (dwie ? 47 : 34);
    const wys = ileY + 24;
    let min = Math.min(0, ...jest.map((g) => g.srednia));
    let maks = Math.max(0, ...jest.map((g) => g.srednia));
    if (min === maks) { min = -1; maks = 1; }
    const y = (v) => G + H - ((v - min) / (maks - min)) * H;
    const grubosc = Math.max(3, Math.min(36, pas - 4));
    const s = svg('svg', { height: wys, viewBox: `0 0 ${W} ${wys}`, role: 'group', 'aria-label': opis });
    const k = kroki(min, maks, 4);
    for (const v of k.w) {
      s.append(svg('line', { x1: L, x2: W, y1: y(v), y2: y(v), class: v === 0 ? 'zero' : 'siatka' }),
        svg('text', { x: L - 6, y: y(v) + 4, 'text-anchor': 'end' }, liczba(v, k.miejsc)));
    }
    const coIle = Math.ceil(30 / pas);
    grupy.forEach((g, i) => {
      const sx = L + pas * i + pas / 2;
      const tekst = `${g.etykieta}: ${g.n ? `średnio ${r(g.srednia, 2, 0)}, razem ${r(g.suma)}, ${transakcji(g.n)}` : 'brak transakcji'}`;
      const klik = naKlik && g.n;
      const przygaszony = teraz !== undefined && teraz !== g.grupa;
      const slup = svg('g', { tabindex: 0, role: klik ? 'button' : 'img', 'aria-label': klik ? `${tekst}. Pokaż te transakcje` : tekst, 'aria-pressed': klik ? String(teraz === g.grupa) : null, class: klik ? 'klikalny' : null, 'fill-opacity': przygaszony ? 0.35 : null, 'data-grupa': g.grupa });
      if (g.n) {
        const h = Math.abs(y(g.srednia) - y(0));
        const z = Math.min(4, h, grubosc / 2);
        const [a, b] = [sx - grubosc / 2, sx + grubosc / 2];
        // rounded only at the data end, square at zero
        const sciezka = g.srednia >= 0
          ? `M${a},${y(0)}v${-(h - z)}q0,${-z} ${z},${-z}H${b - z}q${z},0 ${z},${z}V${y(0)}Z`
          : `M${a},${y(0)}v${h - z}q0,${z} ${z},${z}H${b - z}q${z},0 ${z},${-z}V${y(0)}Z`;
        slup.append(svg('path', { d: sciezka, fill: g.srednia >= 0 ? 'var(--seria1)' : 'var(--seria2)' }));
      }
      slup.append(svg('rect', { x: L + pas * i, y: G, width: pas, height: H, fill: 'transparent' }));
      const pokaz = () => d.pokaz(sx, G, `${tekst.replace(': ', '\n').replaceAll(', ', '\n')}${klik ? '\nKliknij: pokaż te transakcje' : ''}`);
      slup.addEventListener('pointerenter', pokaz);
      slup.addEventListener('focus', pokaz);
      slup.addEventListener('pointerleave', d.schowaj);
      slup.addEventListener('blur', d.schowaj);
      if (klik) {
        slup.addEventListener('click', () => naKlik(g.grupa));
        slup.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); naKlik(g.grupa); } });
      }
      s.append(slup);
      if (i % coIle === 0) {
        s.append(svg('text', { y: G + H + 18, 'text-anchor': 'middle', class: 'wazny' }, podzielona(nazwa(g)).map((t, j) => svg('tspan', { x: sx, dy: j ? 13 : 0 }, t))),
          svg('text', { x: sx, y: ileY, 'text-anchor': 'middle' }, liczba(g.n)));
      }
    });
    s.append(svg('text', { x: 0, y: ileY }, 'ile'),
      svg('text', { x: 0, y: 11 }, 'średnio, R'));
    const fokus = obraz.contains(document.activeElement) ? document.activeElement.dataset.grupa : undefined;
    wymien(obraz, s);
    if (fokus !== undefined) [...s.querySelectorAll('[data-grupa]')].find((e) => e.dataset.grupa === fokus)?.focus({ preventScroll: true });
  });
  return { wezel: kontener, odNowa };
}

/** Common scale for interval cells; zero is always inside. */
export function zakresOsi(przedzialy) {
  const x = przedzialy.flatMap((p) => [p.od, p.do, p.srednia]).filter(Number.isFinite);
  const min = Math.min(0, ...x);
  const maks = Math.max(0, ...x);
  const zapas = (maks - min || 1) * 0.06;
  return [min - zapas, maks + zapas];
}

export function przedzialObraz(p, [min, maks]) {
  const x = (v) => `${((v - min) / (maks - min)) * 100}%`;
  const s = svg('svg', { class: 'przedzial', role: 'img', 'aria-label': Number.isFinite(p.srednia) ? `${r(p.srednia)}, przedział od ${r(p.od)} do ${r(p.do)}` : 'brak danych' },
    svg('line', { x1: x(0), x2: x(0), y1: 0, y2: '100%', class: 'zero' }));
  if (Number.isFinite(p.od) && Number.isFinite(p.do)) {
    s.append(svg('line', { x1: x(p.od), x2: x(p.do), y1: '50%', y2: '50%', stroke: 'var(--seria1)', 'stroke-width': 2 }));
    for (const v of [p.od, p.do]) s.append(svg('line', { x1: x(v), x2: x(v), y1: '25%', y2: '75%', stroke: 'var(--seria1)', 'stroke-width': 2 }));
  }
  if (Number.isFinite(p.srednia)) s.append(svg('circle', { cx: x(p.srednia), cy: '50%', r: 4.5, fill: 'var(--seria1)', stroke: 'var(--panel)', 'stroke-width': 2 }));
  return s;
}

export function osPrzedzialu([min, maks]) {
  const s = svg('svg', { class: 'przedzial', 'aria-hidden': 'true' });
  let k = kroki(min, maks, 3);
  for (let ile = 4; k.w.length < 2 && ile < 8; ile++) k = kroki(min, maks, ile); // zero alone is not a scale
  for (const v of k.w) {
    s.append(svg('text', { x: `${((v - min) / (maks - min)) * 100}%`, y: 14, 'text-anchor': 'middle' }, liczba(v, k.miejsc)));
  }
  return el('div', { class: 'wykres' }, s);
}

/** Mean R at multiples of the assumed spread. */
export function liniaSpreadow(punkty, { opis }) {
  const kontener = el('div', { class: 'wykres' });
  const obraz = el('div', {});
  kontener.append(obraz);
  const d = dymek(kontener);
  const jest = punkty.filter(([, v]) => v !== null);
  if (!jest.length) return el('p', { class: 'pusto' }, 'Nie było transakcji, więc nie ma czego narysować.');
  dopasuj(obraz, (W) => {
    const L = 46, P = 24, G = 26, H = 150, wys = G + H + 40;
    const maksX = Math.max(...jest.map(([k]) => k));
    const x = (k) => L + 12 + (k / maksX) * (W - L - P - 12);
    let min = Math.min(0, ...jest.map(([, v]) => v));
    let maks = Math.max(0, ...jest.map(([, v]) => v));
    if (min === maks) { min = -1; maks = 1; }
    const y = (v) => G + H - ((v - min) / (maks - min)) * H;
    const s = svg('svg', { height: wys, viewBox: `0 0 ${W} ${wys}`, role: 'group', 'aria-label': opis });
    const k = kroki(min, maks, 4);
    for (const v of k.w) {
      s.append(svg('line', { x1: L, x2: W, y1: y(v), y2: y(v), class: v === 0 ? 'zero' : 'siatka' }),
        svg('text', { x: L - 6, y: y(v) + 4, 'text-anchor': 'end' }, liczba(v, k.miejsc)));
    }
    s.append(svg('path', { d: jest.map(([a, v], i) => `${i ? 'L' : 'M'}${x(a)},${y(v)}`).join(''), fill: 'none', stroke: 'var(--seria1)', 'stroke-width': 2 }));
    for (const [a, v] of jest) {
      const tekst = `Spread × ${liczba(a, 0, 1)}${a === 1 ? ' (założony)' : ''}\nśrednio ${r(v)}`;
      const p = svg('g', { tabindex: 0, role: 'img', 'aria-label': tekst },
        svg('circle', { cx: x(a), cy: y(v), r: a === 1 ? 6 : 4, fill: 'var(--seria1)', stroke: 'var(--panel)', 'stroke-width': 2 }),
        svg('circle', { cx: x(a), cy: y(v), r: 14, fill: 'transparent' }));
      for (const z of ['pointerenter', 'focus']) p.addEventListener(z, () => d.pokaz(x(a), y(v) - 20, tekst));
      for (const z of ['pointerleave', 'blur']) p.addEventListener(z, d.schowaj);
      s.append(p, svg('text', { x: x(a), y: G + H + 18, 'text-anchor': 'middle' }, `× ${liczba(a, 0, 1)}`));
    }
    s.append(svg('text', { x: 0, y: 11 }, 'średnio, R'));
    wymien(obraz, s);
  });
  return kontener;
}
