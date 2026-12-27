"""HTTP interface of the local program. Only this computer may talk to it."""

from __future__ import annotations

import datetime as dt
import json
import logging
import re
import shutil
import time
import unicodedata
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

import numpy as np
from fastapi import Body, FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .. import __version__, czas, klucz, protokol, sciezki
from ..badanie import Badana, Ustawienia, rozwin
from ..dane import przeglad
from ..dane.dostep import wczytaj as wczytaj_m1
from ..dane.eodhd import LIMIT_DOBOWY, MAKS_DNI, BladEODHD, KlientEODHD, LicznikWywolan
from ..dane.magazyn import BrakDanych, Magazyn
from ..dane.maskowanie import zamaskuj
from ..historia import HistoriaNaruszona
from ..klocki import REJESTR
from ..licznik import BezLicznika
from ..przebieg import Zakres
from ..sejf import SejfZamkniety
from ..silnik import Koszty
from ..silnik.koszty import SPREADY
from ..strategia import INTERWALY_KLOCKOW, ZlaStrategia, opisz, wczytaj
from ..swiece import INTERWALY, DaneM1, zloz
from ..wersja import wersja_kodu
from . import testy, wyniki
from .praca import Praca, Zajete

log = logging.getLogger(__name__)
STATYCZNE = Path(__file__).parent / "static"
M1_OD, H1_OD = "2009-09-01", "2020-09-01"
DLUGI = 400  # most candles sent for one chart

Cialo = Annotated[dict, Body()]

# Mistakes the user can fix; their text goes to the screen as it is.
ZROZUMIALE = (ZlaStrategia, testy.ZlyTest, BrakDanych, BladEODHD, SejfZamkniety, BezLicznika, HistoriaNaruszona, Zajete, wyniki.NieMaWyniku, ValueError)  # fmt: skip


def _plik_strategii(id_: str) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,80}", id_):
        raise ZlaStrategia("Nie ma takiej strategii.")
    return sciezki.strategie() / f"{id_}.json"


def _id_z_nazwy(nazwa: str) -> str:
    t = unicodedata.normalize("NFKD", nazwa.lower().replace("ł", "l")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9.]+", "-", t).strip("-.")[:60] or "strategia"


def _folder_strategii() -> Path:
    f = sciezki.strategie()
    if not f.exists():
        f.mkdir(parents=True)
        for p in sorted(sciezki.wbudowane().glob("*.json")):
            if p.name != "badanie.json":
                shutil.copy(p, f / f"{_id_z_nazwy(p.stem)}.json")
    return f


def _pelna(d: dict) -> tuple[dict, Badana]:
    """Every setting written out, plus the variants in the short form the editor uses."""
    b = rozwin(d)
    return {**wczytaj(d).slownik(), "warianty": d.get("warianty", [])}, b


def _klient() -> KlientEODHD:
    return KlientEODHD(klucz.odczytaj(), LicznikWywolan(sciezki.dane() / "limit_eodhd.json"))


def _data(t: int) -> str:
    return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%Y-%m-%d")


def utworz(
    *, probny: bool = False, praca: Praca | None = None, zamknij: Callable[[], None] | None = None
) -> FastAPI:
    app = FastAPI(
        title="Tester strategii", version=__version__, docs_url=None, redoc_url=None, openapi_url=None
    )
    praca = praca or Praca()
    app.state.praca, app.state.ostatnie = praca, time.monotonic()

    @app.middleware("http")
    async def tylko_ten_komputer(z: Request, dalej):  # type: ignore[no-untyped-def]
        # A page from the internet can send requests here too. It cannot fake the host name it was
        # loaded from, and it cannot add this header without a permission that is never given.
        host = (z.headers.get("host") or "").rsplit(":", 1)[0]
        if host not in ("127.0.0.1", "localhost", "testserver"):
            return JSONResponse({"blad": "Program działa tylko na tym komputerze."}, 403)
        if z.method != "GET" and z.headers.get("x-tester") != "1":
            return JSONResponse({"blad": "Odrzucono zapytanie spoza programu."}, 403)
        app.state.ostatnie = time.monotonic()
        o = await dalej(z)
        o.headers["Cache-Control"] = "no-store"
        o.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
        )
        o.headers["X-Content-Type-Options"] = "nosniff"
        return o

    @app.exception_handler(Exception)
    async def blad(_: Request, e: Exception) -> JSONResponse:
        log.exception("Błąd programu")
        return JSONResponse({"blad": f"Błąd programu: {zamaskuj(e)}"}, 500)

    for typ in ZROZUMIALE:

        @app.exception_handler(typ)
        async def zrozumialy(_: Request, e: Exception) -> JSONResponse:
            return JSONResponse({"blad": zamaskuj(e)}, 404 if isinstance(e, wyniki.NieMaWyniku) else 422)

    # --- program

    @app.get("/api/stan")
    def stan() -> dict:
        return {
            "wersja": __version__, "kod": wersja_kodu(), "probny": probny, "praca": praca.stan(), **testy.proby(probny),
        }  # fmt: skip

    @app.post("/api/praca/przerwij")
    def przerwij() -> dict:
        praca.przerwij()
        return praca.stan()

    @app.post("/api/zamknij")
    def koniec() -> dict:
        if zamknij:
            zamknij()
        return {"zamykam": bool(zamknij)}

    # --- strategies

    @app.get("/api/klocki")
    def klocki() -> dict:
        return {
            "interwaly": list(INTERWALY_KLOCKOW),
            "klocki": [
                {
                    "id": k.id, "nurt": k.nurt, "nazwa": k.nazwa, "role": list(k.role),
                    "parametry": [
                        {
                            "klucz": p.klucz, "nazwa": p.nazwa, "domyslna": p.domyslna, "min": p.min, "maks": p.maks,
                            "krok": p.krok, "opcje": [list(o) for o in p.opcje], "jednostka": p.jednostka,
                        }
                        for p in k.parametry
                    ],
                }
                for k in REJESTR.values()
            ],
        }  # fmt: skip

    @app.get("/api/strategie")
    def strategie() -> list[dict]:
        ostatnie: dict[str, dict] = {}
        for x in _wyniki():
            for s in x["strategie"]:
                ostatnie.setdefault(
                    s["skrot"], {"wynik": x["id"], "kiedy": x["kiedy"], "werdykt": s["werdykt"]}
                )
        w: list[dict] = []
        for p in sorted(_folder_strategii().glob("*.json")):
            try:
                d, b = _pelna(json.loads(p.read_text(encoding="utf-8")))
            except (ValueError, KeyError) as e:
                w.append({"id": p.stem, "blad": f"Pliku {p.name} nie da się odczytać: {e}"})
                continue
            skrot = protokol.skrot_definicji(b.warianty[0])
            w.append(
                {
                    "id": p.stem,
                    "definicja": d,
                    "opis": opisz(wczytaj(d)),
                    "warianty": list(b.opisy),
                    "ostatni": ostatnie.get(skrot),
                }
            )
        return w

    @app.post("/api/opis")
    def opis(d: Cialo) -> dict:
        try:
            pelna, b = _pelna(d)
        except (ValueError, KeyError, TypeError, IndexError) as e:
            return {"blad": str(e)}
        return {"opis": opisz(wczytaj(pelna)), "warianty": list(b.opisy)}

    @app.post("/api/strategie")
    def zapisz_strategie(z: Cialo) -> dict:
        d, _ = _pelna(z.get("definicja") or {})
        folder, stary = _folder_strategii(), z.get("id")
        nazwy = {p.stem: p for p in folder.glob("*.json") if p.stem != stary}
        for p in nazwy.values():
            if json.loads(p.read_text(encoding="utf-8")).get("nazwa") == d["nazwa"]:
                raise ZlaStrategia(f"Strategia „{d['nazwa']}” już istnieje. Zmień nazwę.")
        id_ = stary or _id_z_nazwy(d["nazwa"])
        if not stary:
            podstawa, i = id_, 2
            while id_ in nazwy:
                id_, i = f"{podstawa}-{i}", i + 1
        protokol.zapisz(_plik_strategii(id_), json.dumps(d, ensure_ascii=False, indent=2) + "\n")
        return {"id": id_}

    @app.delete("/api/strategie/{id_}")
    def usun_strategie(id_: str) -> dict:
        _plik_strategii(id_).unlink(missing_ok=True)
        return {"id": id_}

    @app.get("/api/strategie/{id_}/plik")
    def plik_strategii(id_: str) -> Response:
        p = _plik_strategii(id_)
        if not p.exists():
            raise ZlaStrategia("Nie ma takiej strategii.")
        return _do_pobrania(p.read_text(encoding="utf-8"), p.name, "application/json")

    # --- tests

    @app.get("/api/test")
    def test() -> dict:
        stan_par = {} if probny else przeglad.stan_par(sciezki.dane())
        k = Koszty()
        return {
            "pary": [{"para": p, "sa_dane": probny or p in stan_par} for p in SPREADY], "zakres": testy.zakres_mozliwy(probny),
            "koszty": {"spread": k.spread, "poslizg": k.poslizg, "swap": k.swap}, "lata_nauki": testy.LATA_NAUKI,
        }  # fmt: skip

    @app.post("/api/test")
    def zacznij_test(z: Cialo) -> dict:
        zlecony = testy.przygotuj(z, probny=probny)
        opis = ", ".join(b.nazwa for b in zlecony.badane)
        praca.zacznij("test", f"Test: {opis}", lambda p: testy.wykonaj(zlecony, p, probny=probny))
        return praca.stan()

    # --- results

    def _wyniki() -> list[dict]:
        return [x for x in wyniki.lista() if (x["dane"] == testy.PROBNE) == probny]

    @app.get("/api/wyniki")
    def lista_wynikow() -> list[dict]:
        return _wyniki()

    @app.get("/api/wyniki/{id_}")
    def wynik(id_: str) -> dict:
        w = wyniki.wczytaj(id_)
        return {
            **{k: v for k, v in w.items() if k not in ("strategie", "badane")}, "id": id_, "sejf_mozliwy": "badane" in w and "sejf" not in w,
            "strategie": [{k: v for k, v in s.items() if k != "transakcje"} for s in w["strategie"]],
        }  # fmt: skip

    def _strategia(id_: str, nr: int) -> dict:
        s = wyniki.wczytaj(id_)["strategie"]
        if not 0 <= nr < len(s):
            raise wyniki.NieMaWyniku("Nie ma takiej strategii w tym wyniku.")
        return s[nr]

    @app.get("/api/wyniki/{id_}/{nr}/transakcje")
    def transakcje(id_: str, nr: int) -> dict:
        t = _strategia(id_, nr)["transakcje"]
        return {k: [x[k] for x in t] for k in (t[0] if t else {}) if k != "warunki"}

    @app.get("/api/wyniki/{id_}/{nr}/transakcje.csv")
    def transakcje_csv(id_: str, nr: int) -> Response:
        s = _strategia(id_, nr)
        return _do_pobrania(
            protokol.csv(s["transakcje"]), f"{_id_z_nazwy(s['nazwa'])}-transakcje.csv", "text/csv"
        )

    @app.get("/api/wyniki/{id_}/{nr}/strategia.json")
    def strategia_wyniku(id_: str, nr: int) -> Response:
        s = _strategia(id_, nr)
        return _do_pobrania(
            json.dumps(s["definicja"], ensure_ascii=False, indent=2),
            f"{_id_z_nazwy(s['nazwa'])}.json",
            "application/json",
        )

    @app.get("/api/wyniki/{id_}/plik")
    def plik_wyniku(id_: str) -> Response:
        return _do_pobrania(
            json.dumps(wyniki.wczytaj(id_), ensure_ascii=False), f"wynik-{id_}.json", "application/json"
        )

    @app.post("/api/wyniki/plik")
    async def wynik_z_pliku(z: Request) -> dict:
        return {"id": wyniki.dodaj_z_pliku(await z.body())}

    @app.get("/api/wyniki/{id_}/{nr}/transakcje/{i}/wykres")
    def wykres(id_: str, nr: int, i: int, interwal: str = "") -> dict:
        t = _strategia(id_, nr)["transakcje"]
        if not 0 <= i < len(t):
            raise wyniki.NieMaWyniku("Nie ma takiej transakcji.")
        x = t[i]
        syg = next(w for w in x["warunki"] if w["rola"] == "sygnal")
        interwal = interwal or syg["interwal"]
        if interwal not in INTERWALY:
            raise ValueError("Nieznany interwał.")
        krok = INTERWALY[interwal]
        poczatek = min(
            [x["sygnal_t"], *(p[1] for w in x["warunki"] if w["rola"] != "kontekst" for p in w["punkty"])]
        )
        do = x["wyjscie_t"] + 25 * krok
        # The older end gives way: the trade itself always stays in view.
        od = max(poczatek - 40 * krok, do - DLUGI * krok - 3 * 86400)
        s = zloz(_m1(x["para"], od - 5 * 86400, do), interwal)
        s_od = int(np.searchsorted(s.t, od))
        return {
            "transakcja": x, "interwal": interwal, "pip": s.pip,
            "swiece": {"t": s.t[s_od:].tolist(), "znane": s.znane[s_od:].tolist(), **{k: getattr(s, k)[s_od:].round(6).tolist() for k in "ohlc"}},
        }  # fmt: skip

    def _m1(para: str, od: int, do: int) -> DaneM1:
        if probny:
            return _probne(para).do(do)
        return wczytaj_m1(Magazyn(sciezki.dane()), para, max(od, czas.z_utc(testy.OD)), do)

    @app.post("/api/wyniki/{id_}/sejf")
    def sejf(id_: str) -> dict:
        w = wyniki.wczytaj(id_)
        if probny or "badane" not in w:
            raise SejfZamkniety(
                "Sejf jest tylko dla wyników policzonych w tym programie na prawdziwych cenach."
            )
        badane = tuple(Badana(b["nazwa"], tuple(b["warianty"]), tuple(b["opisy"])) for b in w["badane"])
        zakres = Zakres(tuple(w["zakres"]["pary"]), w["zakres"]["od"], w["zakres"]["do"])
        k = w["koszty"]
        koszty = Koszty(k["spread"], k["poslizg"], k["swap"], k["mnoznik_1700"], k["wykres"])
        p = protokol.Protokol(
            badane, Ustawienia(zakres, ((zakres.od, zakres.do),), koszty, ziarno=w["ziarno"]), ""
        )
        if not protokol.obiecujace(p, w):
            raise SejfZamkniety("Sejf otwiera się tylko dla strategii z werdyktem „Obiecująca”.")

        def otworz(pr: Praca) -> str:
            pr.postep("Otwieram sejf", 0.1)
            if not protokol.sejf_byl_otwarty(p, w):
                protokol.zamroz(p, w)
            return wyniki.zapisz(protokol.sejf_raz(p, w, sciezki.wyniki() / "program" / id_), id_)

        praca.zacznij("sejf", "Sejf: ostatnie trzy lata", otworz)
        return praca.stan()

    # --- data

    @app.get("/api/dane")
    def dane() -> dict:
        m, stany = Magazyn(sciezki.dane()), {} if probny else przeglad.stan_par(sciezki.dane())
        wczoraj = int(time.time()) // 86400 * 86400
        pary = []
        for p in SPREADY:
            pok = [] if probny else m.pokrycie(p)
            braki = [] if probny else list(m.braki(p, czas.z_utc(M1_OD), wczoraj, 3650))
            pary.append(
                {
                    "para": p, "pobrane": [[_data(z.od), _data(z.do)] for z in _scal(pok)], "stan": stany.get(p),
                    "brakuje": [[_data(z.od), _data(z.do)] for z in braki], "brakuje_dni": sum(z.do - z.od for z in braki) // 86400,
                }
            )  # fmt: skip
        limit = LicznikWywolan(sciezki.dane() / "limit_eodhd.json")
        return {
            "pary": pary, "klucz": klucz.odczytaj() is not None, "wywolania": limit.zuzyte(), "limit": LIMIT_DOBOWY, "folder": str(sciezki.dane()),
        }  # fmt: skip

    @app.post("/api/klucz")
    def zapisz_klucz(z: Cialo) -> dict:
        k = str(z.get("klucz") or "").strip()
        if not re.fullmatch(r"[\w.-]{8,200}", k):
            raise ValueError("To nie wygląda na klucz EODHD. Skopiuj go jeszcze raz ze swojego konta.")
        sroda = int(time.time()) // 86400 * 86400
        sroda -= ((sroda // 86400 + 1) % 7 or 7) * 86400  # last Wednesday that has ended
        KlientEODHD(k, LicznikWywolan(sciezki.dane() / "limit_eodhd.json")).pobierz(
            "EURGBP", "M1", sroda, sroda + 86400
        )
        klucz.zapisz(k)
        return {"klucz": True}

    @app.delete("/api/klucz")
    def usun_klucz() -> dict:
        klucz.usun()
        return {"klucz": False}

    @app.post("/api/dane/pobierz")
    def pobierz(z: Cialo) -> dict:
        if probny:
            raise ValueError("Tryb próbny działa na sztucznych cenach i niczego nie pobiera.")
        pary = [p for p in SPREADY if p in set(z.get("pary") or SPREADY)]
        praca.zacznij("dane", f"Pobieranie: {', '.join(pary)}", lambda p: _pobierz(p, pary))
        return praca.stan()

    app.mount("/", StaticFiles(directory=STATYCZNE, html=True), name="strona")
    return app


@lru_cache(2)
def _probne(para: str) -> DaneM1:
    return testy.PROBNE_CENY(para)


def _scal(pok: list) -> list:  # type: ignore[type-arg]
    w: list[Any] = []
    for z in pok:
        if w and z.od <= w[-1].do:
            w[-1] = type(z)(w[-1].od, max(w[-1].do, z.do))
        else:
            w.append(z)
    return w


def _do_pobrania(tresc: str, nazwa: str, typ: str) -> Response:
    return Response(
        tresc,
        media_type=f"{typ}; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nazwa}"'},
    )


def _pobierz(praca: Praca, pary: list[str]) -> None:
    m, k = Magazyn(sciezki.dane()), _klient()
    do = int(time.time()) // 86400 * 86400
    for nazwa, interwal, od, start, ile in (
        ("świece M1", "M1", M1_OD, 0.0, 0.7),
        ("świece H1 do kontroli", "H1", H1_OD, 0.7, 0.1),
    ):

        def postep(
            i: int, n: int, para: str, *, nazwa: str = nazwa, start: float = start, ile: float = ile
        ) -> None:
            praca.postep(f"Pobieram {nazwa}: {para}, {i} z {n}", start + ile * i / n)

        praca.postep(f"Pobieram {nazwa}", start)
        m.pobierz_braki(k, pary, czas.z_utc(od), do, interwal, MAKS_DNI[interwal], postep, praca.przerwana)
        if praca.przerwana():
            raise testy.Przerwane("Przerwano.")
    praca.postep("Sprawdzam jakość i szukam luk", 0.8)
    # The comparison of three pairs needs all of them, also those that were already here.
    wszystkie = [p for p in SPREADY if m.pokrycie(p)]
    przeglad.przejrzyj(sciezki.dane(), wszystkie, do, praca.pula)
