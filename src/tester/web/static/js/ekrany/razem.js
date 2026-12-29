// The compared strategies on one account, each with an equal part of the risk. The server counts, here are the words.
import { el } from '../dom.js';
import { dzienNY, kierunek, liczba, odmien, okres, r, strategii, transakcji } from '../format.js';
import { miara } from '../miary.js';
import { krzywe } from '../wykresy.js';

const NAZWANE = 3; // strategies listed by name; a longer list would hide the sentence

function nazwane(ktore, nazwy) {
  const reszta = ktore.length - NAZWANE;
  return `${ktore.slice(0, NAZWANE).map((i) => `„${nazwy[i]}”`).join(', ')}${reszta > 0 ? ` i jeszcze ${liczba(reszta)}` : ''}`;
}
/** What to do about it, when at least two strategies are left then. */
const odznacz = (ktore, nazwy, skutek) => (nazwy.length - ktore.length < 2 ? '' : ` Odznacz ${ktore.length === 1 ? 'ją' : 'je'}, a ${skutek}.`);
const zawezaja = (o, nazwy) => (o.zawezaja.length ? ` ${o.zawezaja.length === 1 ? 'Zawęża go' : 'Zawężają go'} ${nazwane(o.zawezaja, nazwy)}.${odznacz(o.zawezaja, nazwy, 'wspólny okres się wydłuży')}` : '');

const POWODY = {
  okres: (o, nazwy) => `Nie da się policzyć zestawu, bo te strategie nie mają wspólnego okresu testu.${zawezaja(o, nazwy)}`,
  krotko: (o, nazwy) => `Nie da się policzyć zestawu, bo wspólny okres testu ma ${liczba(o.tygodni)} ${odmien(o.tygodni, 'tydzień', 'tygodnie', 'tygodni')}, a potrzeba co najmniej ${liczba(o.min_tygodni)}.${zawezaja(o, nazwy)}`,
  puste: (o, nazwy) => `Nie da się policzyć zestawu, bo we wspólnym okresie testu bez żadnej transakcji ${o.puste.length === 1 ? 'jest' : 'są'} ${nazwane(o.puste, nazwy)}.${odznacz(o.puste, nazwy, 'program policzy pozostałe')}`,
};
const glebokosc = (x) => `${liczba(x, 1)}\u00a0R`; // without a sign: the sentence says that it is a fall

/** `o`: the part of the answer about the set, `nazwy`: as the screen calls the strategies. */
export function graneRazem(o, nazwy) {
  const n = nazwy.length;
  const tytul = el('h2', { id: 'razem-tytul' }, 'Gdyby grać je razem');
  if (o.powod) return el('section', { id: 'razem', 'aria-labelledby': 'razem-tytul' }, tytul, el('p', { id: 'razem-zdanie' }, POWODY[o.powod](o, nazwy)));
  const { razem, osobno, naraz, takie_same: takie } = o;
  const [zestaw, srednio] = [glebokosc(razem.obsuniecie), glebokosc(osobno.obsuniecie)];
  return el('section', { id: 'razem', 'aria-labelledby': 'razem-tytul' }, tytul,
    el('p', { id: 'razem-zdanie' }, `Na jednym koncie, każda za ${n === 2 ? 'połowę' : `1/${liczba(n)}`} ryzyka, miałyby największe obsunięcie ${zestaw}. Pojedyncza z nich za całe ryzyko miała w tym okresie średnio ${srednio}${zestaw === srednio ? ', więc granie razem nic tu nie zmniejszyło' : `, a najspokojniejsza ${glebokosc(osobno.najplytsze)}`}.`),
    el('p', { class: 'maly' }, `Liczą się tylko zamknięte transakcje, więc w trakcie strata bywała większa${naraz.ile > 1 ? ', zwłaszcza przy kilku pozycjach naraz' : ''}.`),
    el('dl', { class: 'miary bez-linii' },
      miara('Suma', r(razem.suma, 1), `${transakcji(o.n)}, ${okres(o.od, o.do)}. To średnia z sum tych strategii w tym okresie: granie razem może zmniejszyć wahania, ale zysku nie dodaje.`, 'mniejsza'),
      miara('Najgorszy tydzień', r(razem.najgorszy_tydzien, 1), `Osobno średnio ${r(osobno.najgorszy_tydzien, 1)}.`, 'mniejsza'),
      miara('Najwięcej pozycji naraz', liczba(naraz.ile), naraz.ile > 1 ? `${dzienNY(naraz.kiedy)}. Gdyby każda ryzykowała pełny 1% konta, byłoby to ${liczba(naraz.ile)}% naraz.` : 'Nigdy nie było dwóch pozycji naraz.', 'mniejsza'),
      miara('W tę samą stronę', liczba(takie.ile), takie.ile > 1 ? `${takie.para}, ${kierunek(takie.kier)}, ${dzienNY(takie.kiedy)}. ${liczba(takie.ile)} ${odmien(takie.ile, 'pozycja', 'pozycje', 'pozycji')} na jednej parze to jeden większy zakład.` : 'Nigdy nie było dwóch pozycji naraz na tej samej parze w tę samą stronę.', 'mniejsza')),
    krzywe([{ nazwa: 'Razem', krotka: 'Razem', kolor: 'var(--seria1)', t: razem.krzywa.t, r: razem.krzywa.r }], { opis: `${strategii(n)} na jednym koncie, wynik narastająco w R.` }),
    el('p', { class: 'maly cichy' }, 'Zestaw wybrany po obejrzeniu wyników wygląda lepiej, niż wypadłby w przyszłości. To opis przeszłości: nie jest nową próbą i nie zmienia werdyktu.'));
}
