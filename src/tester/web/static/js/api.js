export class BladApi extends Error {
  constructor(tekst, status, dane = null) {
    super(tekst);
    this.status = status; // 0: nobody answered
    this.pole = dane?.pole ?? null;
    this.strategia = dane?.strategia ?? null; // what is in the file, when it changed since the page read it
    this.osie = dane?.osie ?? null; // only „Automat”: what can be changed, when a value chosen there is wrong
  }
}

async function zapytaj(metoda, adres, cialo, { surowe, przyZamykaniu } = {}) {
  const naglowki = {};
  if (metoda !== 'GET') naglowki['X-Tester'] = '1';
  if (cialo !== undefined) naglowki['Content-Type'] = 'application/json';
  let o;
  try {
    o = await fetch(adres, {
      method: metoda,
      headers: naglowki,
      body: cialo === undefined ? undefined : surowe ? cialo : JSON.stringify(cialo),
      keepalive: Boolean(przyZamykaniu),
    });
  } catch {
    window.dispatchEvent(new Event('brak-serwera'));
    throw new BladApi('Program nie odpowiada. Sprawdź, czy jest uruchomiony.', 0);
  }
  const dane = await o.json().catch(() => null);
  if (!o.ok) throw new BladApi(dane?.blad || `Program odpowiedział błędem ${o.status}. Szczegóły są w pliku tester.log.`, o.status, dane);
  return dane;
}

export const pobierz = (a) => zapytaj('GET', a);
export const wyslij = (a, c) => zapytaj('POST', a, c ?? {});
export const wyslijPlik = (a, tekst) => zapytaj('POST', a, tekst, { surowe: true });
export const usun = (a) => zapytaj('DELETE', a);
export const zamien = (a, c, przyZamykaniu) => zapytaj('PUT', a, c, { przyZamykaniu });
