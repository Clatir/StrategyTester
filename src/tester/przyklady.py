"""Random examples of what every block finds on real candles, drawn for checking by eye.

Charts of real prices go to the private folder only. No result of any trade is computed here, and
only a few candles after the event are drawn, so that nobody judges a block by what came next.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import sciezki
from .czas import tekst_ny
from .dane import dostep, jakosc
from .dane import makro as dane_makro
from .dane.magazyn import Magazyn
from .klocki import REJESTR, Zdarzenia
from .klocki.narzedzia import atr, rsi, sma
from .silnik.stale import CENA
from .swiece import DaneM1, Swiece, zloz

ILE = 20
NA_OBRAZ = 4
PO = 6  # candles drawn after the event
OKNO = 110
TLO, TEKST, SZARY = "#ffffff", "#191919", "#8a8a8a"
NIEB, POM, MORSKI = "#257de0", "#f47230", "#00b894"
# Block, interval, settings different from the defaults.
PRZYKLADY: tuple[tuple[str, str, dict], ...] = (
    ("harmoniczne", "H4", {}), ("harmoniczne", "H1", {}), ("fibo", "H4", {}), ("fibo", "H1", {}),
    ("poziom", "H4", {}), ("pin_bar", "H1", {}), ("objecie", "H1", {}), ("trend", "D", {}),
    ("przeciecie", "H1", {}), ("rsi", "H1", {}), ("dywergencja", "H1", {}), ("donchian", "H1", {}), ("zakres", "H1", {}),
    ("macd", "H1", {}), ("supertrend", "H1", {}), ("supertrend_kierunek", "D", {}), ("keltner", "H1", {}), ("ichimoku", "H4", {}), ("chmura", "D", {}),
    ("stochastic", "H1", {}), ("cci", "H1", {}), ("sar", "H1", {}), ("heikin", "H4", {}), ("kama", "D", {}), ("rsi2", "H4", {}), ("ibs", "D", {}), ("serie", "H4", {}),
    ("zmiennosc", "D", {}), ("sciesnienie", "D", {}), ("od_otwarcia", "H1", {}), ("dzien_nietypowy", "H1", {}), ("luka_weekendowa", "M15", {}),
    ("dzien", "D", {"kalendarz": "ebc"}), ("pora", "H1", {}), ("po_ruchu", "M15", {"pary": "eurusd", "strefa": "Europe/Berlin", "wejscie_g": 14, "wejscie_m": 45, "ruch_od": 60, "zmiany": "ebc", "jak": "za"}),
    ("momentum", "D", {}), ("tydzien", "H4", {}),
    ("bollinger", "H4", {}), ("konsolidacja", "D", {}), ("przesada", "H4", {}), ("trend_phi", "D", {}), ("okragle", "M15", {}),
    ("cofniecie", "H1", {}), ("sila_trendu", "D", {}),
    ("wymiatanie", "M15", {}), ("wymiatanie", "H1", {"zrodlo": "n_dni", "powrot": "cena", "maks_gl": 5}), ("luka", "H1", {}),
    ("struktura", "M5", {}), ("struktura", "H1", {"wejscie": "luka"}), ("blok", "H1", {}),
)  # fmt: skip


def _osie(plt, n: int, z_dolem: bool):
    fig = plt.figure(figsize=(18, 11), facecolor=TLO, layout="constrained")
    siatka = fig.add_gridspec(2, 2)
    osie = []
    for a in range(n):
        if z_dolem:
            g = siatka[a // 2, a % 2].subgridspec(2, 1, height_ratios=(3, 1), hspace=0.02)
            gora = fig.add_subplot(g[0])
            osie.append((gora, fig.add_subplot(g[1], sharex=gora)))
        else:
            osie.append((fig.add_subplot(siatka[a // 2, a % 2]), None))
    return fig, osie


def _swiece(ax, s: Swiece, a: int, b: int) -> None:
    x = np.arange(a, b)
    o, h, l, c = (v[a:b] for v in (s.o, s.h, s.l, s.c))
    ax.vlines(x, l, h, color=SZARY, lw=0.8, zorder=2)
    for m, wypelnienie in ((c >= o, TLO), (c < o, SZARY)):
        ax.bar(x[m], np.maximum(np.abs(c - o)[m], s.pip * 0.2), 0.7, np.minimum(o, c)[m],
               color=wypelnienie, edgecolor=SZARY, lw=0.8, zorder=3)  # fmt: skip
    ax.set_facecolor(TLO)
    for k in ("top", "right"):
        ax.spines[k].set_visible(False)
    ax.grid(axis="y", color="#eeeeee", lw=0.6)
    ax.ticklabel_format(axis="y", style="plain", useOffset=False)
    kroki = np.linspace(a, b - 1, 5).astype(int)
    ax.set_xticks(kroki, [tekst_ny(int(s.t[i]))[:16] for i in kroki], fontsize=8, color=TEKST)
    ax.tick_params(colors=TEKST, labelsize=8)


def _gdzie(s: Swiece, t: int) -> float:
    """Place on the candle axis of a moment that may fall inside a candle."""
    i = int(np.clip(np.searchsorted(s.t, t, side="right") - 1, 0, len(s) - 1))
    if t == s.t[i]:  # the candle itself
        return i
    return i - 0.5 + min(1.0, (t - s.t[i]) / max(1, s.znane[i] - s.t[i]))


def _zdarzenie(ax, s: Swiece, z: Zdarzenia, e: int, a: int, b: int, cena: float) -> None:
    k = int(z.kier[e])
    x = _gdzie(s, int(z.znane[e]) - 1)  # known at the close, so the line stands right after the candle
    ax.axvline(x, color=POM, lw=1.5, zorder=4)
    ax.annotate("known_at", (x, 1), xycoords=("data", "axes fraction"), xytext=(3, -10), textcoords="offset points",
                fontsize=9, color=TEKST)  # fmt: skip
    if np.isfinite(z.strefa_od[e]):
        ax.axhspan(z.strefa_od[e], z.strefa_do[e], color=NIEB, alpha=0.18, lw=0, zorder=1)
        ax.axhline(z.strefa_od[e], color=NIEB, lw=0.6, zorder=1)
    # Zone D is touched in a known minute, so its dot must not stand to the right of known_at.
    pkt = [
        (min(x, _gdzie(s, int(t))), c, n) for n, t, c in zip(z.punkty, z.pkt_t[e], z.pkt_c[e], strict=True)
    ]
    if len(pkt) > 2:
        ax.plot([p[0] for p in pkt], [p[1] for p in pkt], color=NIEB, lw=1.2, zorder=5)
    srodek = np.mean([s.h[a:b].max(), s.l[a:b].min()])
    for px, c, n in pkt:
        ax.plot(px, c, "o", ms=8, color=NIEB, mec=TLO, mew=1.5, zorder=6)
        ax.annotate(n, (px, c), xytext=(0, 9 if c > srodek else -17), textcoords="offset points", ha="center",
                    fontsize=10, weight="bold", color=TEKST, zorder=7)  # fmt: skip
    zaklad = cena if np.isnan(z.limit[e]) else z.limit[e]
    poziomy = []
    if np.isfinite(z.sl[e]):
        poziomy.append(("SL", z.sl[e] if z.sl_typ[e] == CENA else zaklad - k * z.sl[e]))
    if z.tp_typ[e] == CENA:
        poziomy += [(n, v) for n, v in (("TP1", z.tp1[e]), ("TP2", z.tp2[e])) if np.isfinite(v)]
    for n, v in poziomy:
        ax.plot([x, b], [v, v], color=TEKST, lw=1, ls="--", zorder=4)
        ax.annotate(n, (b, v), fontsize=9, color=TEKST, va="center")


def _srednie(ax, s: Swiece, klocek: str, p: dict, a: int, b: int) -> None:
    if klocek in ("trend", "przeciecie"):
        for n, kolor in (("szybka", NIEB), ("wolna", MORSKI)):
            v = sma(s.c, p[n])[a:b]
            ax.plot(np.arange(a, b), v, color=kolor, lw=2, zorder=5)
            ax.annotate(f"SMA {p[n]}", (b - 1, v[-1]), fontsize=9, color=TEKST)


def _panel(ax, dol, s: Swiece, z: Zdarzenia, e: int, klocek: str, p: dict, cena: float) -> None:
    i = int(np.searchsorted(s.znane, z.znane[e], side="right"))
    pierwszy = min([i, *(int(np.searchsorted(s.t, t, side="right")) - 1 for t in z.pkt_t[e])])
    a, b = (
        max(0, min(pierwszy - 12, i - (OKNO if klocek in ("trend", "przeciecie") else 45))),
        min(len(s), i + PO),
    )
    _swiece(ax, s, a, b)
    x = np.arange(a, b)
    _srednie(ax, s, klocek, p, a, b)
    if klocek == "donchian":
        g = np.array([s.h[max(0, j - p["kanal"]) : j].max() for j in x])
        d = np.array([s.l[max(0, j - p["kanal"]) : j].min() for j in x])
        ax.step(x, g, color=NIEB, where="mid", lw=1.2)
        ax.step(x, d, color=NIEB, where="mid", lw=1.2)
    if dol is not None:
        dol.plot(x, rsi(s.c, p["okres"])[a:b], color=NIEB, lw=1.5)
        for prog in (30, 50, 70):
            dol.axhline(prog, color=SZARY, lw=0.7, ls=":")
        dol.set_ylim(0, 100)
        dol.set_ylabel(f"RSI {p['okres']}", fontsize=8, color=TEKST)
        dol.axvline(_gdzie(s, int(z.znane[e]) - 1), color=POM, lw=1.5)
        ax.tick_params(labelbottom=False)
    _zdarzenie(ax, s, z, e, a, b, cena)
    ax.margins(x=0.02)
    rodzaj = z.rodzaje[z.rodzaj[e]]
    wart = atr(s.h, s.l, s.c, 14)[max(0, i - 1)] / s.pip
    ax.set_title(
        f"{s.para} {s.interwal}  {'LONG' if z.kier[e] > 0 else 'SHORT'}  {rodzaj}  {tekst_ny(int(z.znane[e]))} NY   ATR(14) {wart:.0f} pipsów",
        loc="left", fontsize=11, color=TEKST,
    )  # fmt: skip


def _dane(para: str) -> DaneM1:
    return dostep.wczytaj(Magazyn(sciezki.dane()), para, 0, jakosc.SKAZONE_OD)


def narysuj(
    klocek: str, interwal: str, ustawienia: dict, pary: tuple[str, ...], ziarno: int, folder: Path
) -> dict:
    """Draws `ILE` random events and two windows with every event, for finding the missed ones."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    k = REJESTR[klocek]
    p = k.ustawienia(ustawienia)
    g = np.random.default_rng([ziarno, *f"{klocek}{interwal}".encode()])
    wszystkie, we = {}, {}
    for para in pary:
        m1 = _dane(para)
        s = zloz(m1, interwal)
        obok = ({x: zloz(_dane(x), interwal) for x in k.obok if x != para},) if k.obok else ()
        if k.makro:
            m1 = replace(m1, makro=dane_makro.wczytaj(sciezki.dane(), m1.wiedza_do))
        z = k.zdarzenia(s, m1, p, *obok)
        wszystkie[para] = (s, z)
        we[para] = m1.o[
            np.minimum(np.searchsorted(m1.t, z.znane), len(m1) - 1)
        ]  # price at the first possible entry
    pula = [(para, e) for para in pary for e in range(len(wszystkie[para][1]))]
    los = [pula[int(i)] for i in g.choice(len(pula), min(ILE, len(pula)), replace=False)]
    z_dolem = klocek in ("rsi", "dywergencja")
    folder.mkdir(parents=True, exist_ok=True)
    opis = []
    for nr in range(0, len(los), NA_OBRAZ):
        czesc = los[nr : nr + NA_OBRAZ]
        fig, osie = _osie(plt, len(czesc), z_dolem)
        for j, ((ax, dol), (para, e)) in enumerate(zip(osie, czesc, strict=True)):
            s, z = wszystkie[para]
            _panel(ax, dol, s, z, e, klocek, p, float(we[para][e]))
            ax.set_title(
                f"nr {nr + j + 1}   " + ax.get_title(loc="left"), loc="left", fontsize=11, color=TEKST
            )
            opis.append(
                {
                    "nr": nr + j + 1, "para": para, "znane": tekst_ny(int(z.znane[e])), "kier": int(z.kier[e]),
                    "rodzaj": z.rodzaje[z.rodzaj[e]], "strefa": [float(z.strefa_od[e]), float(z.strefa_do[e])],
                    "punkty": {n: [tekst_ny(int(t)), float(c)] for n, t, c in zip(z.punkty, z.pkt_t[e], z.pkt_c[e], strict=True)},
                }
            )  # fmt: skip
        fig.savefig(folder / f"{klocek}_{interwal}_{nr // NA_OBRAZ + 1}.png", dpi=75)
        plt.close(fig)
    # Whole windows: every event of the block, to look for the ones it did not find.
    fig, osie = _osie(plt, 2, z_dolem)
    fig.set_size_inches(18, 7)
    for (ax, dol), para in zip(osie, g.choice(pary, 2, replace=False), strict=True):
        s, z = wszystkie[str(para)]
        od = int(g.integers(300, len(s) - 200))
        a, b = od, od + 130
        _swiece(ax, s, a, b)
        _srednie(ax, s, klocek, p, a, b)
        if dol is not None:
            dol.plot(np.arange(a, b), rsi(s.c, p["okres"])[a:b], color=NIEB, lw=1.5)
            dol.axhline(30, color=SZARY, lw=0.7, ls=":")
            dol.axhline(70, color=SZARY, lw=0.7, ls=":")
        w = np.flatnonzero((z.znane > s.znane[a]) & (z.znane <= s.znane[b - 1]))
        for e in w.tolist():
            kier = int(z.kier[e])
            i = int(np.searchsorted(s.znane, z.znane[e]))  # candle in which it became known
            y = s.l[min(i, b - 1)] if kier > 0 else s.h[min(i, b - 1)]
            ax.annotate("", (i, y), xytext=(0, -26 * kier), textcoords="offset points",
                        arrowprops={"arrowstyle": "-|>", "color": NIEB if kier > 0 else POM, "lw": 1.5})  # fmt: skip
        ax.set_title(
            f"okno: {para} {interwal}, zdarzenia: {len(w)} (niebieska strzałka long, pomarańczowa short)",
            loc="left",
            fontsize=11,
        )
    fig.savefig(folder / f"{klocek}_{interwal}_okna.png", dpi=75)
    plt.close(fig)
    (folder / f"{klocek}_{interwal}.json").write_text(
        json.dumps(opis, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return {
        "klocek": klocek, "interwal": interwal, "zdarzen": len(pula),
        "pominiete": {x: sum(z.pominiete.get(x, 0) for _, z in wszystkie.values()) for _, z in wszystkie.values() for x in z.pominiete},
    }  # fmt: skip
