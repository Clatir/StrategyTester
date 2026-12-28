"""Made-up answers of the central banks and the CFTC."""

import datetime as dt
import io
import zipfile

import httpx


def arkusz(wiersze: list[list], nazwa: str) -> bytes:
    """The smallest .xlsx with one sheet of numbers and texts."""

    def komorka(x):
        return (
            f"<c><v>{x}</v></c>"
            if isinstance(x, int | float)
            else f'<c t="inlineStr"><is><t>{x}</t></is></c>'
        )

    rzedy = "".join(f"<row>{''.join(komorka(x) for x in w)}</row>" for w in wiersze)
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    paczka = "http://schemas.openxmlformats.org/package/2006"
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(
            "[Content_Types].xml",
            f'<Types xmlns="{paczka}/content-types"><Default Extension="xml" ContentType="application/xml"/><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/></Types>',
        )
        z.writestr(
            "_rels/.rels",
            f'<Relationships xmlns="{paczka}/relationships"><Relationship Id="r1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        )
        z.writestr(
            "xl/workbook.xml",
            f'<workbook {ns} xmlns:r="{rel}"><sheets><sheet name="{nazwa}" sheetId="1" r:id="r1"/></sheets></workbook>',
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="{paczka}/relationships"><Relationship Id="r1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        )
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData>{rzedy}</sheetData></worksheet>")
    return b.getvalue()


def odpowiedzi(zla: str = ""):
    d = [dt.date(2020, 1, 1) + dt.timedelta(k) for k in range(150)]
    csv = "".join(f"{x},1.5\n" for x in d)
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(
            "GLC Nominal daily data_2016 to 2024.xlsx",
            arkusz([["years:", 2.0], *[[str(x), 1.5] for x in d]], "4. spot curve"),
        )
    pliki = {
        "fred": f"d,DGS2\n{csv}", "ecb": "TIME_PERIOD,OBS_VALUE\n" + csv, "snb": "".join(f"{x};2J;1.5\n" for x in d),
        "f2-data": f"Series ID,FCMYGBAG2D\n{csv}", "f02dhist": arkusz([["Mnemonic", "FCMYGBAG2D"]], "Data"), "bankofengland": b.getvalue(),
    }  # fmt: skip
    cot = [{"report_date_as_yyyy_mm_dd": f"{x}T00:00:00.000", "open_interest_all": "9", "noncomm_positions_long_all": "6", "noncomm_positions_short_all": "3"} for x in d]  # fmt: skip

    def f(z: httpx.Request) -> httpx.Response:
        adres = str(z.url)
        if zla and zla in adres:
            return httpx.Response(503)
        if "cftc" in adres:
            return httpx.Response(200, json=cot)
        return httpx.Response(200, content=next(v for k, v in pliki.items() if k in adres))

    return httpx.MockTransport(f)
