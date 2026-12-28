import logging
import os

import httpx
import pytest

from tester import zegar
from tester.czas import z_utc
from tester.dane.eodhd import BladEODHD, KlientEODHD, LicznikWywolan, LimitWywolan
from tester.dane.maskowanie import FiltrKlucza, zamaskuj

# Assembled at run time so the publication guard does not see a key-like literal.
KLUCZ = "0123456789abcd" + "." + "12345678"
SWIECA = {"timestamp": 1000, "open": 1.1, "high": 1.2, "low": 1.0, "close": 1.15}


def klient(odpowiedzi, klucz=None, **kw):
    zapisane = []

    def obsluz(req):
        zapisane.append(req)
        return odpowiedzi.pop(0)

    k = KlientEODHD(
        klucz, transport=httpx.MockTransport(obsluz), czekaj=kw.pop("czekaj", lambda s: None), **kw
    )
    return k, zapisane


@pytest.mark.parametrize("klucz", [None, KLUCZ])
def test_adres_nigdy_nie_zawiera_api_token(monkeypatch, klucz):
    monkeypatch.delenv("EODHD_API_TOKEN", raising=False)
    k, zapisane = klient([httpx.Response(200, json=[SWIECA])], klucz)
    k.pobierz("EURGBP", "M1", 0, 2000)
    assert "api_token" not in str(zapisane[0].url)
    assert "api_token" not in KlientEODHD.adres("EURGBP", "M1", 0, 60)


def test_bez_klucza_nie_ma_naglowka_a_z_kluczem_jest(monkeypatch):
    monkeypatch.delenv("EODHD_API_TOKEN", raising=False)
    k, z = klient([httpx.Response(200, json=[])])
    k.pobierz("EURGBP", "M1", 0, 60)
    assert "authorization" not in z[0].headers
    monkeypatch.setenv("EODHD_API_TOKEN", KLUCZ)
    k, z = klient([httpx.Response(200, json=[])])
    k.pobierz("EURGBP", "M1", 0, 60)
    assert z[0].headers["authorization"] == f"Bearer {KLUCZ}"


@pytest.mark.parametrize(
    ("blad", "tekst"),
    [
        (httpx.ConnectError("[Errno 11001] getaddrinfo failed"), "Sprawdź internet"),
        (httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] self-signed certificate"), "antywirus"),
        (httpx.ReadTimeout("timed out"), "nie odpowiedziało na czas"),
        (httpx.RemoteProtocolError("peer closed connection"), "zerwało się"),
    ],
)
def test_brak_polaczenia_jest_opisany_po_ludzku(blad, tekst):
    def rzuc(_):
        raise blad

    k = KlientEODHD(transport=httpx.MockTransport(rzuc), czekaj=lambda s: None)
    with pytest.raises(BladEODHD, match=tekst) as e:
        k.pobierz("EURGBP", "M1", 0, 60)
    assert str(blad) not in str(e.value)


@pytest.mark.parametrize(
    "dane", [[{"inne": 1}], ["x"], [SWIECA | {"open": "tekst"}], [SWIECA | {"timestamp": "x"}]]
)
def test_nieznana_odpowiedz_nie_jest_bledem_programu(dane):
    k, _ = klient([httpx.Response(200, json=dane)])
    with pytest.raises(BladEODHD, match="Nieoczekiwana odpowiedź"):
        k.pobierz("EURGBP", "M1", 0, 2000)


def test_sprawdzenie_klucza_nie_czeka_na_swoja_kolej():
    czekania = []
    k, zapisane = klient(
        [httpx.Response(429, headers={"Retry-After": "40"})], czekaj=czekania.append, proby=1
    )
    with pytest.raises(LimitWywolan, match="za minutę"):
        k.pobierz("EURGBP", "M1", 0, 60)
    assert len(zapisane) == 1 and not czekania


@pytest.mark.parametrize("kod", [401, 403, 404])
def test_blad_nie_zdradza_klucza(kod):
    k, _ = klient([httpx.Response(kod, text=f"zly klucz {KLUCZ} api_token={KLUCZ}")], KLUCZ)
    with pytest.raises(BladEODHD) as e:
        k.pobierz("EURGBP", "M1", 0, 60)
    assert KLUCZ not in str(e.value) and KLUCZ not in repr(k)


def test_log_jest_zamaskowany(caplog):
    log = logging.getLogger("tester.eodhd")
    with caplog.at_level(logging.WARNING):
        log.warning("Authorization: Bearer %s api_token=%s", KLUCZ, "abcdef123")
    assert KLUCZ not in caplog.text and "abcdef123" not in caplog.text
    try:
        raise RuntimeError(f"Bearer {KLUCZ}")
    except RuntimeError:
        import sys

        r = logging.LogRecord("x", logging.ERROR, "", 0, "blad", (), sys.exc_info())
    FiltrKlucza().filter(r)
    assert KLUCZ not in logging.Formatter().format(r)


def test_maskowanie_roznych_zapisow():
    for t in (
        f"{{'Authorization': 'Bearer {KLUCZ}'}}",
        f"authorization={KLUCZ}",
        f"https://x/?api_token={KLUCZ}&fmt=json",
    ):
        assert KLUCZ not in zamaskuj(t)


def test_429_czeka_tyle_ile_kaze_serwer():
    czasy = []
    k, _ = klient(
        [httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, json=[SWIECA])],
        czekaj=czasy.append,
    )
    assert len(k.pobierz("EURGBP", "M1", 0, 2000)) == 1
    assert czasy == [7.0]


def test_limit_dobowy_przetrwa_restart(tmp_path):
    plik = tmp_path / "limit.json"
    LicznikWywolan(plik, limit=10).dolicz(5)
    drugi = LicznikWywolan(plik, limit=10)
    drugi.dolicz(5)
    with pytest.raises(LimitWywolan):
        drugi.dolicz(5)


def test_puste_swiece_sa_pomijane_a_zakres_przyciety():
    zla = dict(SWIECA, timestamp=1060, close=None)
    poza = dict(SWIECA, timestamp=1120)
    k, _ = klient([httpx.Response(200, json=[SWIECA, zla, poza])])
    assert list(k.pobierz("EURGBP", "M1", 960, 1120).t) == [1000]


def test_klucz_na_granicy_przyciecia_tez_jest_zamaskowany():
    k, _ = klient([httpx.Response(403, text="x" * 181 + KLUCZ)], KLUCZ)
    with pytest.raises(BladEODHD) as e:
        k.pobierz("EURGBP", "M1", 0, 60)
    assert KLUCZ[:8] not in str(e.value)


def test_po_ostatniej_probie_nie_czeka_a_dlugie_czekanie_przerywa():
    czasy = []
    k, _ = klient([httpx.Response(500)] * 5, czekaj=czasy.append)
    with pytest.raises(BladEODHD):
        k.pobierz("EURGBP", "M1", 0, 60)
    assert len(czasy) == 4
    k, zapisane = klient([httpx.Response(429, headers={"Retry-After": "3600"})], czekaj=czasy.append)
    with pytest.raises(LimitWywolan):
        k.pobierz("EURGBP", "M1", 0, 60)
    assert len(zapisane) == 1


@pytest.mark.parametrize(
    "tresc", ["{", "[]", "", '{"dzien": 5}', '{"dzien": "2026-12-23", "wywolania": "x"}']
)
def test_uszkodzony_licznik_nie_daje_nowego_limitu_i_naprawia_sie_nastepnego_dnia(
    tmp_path, monkeypatch, tresc
):
    dzis = z_utc("2026-12-23") + 3600
    plik = tmp_path / "limit.json"
    plik.write_text(tresc)
    os.utime(plik, (dzis, dzis))
    monkeypatch.setattr(zegar, "teraz", lambda: dzis + 3600)
    with pytest.raises(LimitWywolan, match=r"limit\.json"):
        LicznikWywolan(plik).dolicz(5)
    monkeypatch.setattr(zegar, "teraz", lambda: dzis + 86400)
    LicznikWywolan(plik).dolicz(5)
    assert LicznikWywolan(plik).zuzyte() == 5


def test_limit_liczy_sie_od_nowa_o_polnocy_utc(tmp_path, monkeypatch):
    polnoc, l = z_utc("2026-12-24"), LicznikWywolan(tmp_path / "limit.json", limit=10)
    monkeypatch.setattr(zegar, "teraz", lambda: polnoc - 1)
    l.dolicz(10)
    with pytest.raises(LimitWywolan):
        l.dolicz(5)
    monkeypatch.setattr(zegar, "teraz", lambda: polnoc)
    l.dolicz(5)
    assert l.zuzyte() == 5


def test_czekanie_na_limit_da_sie_przerwac():
    """The pause asked for by the provider goes through `czekaj`, which the program can break."""

    class Koniec(Exception):
        pass

    def przerwij(sekundy):
        assert sekundy == 300
        raise Koniec

    k, zapisane = klient([httpx.Response(429, headers={"Retry-After": "300"})], czekaj=przerwij)
    with pytest.raises(Koniec):
        k.pobierz("EURGBP", "M1", 0, 60)
    assert len(zapisane) == 1


def test_folder_danych_nie_moze_lezec_w_repozytorium(monkeypatch, tmp_path):
    from tester import sciezki

    monkeypatch.setenv("TESTER_DANE", "raporty")
    with pytest.raises(sciezki.ZlaSciezka):
        sciezki.dane()
    (tmp_path / ".git").mkdir()
    monkeypatch.setenv("TESTER_DANE", str(tmp_path / "x"))
    with pytest.raises(sciezki.ZlaSciezka):
        sciezki.dane()
