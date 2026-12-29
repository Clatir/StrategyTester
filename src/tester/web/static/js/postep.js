import { wyslij } from './api.js';
import { el, wymien } from './dom.js';
import { liczba, czas, zostalo } from './format.js';

export const ileProcent = (p) => Math.floor((p.udzial || 0) * 100);

/** How far the job is, in words. */
export const opisPostepu = (p) => [`${liczba(ileProcent(p))}%`, p.zostalo_s === null || p.zostalo_s === undefined ? `trwa ${czas(p.sekundy)}` : zostalo(p.zostalo_s)].join(' · ');

/**
 * A running job. Built once and then only updated: rebuilding it every second would take the focus away
 * from the button and make a screen reader start over.
 */
export function panelPostepu({ id, krotki }) {
  const pasek = el('progress', { max: 100, value: 0, 'aria-label': 'Postęp pracy' });
  const etap = el('span', { class: 'etap' });
  const blad = el('span', { class: 'blad', role: 'alert' });
  let od = null;
  let slowa = ['Przerwij', 'Przerywam…'];
  const przerwij = el('button', {
    type: 'button', class: krotki ? 'maly' : null, id,
    onclick: async () => {
      if (przerwij.getAttribute('aria-disabled')) return;
      blad.textContent = '';
      przerwij.setAttribute('aria-disabled', 'true');
      przerwij.textContent = slowa[1];
      try { await wyslij('/api/praca/przerwij'); } catch (e) { blad.textContent = e.message; gotowy(); }
    },
  }, slowa[0]);
  function gotowy() {
    przerwij.removeAttribute('aria-disabled');
    przerwij.textContent = slowa[0];
  }
  const bezPrzerwy = el('span', { class: 'maly cichy' }, 'Tego kroku nie da się przerwać.');
  const wezel = el('div', { class: krotki ? 'postep krotki' : 'postep' }, pasek, etap, przerwij, krotki ? null : bezPrzerwy, blad);
  return {
    wezel,
    pokaz(p, bezGuzika = false) {
      if (p.od !== od) {
        od = p.od;
        // A stopped search keeps what it has counted and can go on, any other work is lost.
        slowa = p.rodzaj === 'szukanie' ? ['Wstrzymaj', 'Wstrzymuję…'] : ['Przerwij', 'Przerywam…'];
        gotowy();
        blad.textContent = '';
      }
      pasek.value = ileProcent(p);
      const t = krotki ? opisPostepu(p) : `${p.etap} · ${opisPostepu(p)}`;
      if (etap.textContent !== t) etap.textContent = t;
      const mozna = p.mozna_przerwac !== false;
      przerwij.hidden = !mozna || bezGuzika;
      bezPrzerwy.hidden = mozna;
      wezel.title = krotki ? `${p.opis}. ${p.etap}` : '';
    },
  };
}

/** Puts the panel in place only when it is not there yet. */
export function wstawPanel(miejsce, panel, ...przed) {
  if (panel.wezel.parentElement !== miejsce) wymien(miejsce, ...przed, panel.wezel);
}
