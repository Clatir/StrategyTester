// All text goes in through text nodes, so names typed by the user are never read as HTML.
const SVG = 'http://www.w3.org/2000/svg';

function dodaj(wezel, dzieci) {
  for (const d of dzieci.flat(Infinity)) {
    if (d === null || d === undefined || d === false) continue;
    wezel.append(d instanceof Node ? d : document.createTextNode(String(d)));
  }
  return wezel;
}

function ustaw(wezel, atrybuty) {
  for (const [k, v] of Object.entries(atrybuty || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) wezel.addEventListener(k.slice(2), v);
    else if (k === 'value' || k === 'checked') wezel[k] = v;
    else wezel.setAttribute(k, v === true ? '' : v);
  }
  return wezel;
}

export function el(znacznik, atrybuty, ...dzieci) {
  const w = document.createElement(znacznik);
  dodaj(w, dzieci);
  // after the children: a <select> can take its value only when the options are there
  return ustaw(w, atrybuty);
}

export function svg(znacznik, atrybuty, ...dzieci) {
  return dodaj(ustaw(document.createElementNS(SVG, znacznik), atrybuty), dzieci);
}

export function wymien(wezel, ...dzieci) {
  wezel.replaceChildren();
  return dodaj(wezel, dzieci);
}

let nr = 0;
export const nowyId = (p = 'p') => `${p}-${++nr}`;

export function pole(etykieta, kontrolka, ...po) {
  if (!kontrolka.id) kontrolka.id = nowyId();
  return el('div', { class: 'pole' }, el('label', { for: kontrolka.id }, etykieta),
    po.length ? el('div', { class: 'z-jednostka' }, kontrolka, ...po) : kontrolka);
}

export function wybor(tekst, atrybuty) {
  return el('label', { class: 'wybor' }, el('input', { type: 'checkbox', ...atrybuty }), el('span', {}, tekst));
}

export const laduje = (co) => el('p', { class: 'laduje', role: 'status' }, `Wczytuję ${co}…`);

export function ogloś(tekst) {
  document.getElementById('ogloszenia').textContent = tekst;
}

/** Marks one field as wrong, with the reason under it. An empty text clears the mark. */
export function bladPola(kontrolka, tekst) {
  const id = `${kontrolka.id}-blad`;
  const miejsce = kontrolka.closest('.pole, .zmiana, .wariant, fieldset') || kontrolka.parentElement;
  // the field may be a part of a view that is not on the page yet
  let opis = miejsce?.querySelector(`[id="${CSS.escape(id)}"]`);
  const inne = (kontrolka.getAttribute('aria-describedby') || '').split(' ').filter((x) => x && x !== id);
  if (tekst) {
    if (!opis) { opis = el('p', { class: 'blad-pola', id }); miejsce.append(opis); }
    if (opis.textContent !== tekst) opis.textContent = tekst;
    kontrolka.setAttribute('aria-invalid', 'true');
    inne.push(id);
  } else {
    opis?.remove();
    kontrolka.removeAttribute('aria-invalid');
  }
  if (inne.length) kontrolka.setAttribute('aria-describedby', inne.join(' '));
  else kontrolka.removeAttribute('aria-describedby');
}

/**
 * A click handler that ignores every further click until the first one is answered, also when the answer is
 * an error. `aria-disabled` and not `disabled`: a disabled button drops the keyboard focus.
 */
export function raz(f) {
  let trwa = false;
  return async (e) => {
    if (trwa) { e?.preventDefault?.(); return; }
    trwa = true;
    const p = e?.currentTarget instanceof HTMLElement ? e.currentTarget : null;
    p?.setAttribute('aria-disabled', 'true');
    p?.setAttribute('aria-busy', 'true');
    try { await f(e); } finally {
      trwa = false;
      p?.removeAttribute('aria-disabled');
      p?.removeAttribute('aria-busy');
    }
  };
}

export function dialog({ tytul, tresc, przyciski, klasa }) {
  const id = nowyId('d');
  const d = el('dialog', { class: klasa, 'aria-labelledby': id });
  const zamknij = () => d.close();
  d.append(el('h2', { id }, tytul));
  dodaj(d, [tresc, przyciski ? el('div', { class: 'przyciski' }, przyciski(zamknij)) : null]);
  d.addEventListener('close', () => d.remove());
  document.body.append(d);
  d.showModal();
  return d;
}

export function potwierdz(tytul, tekst, tak) {
  return new Promise((gotowe) => {
    let odp = false;
    const d = dialog({
      tytul,
      tresc: el('p', {}, tekst),
      przyciski: (zamknij) => [
        el('button', { type: 'button', class: 'glowny', onclick: () => { odp = true; zamknij(); } }, tak),
        el('button', { type: 'button', autofocus: true, onclick: zamknij }, 'Anuluj'),
      ],
    });
    d.addEventListener('close', () => gotowe(odp));
  });
}

/** Scrolls a list with its own scrollbar, never the page, until the element is seen. */
export function wWidoku(lista, element) {
  if (!lista || !element) return;
  const [a, b] = [lista, element].map((x) => x.getBoundingClientRect());
  if (b.top < a.top || b.bottom > a.bottom) lista.scrollTop += b.top - a.top - a.height / 3;
}
