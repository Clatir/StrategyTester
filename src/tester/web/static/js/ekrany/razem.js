// The compared strategies on one account, each with an equal part of the risk. The server counts, here are the words.
import { el } from '../dom.js';
import { dzienNY, kierunek, liczba, odmien, okres, r, strategii, transakcji } from '../format.js';
import { miara } from '../miary.js';
import { krzywe } from '../wykresy.js';

const POWODY = {
  okres: () => 'Te strategie nie mają wspólnego okresu testu, więc nie da się policzyć, co byłoby, gdyby grać je razem.',
  krotko: (o) => `Wspólny okres testu ma ${liczba(o.tygodni)} ${odmien(o.tygodni, 'tydzień', 'tygodnie', 'tygodni')}, a potrzeba co najmniej ${liczba(o.min_tygodni)}.`,
  puste: (o, nazwy) => `We wspólnym okresie testu nie było żadnej transakcji: ${o.puste.map((i) => `„${nazwy[i]}”`).join(', ')}.`,
};
const glebokosc = (x) => `${liczba(x, 1)}\u00a0R`; // without a sign: the sentence says that it is a fall

/** `o`: the part of the answer about the set, `nazwy`: as the screen calls the strategies. */
export function graneRazem(o, nazwy) {
  const n = nazwy.length;
  const tytul = el('h2', { id: 'razem-tytul' }, 'Gdyby grać je razem');
  if (o.powod) return el('section', { id: 'razem', 'aria-labelledby': 'razem-tytul' }, tytul, el('p', {}, POWODY[o.powod](o, nazwy)));
  const { razem, osobno, naraz, takie_same: takie } = o;
  // rounded first, so that the words never disagree with the numbers next to them
  const plycej = Math.round(razem.obsuniecie * 10) < Math.round(osobno.obsuniecie * 10);
  const pozycji = (x) => odmien(x, 'pozycja', 'pozycje', 'pozycji');
  return el('section', { id: 'razem', 'aria-labelledby': 'razem-tytul' }, tytul,
    el('p', { id: 'razem-zdanie' }, `Na jednym koncie, każda za ${n === 2 ? 'połowę' : `1/${liczba(n)}`} ryzyka, miałyby największe obsunięcie ${glebokosc(razem.obsuniecie)}. Pojedyncza z nich za całe ryzyko miała średnio ${glebokosc(osobno.obsuniecie)}${plycej ? '' : ', więc granie razem nic tu nie zmniejszyło'}.`),
    el('dl', { class: 'miary bez-linii' },
      miara('Suma', r(razem.suma, 1), `${transakcji(o.n)}, ${okres(o.od, o.do)}. To średnia z sum tych strategii: granie razem zmniejsza wahania, a zysku nie dodaje.`, 'mniejsza'),
      miara('Najgorszy tydzień', r(razem.najgorszy_tydzien, 1), `Osobno średnio ${r(osobno.najgorszy_tydzien, 1)}.`, 'mniejsza'),
      miara('Najwięcej pozycji naraz', liczba(naraz.ile), `${dzienNY(naraz.kiedy)}. Gdyby każda ryzykowała pełny 1% konta, byłoby to ${liczba(naraz.ile)}% naraz.`, 'mniejsza'),
      miara('W tę samą stronę', liczba(takie.ile), takie.ile > 1 ? `${takie.para}, ${kierunek(takie.kier)}, ${dzienNY(takie.kiedy)}. ${liczba(takie.ile)} ${pozycji(takie.ile)} na jednej parze to jeden większy zakład.` : 'Nigdy nie było dwóch pozycji naraz na tej samej parze w tę samą stronę.', 'mniejsza')),
    krzywe([{ nazwa: 'Razem', krotka: 'Razem', kolor: 'var(--seria1)', t: razem.krzywa.t, r: razem.krzywa.r }], { opis: `${strategii(n)} na jednym koncie, wynik narastająco w R.` }),
    el('p', { class: 'maly cichy' }, 'Liczą się transakcje ze wspólnego okresu testu, w dniu zamknięcia. Zestaw wybrany po obejrzeniu wyników wygląda lepiej, niż wypadłby w przyszłości. To opis przeszłości: nie jest nową próbą i nie zmienia werdyktu.'));
}
