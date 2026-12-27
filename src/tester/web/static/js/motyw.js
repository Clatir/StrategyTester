// Runs before the page is drawn, so that a chosen theme does not flash. Not a module for that reason.
(() => {
  try {
    const m = localStorage.getItem('motyw');
    if (m) document.documentElement.dataset.motyw = m;
  } catch { /* no storage: the theme comes from the program a moment later */ }
})();
