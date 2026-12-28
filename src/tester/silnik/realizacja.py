"""The engine: turns orders into trades on M1 candles. Rules: docs/moduly/silnik.md."""

from __future__ import annotations

from dataclasses import dataclass, fields

import numpy as np
from numba import njit

from .. import licznik, sejf
from .koszty import Koszty
from .stale import BLOK, CENA, DYSTANS, NIGDY, R
from .tasma import Tasma
from .zlecenia import DO_PIATKU, Trzymanie, Wyjscia, Zlecenia

EPS = 1e-9
SWAP_DNI = np.array([1.0, 1.0, 3.0, 1.0, 1.0, 0.0, 0.0])  # by weekday of the FX day that ends

SL, SL_KROCZACY, TP, WEEKEND, CZAS, SYGNAL, SL_WEJSCIE = range(7)
POWODY = ("SL", "SL kroczący", "TP", "weekend", "czas", "sygnał wyjścia", "SL na cenie wejścia")

# Why an order did not become a trade.
WYGASLO, NIEWAZNE, SL_PRZED, TP_PRZED, ZLE_CENY, WYJSCIE_JUZ, ZAJETE, POZA = range(8)
ODRZUCENIA = (
    "wygasło", "unieważnione", "SL przed wejściem", "TP przed wejściem", "cena za SL lub TP",
    "warunek wyjścia już spełniony", "pozycja już otwarta", "SL lub TP poza granicami",
)  # fmt: skip


@dataclass(frozen=True)
class Zarzadzanie:
    """What happens to an open position besides its first SL and TP. Infinity: never."""

    na_zero_po: float = np.inf  # profit in R after which SL goes to the entry price
    zapas: float = 0.0  # pips beyond the entry price, on the side of profit
    czesc_po: float = np.inf  # profit in R after which a part is closed
    czesc: float = 0.0  # share of what is still open
    kroczacy: float = np.inf  # distance of SL from the best price, in R


BEZ_ZARZADZANIA = Zarzadzanie()


@dataclass(frozen=True)
class Transakcje:
    """Closed trades. Times are UTC; prices are what the account would really get."""

    zlecenie: np.ndarray  # index of the order
    kier: np.ndarray
    sygnal_t: np.ndarray
    wejscie_t: np.ndarray
    wejscie: np.ndarray
    sl: np.ndarray
    tp1: np.ndarray
    tp2: np.ndarray
    wyjscie1_t: np.ndarray  # partial exit at TP1; 0 when there was none
    wyjscie1: np.ndarray
    wyjscie_t: np.ndarray
    wyjscie: np.ndarray
    powod: np.ndarray
    r: np.ndarray
    koszt_spread: np.ndarray  # costs in R
    koszt_poslizg: np.ndarray
    koszt_swap: np.ndarray
    przez_luke: np.ndarray
    sl_gorzej: np.ndarray  # further loss in R if SL had filled at the worst price of its minute
    czesc_t: np.ndarray  # the part closed by the management of the position; 0 when there was none
    czesc: np.ndarray
    limitem: np.ndarray  # filled by a waiting order: in the first minute only SL counts
    odrzucone: dict[str, int]
    otwarta_od: int | None  # entry of a position still open when the data end

    def __len__(self) -> int:
        return len(self.r)

    @property
    def koszt(self) -> np.ndarray:
        return self.koszt_spread + self.koszt_poslizg + self.koszt_swap

    def powod_tekst(self, i: int) -> str:
        return POWODY[int(self.powod[i])]

    def kolumny(self) -> dict[str, np.ndarray]:
        return {
            p.name: getattr(self, p.name) for p in fields(self) if p.name not in ("odrzucone", "otwarta_od")
        }


@njit(cache=True)
def _wejscie(
    t, o, h, l, d_bid, d_ask, wolno, posl, n,
    sygnal, gotowe, wazne_do, niewazne_od, k, limit, sl_typ, sl, tp_typ, tp1, tp2,
    sl_min, sl_max, tp_min, tp_max, sl_pomin, tp_pomin, w_znane, w_stan, w_sl,
):  # fmt: skip
    """Finds the entry minute of one order. Returns (minute or -1, reason, price, sl, tp1, tp2)."""
    nan = np.nan
    i = np.searchsorted(t, sygnal)
    while True:
        if i >= n or t[i] > wazne_do or t[i] >= niewazne_od:
            pierwsze = i < n and niewazne_od <= wazne_do
            return -1, NIEWAZNE if pierwsze else WYGASLO, nan, nan, nan, nan
        # Side on which a long (short) position is opened and closed.
        d_we, d_wy = (d_ask[i], -d_bid[i]) if k > 0 else (-d_bid[i], d_ask[i])
        if t[i] >= gotowe and wolno[i]:
            cena = nan
            if np.isnan(limit):
                cena = o[i] + d_we + k * posl
            elif k * ((l[i] if k > 0 else h[i]) + d_we - limit) <= EPS:
                # Price already beyond the level at the open: this is a market fill, never worse than the limit.
                rynek = o[i] + d_we + k * posl
                cena = min(limit, rynek) if k > 0 else max(limit, rynek)
            if not np.isnan(cena):
                break
        if sl_typ == CENA and k * ((l[i] if k > 0 else h[i]) + d_wy - sl) <= EPS:
            return -1, SL_PRZED, nan, nan, nan, nan
        if tp_typ == CENA and not np.isnan(tp1) and k * ((h[i] if k > 0 else l[i]) + d_wy - tp1) >= -EPS:
            return -1, TP_PRZED, nan, nan, nan, nan
        i += 1
    if sl_typ == DYSTANS:
        sl = cena - k * sl
    ryzyko, zamkniecie = k * (cena - sl), o[i] + d_wy
    if ryzyko < sl_min - EPS or ryzyko > sl_max + EPS:
        # A level of the chart that the price has already passed is not brought back by a wider stop.
        if ryzyko <= EPS or (sl_typ == CENA and k * (zamkniecie - sl) <= EPS):
            return -1, ZLE_CENY, nan, nan, nan, nan
        if sl_pomin:
            return -1, POZA, nan, nan, nan, nan
        ryzyko = min(max(ryzyko, sl_min), sl_max)
        sl = cena - k * ryzyko
        # A limit order fills later than at the open, but always a whole spread away from the closing side.
        if ryzyko <= d_bid[i] + d_ask[i] + EPS:
            return -1, ZLE_CENY, nan, nan, nan, nan
    if tp_typ == DYSTANS:
        tp1, tp2 = cena + k * tp1, cena + k * tp2
    elif tp_typ == R:
        tp1, tp2 = cena + k * tp1 * ryzyko, cena + k * tp2 * ryzyko
    if ryzyko <= EPS or k * (zamkniecie - sl) <= EPS or k * (tp1 - cena) <= EPS or k * (tp2 - tp1) <= EPS:
        return -1, ZLE_CENY, nan, nan, nan, nan  # comparisons with a missing target are false
    z1, z2 = k * (tp1 - cena), k * (tp2 - cena)
    if z1 < tp_min - EPS or z1 > tp_max + EPS or z2 < tp_min - EPS or z2 > tp_max + EPS:
        if tp_pomin:
            return -1, POZA, nan, nan, nan, nan
        tp1 = cena + k * min(max(z1, tp_min), tp_max)
        if not np.isnan(tp2):
            tp2 = cena + k * min(max(z2, tp_min), tp_max)
            if k * (tp2 - tp1) <= EPS:
                tp2 = nan  # both at the same bound: the whole position closes there
    j = np.searchsorted(w_znane, t[i], side="right") - 1
    if j >= 0 and (w_stan[j] or min(k * (zamkniecie - w_sl[j]), k * (cena - w_sl[j])) <= EPS):
        return -1, WYJSCIE_JUZ, nan, nan, nan, nan
    return i, -1, cena, sl, tp1, tp2


@njit(cache=True)
def _prowadz(
    i0, t, o, h, l, d_bid, d_ask, doba, piatek, luka, posl, swap, n,
    k, cena, sl, tp1, tp2, udzial1, na_zero, limit, moneta, maks_czas, w_znane, w_stan, w_sl, gora, dol, spokojny,
):  # fmt: skip
    """Follows one position to its end. Returns (minute or -1, price, reason, tp1 minute, r, costs, gap)."""
    reszta, wynik, i1 = 1.0, 0.0, -1
    k_spread = (d_bid[i0] + d_ask[i0]) / 2
    k_posl = max(0.0, k * (cena - (o[i0] + (d_ask[i0] if k > 0 else -d_bid[i0]))))
    k_swap, przez = 0.0, False
    if np.isnan(tp2):
        udzial1 = 1.0
    j = np.searchsorted(w_znane, t[i0], side="right") - 1
    koniec = min(piatek[i0], t[i0] + maks_czas)
    i = i0 - 1
    while i + 1 < n:
        i += 1
        while j + 1 < len(w_znane) and w_znane[j + 1] <= t[i]:
            j += 1
        d_wy = -d_bid[i] if k > 0 else d_ask[i]
        stop, powod_sl = sl, SL
        if j >= 0 and k * (w_sl[j] - sl) > 0:
            stop, powod_sl = w_sl[j], SL_KROCZACY
        b = i // BLOK
        if i > i0 and i % BLOK == 0 and b < len(spokojny) and spokojny[b]:
            ost, cel = i + BLOK - 1, tp1 if reszta == 1.0 else tp2
            if (
                t[ost] < koniec
                and (j + 1 == len(w_znane) or w_znane[j + 1] > t[ost])
                and not (j >= 0 and w_stan[j])
                and not k * ((dol[b] if k > 0 else gora[b]) + d_wy - stop) <= EPS
                and not k * ((gora[b] if k > 0 else dol[b]) + d_wy - cel) >= -EPS
            ):
                i = ost
                continue
        otw = o[i] + d_wy
        cena_wy, powod = np.nan, -1
        if i > i0:
            przez = przez or luka[i]
            for d in range(doba[i - 1], doba[i]):
                k_swap += reszta * swap * SWAP_DNI[(d + 3) % 7]
            if k * (otw - stop) <= EPS:
                cena_wy, powod = otw, powod_sl
            elif t[i] >= piatek[i0]:
                cena_wy, powod = otw, WEEKEND
            elif t[i] >= t[i0] + maks_czas:
                cena_wy, powod = otw, CZAS
            elif j >= 0 and w_stan[j]:
                cena_wy, powod = otw, SYGNAL
        na_otwarciu = powod >= 0
        if powod < 0:
            licz_tp = not (limit and i == i0)
            dobra = (h[i] if k > 0 else l[i]) + d_wy
            byl_sl = k * ((l[i] if k > 0 else h[i]) + d_wy - stop) <= EPS
            byl_tp1 = licz_tp and reszta == 1.0 and k * (dobra - tp1) >= -EPS
            if (byl_tp1 and (not byl_sl or moneta)) or (licz_tp and reszta < 1.0 and not byl_sl):
                if reszta == 1.0:
                    wynik += udzial1 * k * (tp1 - cena)
                    k_spread += udzial1 * (d_bid[i] + d_ask[i]) / 2
                    reszta, i1 = 1.0 - udzial1, i
                    if reszta <= 0:
                        return i, tp1, TP, -1, wynik, k_spread, k_posl, k_swap, przez, False
                if not byl_sl and k * (dobra - tp2) >= -EPS:
                    wynik += reszta * k * (tp2 - cena)
                    k_spread += reszta * (d_bid[i] + d_ask[i]) / 2
                    return i, tp2, TP, i1, wynik, k_spread, k_posl, k_swap, przez, False
            if byl_sl:
                cena_wy, powod = stop, powod_sl
            elif i1 == i and na_zero and k * (cena - sl) > 0:
                sl = cena
        if powod >= 0:
            cena_wy -= k * posl
            wynik += reszta * k * (cena_wy - cena)
            k_spread += reszta * (d_bid[i] + d_ask[i]) / 2
            k_posl += reszta * posl
            return i, cena_wy, powod, i1, wynik, k_spread, k_posl, k_swap, przez, na_otwarciu
    return -1, np.nan, -1, i1, wynik, k_spread, k_posl, k_swap, przez, False


@njit(cache=True)
def _wejscia(m, t, o, h, l, d_bid, d_ask, wolno, posl, z_i, z_f, w_znane, w_long, w_short, w_sl_l, w_sl_s):
    we, powod, ceny = np.empty(m, np.int64), np.empty(m, np.int64), np.empty((m, 4))
    for a in range(m):
        k = z_i[4, a]
        w = _wejscie(
            t, o, h, l, d_bid, d_ask, wolno, posl, len(t),
            z_i[0, a], z_i[1, a], z_i[2, a], z_i[3, a], k, z_f[0, a], z_i[5, a], z_f[1, a], z_i[6, a], z_f[2, a],
            z_f[3, a], z_f[5, a], z_f[6, a], z_f[7, a], z_f[8, a], z_i[8, a] > 0, z_i[9, a] > 0,
            w_znane, w_long if k > 0 else w_short, w_sl_l if k > 0 else w_sl_s,
        )  # fmt: skip
        we[a], powod[a] = w[0], w[1]
        ceny[a, 0], ceny[a, 1], ceny[a, 2], ceny[a, 3] = w[2], w[3], w[4], w[5]
    return we, powod, ceny


@njit(cache=True)
def _pozycje(
    kolej, we, ceny, t, o, h, l, d_bid, d_ask, doba, piatek, luka, posl, swap, maks_czas,
    z_i, z_f, moneta, w_znane, w_long, w_short, w_sl_l, w_sl_s, gora, dol, spokojny,
):  # fmt: skip
    """One position at a time. Rows of the result follow the entry order."""
    calk, ulam = np.empty((len(kolej), 6), np.int64), np.empty((len(kolej), 5))
    ile, wolne_od, zajete, otwarta = 0, -1, 0, -1
    for a in kolej:
        if we[a] <= wolne_od:
            zajete += 1
            continue
        k = z_i[4, a]
        w = _prowadz(
            we[a], t, o, h, l, d_bid, d_ask, doba, piatek, luka, posl, swap, len(t),
            k, ceny[a, 0], ceny[a, 1], ceny[a, 2], ceny[a, 3], z_f[4, a], z_i[7, a] > 0, not np.isnan(z_f[0, a]), moneta[a], maks_czas,
            w_znane, w_long if k > 0 else w_short, w_sl_l if k > 0 else w_sl_s, gora, dol, spokojny,
        )  # fmt: skip
        if w[0] < 0:
            otwarta, wolne_od = we[a], len(t)
            continue
        # Closed at the open: the rest of that minute is free for the next position.
        wolne_od = w[0] - 1 if w[9] else w[0]
        calk[ile, 0], calk[ile, 1], calk[ile, 2], calk[ile, 3], calk[ile, 4] = a, w[0], w[2], w[3], int(w[8])
        calk[ile, 5] = int(w[9])
        ulam[ile, 0], ulam[ile, 1], ulam[ile, 2], ulam[ile, 3], ulam[ile, 4] = w[1], w[4], w[5], w[6], w[7]
        ile += 1
    return calk[:ile], ulam[:ile], zajete, otwarta


def piatki(tasma: Tasma, trzymanie: Trzymanie) -> np.ndarray:
    """When the week closes the position; never, when it may be held over weekends."""
    return np.full(len(tasma.dane), NIGDY) if trzymanie.weekend else tasma.piatek


def zdazy(tasma: Tasma, trzymanie: Trzymanie) -> np.ndarray | bool:
    """Minutes from which the longest position still ends before the data do.

    Trades cut by the end of the data are dropped. With long ones these would be mostly winners, since
    losers have met their stop by then.
    """
    d = tasma.dane
    return d.t < d.wiedza_do - trzymanie.sekundy - 86400 if trzymanie.weekend else True


def symuluj(
    tasma: Tasma,
    zlecenia: Zlecenia,
    koszty: Koszty,
    wyjscia: Wyjscia | None = None,
    godziny: list[tuple[int, int]] | None = None,
    *,
    przepustka: sejf.Przepustka | None = None,
    skrot: str | None = None,
    proba: licznik.Proba | None = None,
    konflikt: str = "strata",
    ziarno: int = 0,
    trzymanie: Trzymanie = DO_PIATKU,
    dni: tuple[int, ...] = (),
    zarzadzanie: Zarzadzanie = BEZ_ZARZADZANIA,
    za_swingiem: Wyjscia | None = None,
) -> Transakcje:
    """`za_swingiem`: levels known from a given moment, to which SL is moved when they are closer."""
    d = tasma.dane
    sejf.pilnuj(d.wiedza_do, d.prawdziwe, przepustka, skrot)
    if d.prawdziwe:
        od = int(zlecenia.sygnal.min()) if len(zlecenia) else d.wiedza_do
        licznik.pilnuj(proba, zasady=skrot, koszty=koszty.slownik(), para=d.para, od=od, do=d.wiedza_do)
    if konflikt not in ("strata", "losowo"):
        raise ValueError("konflikt: „strata” albo „losowo”")
    wy = wyjscia or Wyjscia.brak()
    if len(wy.znane) and (np.diff(wy.znane) <= 0).any():
        raise ValueError("Wyjścia muszą być ułożone według czasu.")
    m, z = len(zlecenia), zlecenia
    z_i = np.stack([z.sygnal, z.gotowe, z.wazne_do, z.niewazne_od, z.kier, z.sl_typ, z.tp_typ, z.na_zero, z.sl_pomin, z.tp_pomin])  # fmt: skip
    z_f = np.stack([z.limit, z.sl, z.tp1, z.tp2, z.udzial1, z.sl_min, z.sl_max, z.tp_min, z.tp_max])
    spread = np.where(tasma.rollover, koszty.mnoznik_1700, 1.0) * koszty.spread[d.para] * d.pip
    d_bid, d_ask = (np.zeros(len(d)), spread) if koszty.wykres == "bid" else (spread / 2, spread / 2)
    posl, swap = koszty.poslizg * d.pip, koszty.swap * d.pip
    wspolne = (wy.znane, wy.long, wy.short, wy.sl_long, wy.sl_short)
    we, powod, ceny = _wejscia(
        m,
        d.t,
        d.o,
        d.h,
        d.l,
        d_bid,
        d_ask,
        tasma.dozwolone(godziny or [], dni) & zdazy(tasma, trzymanie),
        posl,
        z_i,
        z_f,
        *wspolne,
    )
    kolej = np.lexsort((np.arange(m), z.gotowe, we))
    kolej = kolej[we[kolej] >= 0]
    moneta = np.zeros(m, bool) if konflikt == "strata" else np.random.default_rng(ziarno).random(m) < 0.5
    calk, ulam, zajete, otwarta = _pozycje(
        kolej, we, ceny, d.t, d.o, d.h, d.l, d_bid, d_ask, tasma.doba, piatki(tasma, trzymanie), tasma.luka, posl, swap, trzymanie.sekundy,
        z_i, z_f, moneta, *wspolne, *tasma.bloki,
    )  # fmt: skip
    a, wyj, i1 = calk[:, 0], calk[:, 1], calk[:, 3]
    cena, sl, tp1, tp2 = ceny[a].T
    k, ryzyko = z.kier[a], z.kier[a] * (cena - sl)
    najgorsza = np.where(k > 0, d.l[wyj] - d_bid[wyj], d.h[wyj] + d_ask[wyj]) - k * posl
    w_srodku = np.isin(calk[:, 2], (SL, SL_KROCZACY)) & (calk[:, 5] == 0)
    zostalo = np.where(i1 >= 0, 1 - z.udzial1[a], 1.0)
    ile = np.bincount(powod[powod >= 0], minlength=len(ODRZUCENIA))
    ile[ZAJETE] = zajete
    return Transakcje(
        zlecenie=a, kier=z.kier[a], sygnal_t=z.sygnal[a], wejscie_t=d.t[we[a]], wejscie=cena, sl=sl, tp1=tp1, tp2=tp2,
        wyjscie1_t=np.where(i1 >= 0, d.t[i1], 0), wyjscie1=np.where(i1 >= 0, tp1, np.nan),
        wyjscie_t=d.t[wyj], wyjscie=ulam[:, 0], powod=calk[:, 2],
        r=(ulam[:, 1] - ulam[:, 4]) / ryzyko, koszt_spread=ulam[:, 2] / ryzyko, koszt_poslizg=ulam[:, 3] / ryzyko,
        koszt_swap=ulam[:, 4] / ryzyko, przez_luke=calk[:, 4].astype(bool),
        sl_gorzej=np.where(w_srodku, np.maximum(0, k * (ulam[:, 0] - najgorsza)) * zostalo / ryzyko, 0.0),
        czesc_t=np.zeros(len(a), np.int64), czesc=np.full(len(a), np.nan), limitem=(~np.isnan(z.limit[a])).astype(np.int64),
        odrzucone={n: int(x) for n, x in zip(ODRZUCENIA, ile, strict=True)},
        otwarta_od=int(d.t[otwarta]) if otwarta >= 0 else None,
    )  # fmt: skip
