"""HTTP interface of the local program. Only this computer may talk to it."""

from __future__ import annotations

import json
import logging
import mimetypes
import threading
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import quote

from fastapi import Body, FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from .. import __version__, klucz, protokol, sciezki
from ..badanie import MAKS_WARIANTOW, Badana, Ustawienia
from ..bledy import BladUzytkownika
from ..dane.magazyn import Magazyn
from ..dane.maskowanie import zamaskuj
from ..klocki import REJESTR
from ..obok import z_obok
from ..przebieg import Zakres
from ..sejf import SejfZamkniety
from ..silnik import Koszty
from ..silnik.koszty import SPREADY
from ..strategia import INTERWALY_KLOCKOW, ZlaStrategia, opisz, po_polsku, wczytaj
from ..wersja import wersja_kodu, wersja_metody
from . import (
    bledy,
    dane,
    konto,
    nowosci,
    pamiec,
    podobienstwo,
    strategie,
    system,
    szukanie_api,
    testy,
    wykres,
    wyniki,
)
from .aktualizacja import Aktualizacja
from .praca import Praca, Zajete

log = logging.getLogger(__name__)
STATYCZNE = Path(__file__).parent / "static"
FOLDERY = {
    "dane": sciezki.dane, "wyniki": sciezki.wyniki, "strategie": sciezki.strategie, "dziennik": sciezki.dane,
}  # fmt: skip
BLEDY_NA_MINUTE = 20

Cialo = Annotated[dict, Body()]


def _typy_plikow() -> None:
    # Windows takes these from the registry, where another program may have changed them. With a wrong
    # type the browser refuses the scripts and the page stays empty.
    for koncowka, typ in ((".js", "text/javascript"), (".css", "text/css"), (".svg", "image/svg+xml")):
        mimetypes.add_type(typ, koncowka)


def _blad(e: BaseException, status: int | None = None) -> JSONResponse:
    if status is None:
        status = 404 if isinstance(e, wyniki.NieMaWyniku) else 409 if isinstance(e, Zajete) else 422
    return JSONResponse({"blad": bledy.po_ludzku(e), "pole": getattr(e, "pole", None)}, status)


def _powod_bez_sejfu(w: dict) -> str | None:
    if "badane" not in w or w.get("z_pliku"):
        return "Ten wynik jest z pliku. Sejf otwiera się tylko dla testu policzonego w tym programie."
    if "sejf" in w:
        return "Dla tego wyniku sejf był już otwarty, a jego liczby są w tym wyniku."
    # After an opening that was interrupted the same result has to be finished with what is there.
    if w["metoda"] != wersja_metody() and not protokol.sejf_byl_otwarty(_protokol(w), w):
        return "Ten wynik policzyła inna wersja programu. Uruchom test jeszcze raz, żeby otworzyć sejf."
    return None


def _protokol(w: dict) -> protokol.Protokol:
    """The rules of a test ordered in the program, in the form of the study."""
    badane = tuple(Badana(b["nazwa"], tuple(b["warianty"]), tuple(b["opisy"])) for b in w["badane"])
    zakres, k = Zakres(tuple(w["zakres"]["pary"]), w["zakres"]["od"], w["zakres"]["do"]), w["koszty"]
    koszty = Koszty(k["spread"], k["poslizg"], k["swap"], k["mnoznik_1700"], k["wykres"])
    return protokol.Protokol(
        badane, Ustawienia(zakres, ((zakres.od, zakres.do),), koszty, ziarno=w["ziarno"]), ""
    )


def utworz(
    *,
    probny: bool = False,
    praca: Praca | None = None,
    zamknij: Callable[[], None] | None = None,
    aktualizacja: Aktualizacja | None = None,
) -> FastAPI:
    _typy_plikow()
    app = FastAPI(
        title="Tester strategii", version=__version__, docs_url=None, redoc_url=None, openapi_url=None
    )
    praca = praca or Praca()
    nowa = aktualizacja or Aktualizacja(probny=probny)
    app.state.praca, app.state.ostatnie = praca, time.monotonic()

    @app.middleware("http")
    async def tylko_ten_komputer(z: Request, dalej):  # type: ignore[no-untyped-def]
        # A page from the internet can send requests here too. It cannot fake the host name it was
        # loaded from, and it cannot add this header without a permission that is never given.
        host = (z.headers.get("host") or "").rsplit(":", 1)[0]
        if host not in ("127.0.0.1", "localhost"):
            return JSONResponse({"blad": "Program działa tylko na tym komputerze.", "pole": None}, 403)
        if z.method != "GET" and z.headers.get("x-tester") != "1":
            return JSONResponse({"blad": "Odrzucono zapytanie spoza programu.", "pole": None}, 403)
        app.state.ostatnie = time.monotonic()
        o = await dalej(z)
        o.headers["Cache-Control"] = "no-store"
        o.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        # In a hidden frame of another page one click of the user would start a test here.
        o.headers["X-Frame-Options"] = "DENY"
        o.headers["X-Content-Type-Options"] = "nosniff"
        return o

    @app.exception_handler(Exception)
    async def blad_programu(_: Request, e: Exception) -> JSONResponse:
        log.error("Błąd programu", exc_info=e)
        return _blad(e, 500)

    async def zrozumialy(_: Request, e: Exception) -> JSONResponse:
        return _blad(e)

    for typ in bledy.ZROZUMIALE:
        app.add_exception_handler(typ, zrozumialy)

    @app.exception_handler(HTTPException)
    async def zly_adres(_: Request, e: HTTPException) -> JSONResponse:
        tekst = (
            "Nie ma takiego adresu w programie."
            if e.status_code in (404, 405)
            else "Program nie przyjął zapytania."
        )
        return JSONResponse({"blad": f"{tekst} Odśwież stronę.", "pole": None}, e.status_code)

    @app.exception_handler(RequestValidationError)
    async def zle_zapytanie(_: Request, e: RequestValidationError) -> JSONResponse:
        log.warning("Złe zapytanie: %s", [(x["loc"], x["type"]) for x in e.errors()])
        return JSONResponse(
            {"blad": "Program nie zrozumiał zapytania strony. Odśwież stronę.", "pole": None}, 422
        )

    # --- program

    @app.get("/api/stan")
    def stan() -> dict:
        try:
            licznik = testy.proby(probny)
        except (*bledy.ZROZUMIALE, OSError) as e:
            # The screens, the second start and the installer still have to know the mode and the running work.
            licznik = {"proby": None, "przebiegi": None, "blad_licznika": bledy.po_ludzku(e)}
        return {
            "wersja": __version__, "kod": wersja_kodu(), "metoda": wersja_metody(), "probny": probny,
            "praca": praca.stan(), **licznik, "aktualizacja": nowa.stan(),
        }  # fmt: skip

    @app.post("/api/praca/przerwij")
    def przerwij() -> dict:
        praca.przerwij()
        return praca.stan()

    @app.post("/api/zamknij")
    def koniec(z: Annotated[dict | None, Body()] = None) -> dict:
        """`gdy_bezczynny`: asked by another copy or the installer, which must not break a running test."""
        if (z or {}).get("gdy_bezczynny") and praca.stan()["stan"] == "trwa":
            raise Zajete(f"Trwa: {praca.stan()['opis']}. Poczekaj na koniec albo przerwij to w programie.")
        instaluje = None
        if zamknij:
            # The one who asks politely is another copy or an installer: a second installer would get in its way.
            if not (z or {}).get("gdy_bezczynny"):
                instaluje = nowa.zlec(uruchom=False)
            zamknij()
        return {"zamykam": bool(zamknij), "instaluje": instaluje}

    @app.post("/api/aktualizacja/sprawdz")
    def sprawdz_aktualizacje() -> dict:
        nowa.sprawdz_w_tle()
        return nowa.stan()

    @app.post("/api/aktualizacja/zainstaluj")
    def zainstaluj() -> dict:
        if praca.stan()["stan"] == "trwa":
            raise Zajete(f"Trwa: {praca.stan()['opis']}. Nowa wersja poczeka na koniec.")
        nowa.zlec(uruchom=True)
        if zamknij:
            zamknij()
        return {"zamykam": bool(zamknij)}

    @app.get("/api/nowosci")
    def co_nowego() -> dict:
        return nowosci.nowosci()

    @app.get("/api/ustawienia")
    def ustawienia() -> dict:
        return pamiec.ustawienia(probny)

    @app.put("/api/ustawienia")
    def zmien_ustawienia(z: Cialo) -> dict:
        return pamiec.zmien(probny, z)

    zgloszenia: deque[float] = deque(maxlen=BLEDY_NA_MINUTE)
    zamek_zgloszen = threading.Lock()

    @app.post("/api/blad-strony")
    def blad_strony(z: Cialo) -> dict:
        with zamek_zgloszen:
            teraz = time.monotonic()
            if len(zgloszenia) == BLEDY_NA_MINUTE and teraz - zgloszenia[0] < 60:
                return {"zapisany": False}
            zgloszenia.append(teraz)
        try:
            tajny = klucz.odczytaj()
        except (BladUzytkownika, OSError):
            tajny = None
        gdzie, tekst = (zamaskuj(str(z.get(k) or ""), tajny) for k in ("gdzie", "tekst"))
        log.error("Błąd strony, ekran %r: %r", gdzie[:200], tekst[:4000])
        return {"zapisany": True}

    @app.post("/api/otworz-folder")
    def otworz_folder(z: Cialo) -> dict:
        co = z.get("co")
        if co not in FOLDERY:
            raise dane.ZleDane("Nie ma takiego folderu w programie.")
        f = FOLDERY[co]()
        f.mkdir(parents=True, exist_ok=True)
        system.otworz(f, zaznacz=f / "tester.log" if co == "dziennik" else None)
        return {"sciezka": str(f)}

    # --- strategies

    @app.get("/api/klocki")
    def klocki() -> dict:
        return {
            "interwaly": list(INTERWALY_KLOCKOW),
            # The strategy itself is counted among its variants.
            "limity": {"warianty": MAKS_WARIANTOW - 1, "strategie": testy.MAKS_STRATEGII},
            "klocki": [
                {
                    "id": k.id, "nurt": k.nurt, "nazwa": k.nazwa, "role": list(k.role),
                    "opis": po_polsku(k.opis(k.ustawienia())),
                    "parametry": [
                        {
                            "klucz": p.klucz, "nazwa": p.nazwa, "domyslna": p.domyslna, "min": p.min, "maks": p.maks,
                            "krok": p.krok, "opcje": [list(o) for o in p.opcje], "jednostka": p.jednostka,
                            "opis": p.podpowiedz or None,
                        }
                        for p in k.parametry
                    ],
                }
                for k in REJESTR.values()
            ],
        }  # fmt: skip

    def _moje_wyniki() -> tuple[list[dict], list[dict]]:
        dobre, zle = wyniki.przejrzyj()
        return [x for x in dobre if (x["dane"] == testy.PROBNE) == probny], zle

    def _ostatnie() -> dict[str, dict]:
        w: dict[str, dict] = {}
        for x in _moje_wyniki()[0]:
            for nr, s in enumerate(x["strategie"]):
                w.setdefault(
                    s["skrot"], {"wynik": x["id"], "nr": nr, "kiedy": x["kiedy"], "werdykt": s["werdykt"]}
                )
        return w

    @app.get("/api/strategie")
    def lista_strategii() -> list[dict]:
        return strategie.lista(_ostatnie())[0]

    @app.get("/api/strategie/nieczytelne")
    def nieczytelne_strategie() -> list[dict]:
        return strategie.lista({})[1]

    @app.post("/api/opis")
    def opis(d: Annotated[Any, Body()] = None) -> dict:  # a file of the user may hold anything
        try:
            pelna, b = strategie.pelna(d)
        except ZlaStrategia as e:
            return {"blad": str(e), "pole": getattr(e, "pole", None)}
        return {"opis": opisz(wczytaj(pelna)), "warianty": list(b.opisy), "uwagi": strategie.uwagi(b)}

    @app.post("/api/strategie", response_model=None)
    def zapisz_strategie(z: Cialo) -> dict | JSONResponse:
        id_ = z.get("id") or None
        try:
            id_ = strategie.zapisz(z.get("definicja") or {}, id_, z.get("slad") or None)
        except strategie.ZmienionaObok as e:
            return JSONResponse(
                {"blad": str(e), "pole": None, "strategia": strategie.jedna(str(id_), _ostatnie())}, 409
            )
        return {"id": id_, "slad": strategie.jedna(id_, {})["slad"]}

    @app.post("/api/strategie/przywroc-gotowe")
    def przywroc_gotowe() -> dict:
        return {"przywrocone": strategie.przywroc_gotowe()}

    @app.delete("/api/strategie/{id_}")
    def usun_strategie(id_: str) -> dict:
        strategie.usun(id_)
        return {"id": id_}

    @app.post("/api/strategie/{id_}/cofnij-usuniecie")
    def cofnij_usuniecie(id_: str) -> dict:
        return strategie.jedna(strategie.cofnij_usuniecie(id_), _ostatnie())

    @app.post("/api/strategie/{id_}/oryginal")
    def oryginal(id_: str) -> dict:
        return strategie.jedna(strategie.oryginal(id_), _ostatnie())

    @app.post("/api/strategie/{id_}/poprzednia")
    def poprzednia(id_: str) -> dict:
        return strategie.jedna(strategie.poprzednia(id_), _ostatnie())

    @app.get("/api/strategie/{id_}/plik")
    def plik_strategii(id_: str) -> Response:
        return _do_pobrania(*strategie.tekst(id_), "application/json")

    # --- tests

    @app.get("/api/test")
    def test() -> dict:
        m, k = Magazyn(sciezki.dane()), Koszty()
        return {
            "pary": [{"para": p, "sa_dane": probny or bool(m.pokrycie(p))} for p in SPREADY],
            "zakres": testy.zakres_mozliwy(probny),
            "koszty": {"spread": k.spread, "poslizg": k.poslizg, "swap": k.swap}, "lata_nauki": testy.LATA_NAUKI,
        }  # fmt: skip

    @app.post("/api/test/podglad")
    def podglad(z: Cialo) -> dict:
        return testy.podglad(z, probny=probny, procesy=praca.procesy)

    @app.post("/api/test")
    def zacznij_test(z: Cialo) -> dict:
        zlecony = testy.przygotuj(z, probny=probny)
        opis = ", ".join(b.nazwa for b in zlecony.badane)
        praca.zacznij("test", f"Test: {opis}", lambda p: testy.wykonaj_i_zmierz(zlecony, p, probny=probny))
        return praca.stan()

    # --- results

    @app.get("/api/wyniki")
    def lista_wynikow() -> dict:
        dobre, zle = _moje_wyniki()
        return {"wyniki": dobre, "nieczytelne": zle}

    @app.post("/api/wyniki/plik")
    async def wynik_z_pliku(z: Request) -> dict:
        tresc = await z.body()  # reading a large file takes seconds, and the other screens must not wait
        return {"id": await run_in_threadpool(wyniki.dodaj_z_pliku, tresc, probny=probny)}

    @app.get("/api/wyniki/{id_}")
    def wynik(id_: str) -> dict:
        w = wyniki.wczytaj(id_)
        powod = _powod_bez_sejfu(w)
        return {
            **{k: v for k, v in w.items() if k not in ("strategie", "badane")}, "id": id_,
            "sejf_mozliwy": powod is None, "bez_sejfu": powod,
            "strategie": [
                {k: v for k, v in s.items() if k != "transakcje"} | {"bez_wejsc": strategie.wynik_bez_wejsc(s)}
                for s in w["strategie"]
            ],
        }  # fmt: skip

    @app.post("/api/wyniki/{id_}/ukryj")
    def ukryj(id_: str, z: Cialo) -> dict:
        ukryty = bool(z.get("ukryty", True))
        wyniki.ukryj(id_, ukryty)
        return {"id": id_, "ukryty": ukryty}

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
        nazwa = f"{strategie.id_z_nazwy(s['nazwa'])}-transakcje.csv"
        return _do_pobrania(protokol.csv(s["transakcje"]), nazwa, "text/csv")

    @app.get("/api/wyniki/{id_}/{nr}/strategia.json")
    def strategia_wyniku(id_: str, nr: int) -> Response:
        s = _strategia(id_, nr)
        tresc = json.dumps(strategie.z_wyniku(s), ensure_ascii=False, indent=2)
        return _do_pobrania(tresc, f"{strategie.id_z_nazwy(s['nazwa'])}.json", "application/json")

    @app.get("/api/wyniki/{id_}/plik")
    def plik_wyniku(id_: str) -> Response:
        tresc = json.dumps(wyniki.wczytaj(id_), ensure_ascii=False)
        return _do_pobrania(tresc, f"wynik-{id_}.json", "application/json")

    @app.get("/api/wyniki/{id_}/{nr}/transakcje/{i}/wykres")
    def wykres_transakcji(
        id_: str, nr: int, i: int, interwal: str = "", przed: int | None = None, po: int | None = None
    ) -> dict:
        s = _strategia(id_, nr)
        if not 0 <= i < len(s["transakcje"]):
            raise wyniki.NieMaWyniku("Nie ma takiej transakcji.")
        w = wyniki.wczytaj(id_)
        return wykres.wykres(w, s, s["transakcje"][i], interwal, przed, po, probny=probny)

    @app.post("/api/wyniki/{id_}/{nr}/konto")
    def symulator_konta(id_: str, nr: int, z: Cialo) -> dict:
        s = _strategia(id_, nr)
        return konto.symuluj(wyniki.wczytaj(id_), s, konto.zasady(z))

    @app.post("/api/wyniki/podobienstwo")
    def podobienstwo_strategii(z: Cialo) -> dict:
        return podobienstwo.porownaj(
            [
                podobienstwo.z_wyniku(wyniki.wczytaj(id_), _strategia(id_, nr))
                for id_, nr in podobienstwo.wybrane(z)
            ]
        )

    @app.post("/api/wyniki/{id_}/sejf")
    def sejf(id_: str) -> dict:
        w = wyniki.wczytaj(id_)
        if probny or w["dane"] != protokol.DANE:
            raise SejfZamkniety("W trybie próbnym nie ma sejfu.")
        if powod := _powod_bez_sejfu(w):
            raise SejfZamkniety(powod)
        p = _protokol(w)
        if not protokol.obiecujace(p, w):
            raise SejfZamkniety("Sejf otwiera się tylko dla strategii z werdyktem „Obiecująca”.")

        otwarty = protokol.sejf_byl_otwarty(p, w)

        def otworz(pr: Praca) -> str:
            if not otwarty:
                pr.postep("Sprawdzam, czy ceny są te same co w teście", 0.05)
                z = p.ustawienia.zakres
                zr = z_obok(testy.zrodlo(z.od, z.do, probny=False), (d for b in p.badane for d in b.warianty))
                protokol.pilnuj_swiec(z, w, zr)
                protokol.zamroz(p, w)
            pr.postep("Otwieram sejf", 0.1)
            folder = sciezki.wyniki() / "czesciowe" / f"sejf-{id_}"
            return wyniki.zapisz(protokol.sejf_raz(p, w, folder), id_)

        # An interrupted opening would still use up the only one there is.
        praca.zacznij("sejf", "Sejf: ostatnie trzy lata", otworz, mozna_przerwac=False)
        return praca.stan()

    # --- data

    @app.get("/api/dane")
    def ekran_danych() -> dict:
        return dane.ekran(probny)

    @app.post("/api/klucz")
    def zapisz_klucz(z: Cialo) -> dict:
        dane.sprawdz_i_zapisz_klucz(z.get("klucz"))
        return {"klucz": True}

    @app.delete("/api/klucz")
    def usun_klucz() -> dict:
        klucz.usun()
        return {"klucz": False}

    @app.post("/api/dane/pobierz")
    def pobierz(z: Cialo) -> dict:
        if probny:
            raise dane.ZleDane("Tryb próbny działa na sztucznych cenach i niczego nie pobiera.")
        pary = dane.pary_do_pobrania(z.get("pary"))
        praca.zacznij("dane", f"Pobieranie: {', '.join(pary)}", lambda p: dane.pobierz(p, pary))
        return praca.stan()

    @app.post("/api/dane/pobierz-makro")
    def pobierz_makro() -> dict:
        if probny:
            raise dane.ZleDane("Tryb próbny działa na sztucznych danych i niczego nie pobiera.")
        praca.zacznij("dane", "Pobieranie stóp procentowych i raportów COT", dane.pobierz_makro)
        return praca.stan()

    szukanie_api.dolacz(app, praca, probny=probny)
    app.mount("/", StaticFiles(directory=STATYCZNE, html=True), name="strona")
    return app


def _do_pobrania(tresc: str, nazwa: str, typ: str) -> Response:
    # Headers hold only plain letters, and a strategy file may have any name.
    return Response(
        tresc,
        media_type=f"{typ}; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(nazwa)}"},
    )
