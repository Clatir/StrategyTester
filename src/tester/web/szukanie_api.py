"""Addresses of the screen „Automat”. None of them leads to the vault: that is only for a single result."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Body, FastAPI, Request
from fastapi.responses import JSONResponse, Response

from . import strategie, szukania
from .bledy import po_ludzku
from .praca import Praca, Zajete

Cialo = Annotated[dict, Body()]


def dolacz(app: FastAPI, praca: Praca, *, probny: bool) -> szukania.Kolejka:
    from .api import _do_pobrania  # that module imports this one

    kolejka = app.state.kolejka = szukania.Kolejka(praca, probny=probny)

    @asynccontextmanager
    async def zycie(_: FastAPI) -> AsyncIterator[None]:
        kolejka.ruszaj()  # what the last run of the program did not finish
        yield
        kolejka.zakoncz()

    app.router.lifespan_context = zycie

    @app.exception_handler(Zajete)
    async def zajety(_: Request, e: Exception) -> JSONResponse:
        s = praca.stan()
        tekst = po_ludzku(e)
        if s["stan"] == "trwa" and s["rodzaj"] == "szukanie":
            tekst = (
                f"Trwa: {s['opis']}. Kliknij „Wstrzymaj” na pasku u góry i spróbuj jeszcze raz. "
                "Gotowe części zostaną, a „Wznów” ruszy od nich."
            )
        return JSONResponse({"blad": tekst, "pole": None}, 409)

    @app.exception_handler(szukania.ZleWartosci)
    async def zle_wartosci(_: Request, e: szukania.ZleWartosci) -> JSONResponse:
        return JSONResponse({"blad": po_ludzku(e), "pole": e.pole, "osie": e.osie}, 422)

    @app.get("/api/szukanie")
    def ekran() -> dict:
        return kolejka.ekran()

    @app.post("/api/szukanie/podglad")
    def podglad_szukania(z: Cialo) -> dict:
        return kolejka.podglad(z)

    @app.post("/api/szukanie")
    def dodaj(z: Cialo) -> dict:
        return {"id": kolejka.dodaj(z)}

    @app.post("/api/szukanie/szablony")
    def dodaj_szablon(z: Cialo) -> dict:
        return {"id": szukania.dodaj_szablon(z.get("nazwa"), z.get("zlecenie"), probny=probny)}

    @app.delete("/api/szukanie/szablony/{id_}")
    def usun_szablon(id_: str) -> dict:
        szukania.usun_szablon(id_)
        return {"id": id_}

    @app.post("/api/szukanie/{id_}/wstrzymaj")
    def wstrzymaj(id_: str) -> dict:
        kolejka.wstrzymaj(id_)
        return {"ok": True}

    @app.post("/api/szukanie/{id_}/wznow")
    def wznow(id_: str) -> dict:
        kolejka.wznow(id_)
        return {"ok": True}

    @app.post("/api/szukanie/{id_}/ukryj")
    def ukryj_szukanie(id_: str, z: Annotated[dict | None, Body()] = None) -> dict:
        kolejka.ukryj(id_, bool((z or {}).get("ukryty", True)))
        return {"ok": True}

    @app.delete("/api/szukanie/{id_}")
    def usun_szukanie(id_: str) -> dict:
        kolejka.usun(id_)
        return {"ok": True}

    @app.get("/api/szukanie/{id_}")
    def szukanie(id_: str) -> dict:
        pozycja = kolejka.pozycja(id_)
        return kolejka.wynik(id_) if pozycja["stan"] == "gotowe" else {"pozycja": pozycja}

    @app.get("/api/szukanie/{id_}/konfiguracje.csv")
    def konfiguracje_csv(id_: str) -> Response:
        w = kolejka.wynik(id_)
        nazwa = f"{strategie.id_z_nazwy(w['nazwa'])}-konfiguracje.csv"
        return _do_pobrania(szukania.jako_csv(w), nazwa, "text/csv")

    @app.post("/api/szukanie/{id_}/zapisz-strategie")
    def zapisz_finaliste(id_: str, z: Cialo) -> dict:
        return {"id": szukania.zapisz_strategie(kolejka.wynik(id_), z.get("nr"))}

    return kolejka
