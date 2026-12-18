(function () {
  if (window.pfCompare) return;
  window.pfCompare = true;
  // Classes go on the pieces themselves, not on <body>: Gradio scopes the
  // app's stylesheet to its own container, so a body selector never matches.
  function sync() {
    const box = document.getElementById('pf-compare');
    if (!box) return;
    const on = !!box.querySelector('.pf-compare') && !document.body.dataset.pfBack;
    if (on && !box.classList.contains('pf-cmp-show')) window.scrollTo(0, 0);
    box.classList.toggle('pf-cmp-show', on);
    document.querySelectorAll('.pf-main-row, .pf-example-types').forEach(
      (el) => el.classList.toggle('pf-cmp-hide', on));
  }
  new MutationObserver(() => {
    if (!document.querySelector('#pf-compare .pf-compare')) delete document.body.dataset.pfBack;
    sync();
  }).observe(document.documentElement, { childList: true, subtree: true });
  function resetLink() {
    // Only a link still saying "Asking...": changing its text is itself a
    // change the observers below see, so an unconditional reset would loop.
    document.querySelectorAll('.pf-compare-link[data-label]').forEach((l) => {
      l.disabled = false;
      l.textContent = l.dataset.label;
      delete l.dataset.label;
    });
  }
  new MutationObserver(() => {
    if (document.querySelector('#pf-compare .pf-compare')) resetLink();
  }).observe(document.documentElement, { childList: true, subtree: true });
  document.addEventListener('click', (e) => {
    const t = e.target.closest ? e.target : null;
    if (!t) return;
    const link = t.closest('.pf-compare-link');
    if (link) {
      delete document.body.dataset.pfBack;
      // A comparison on the page always belongs to this answer (a new
      // question clears it), so showing it again asks Gemma nothing.
      if (document.querySelector('#pf-compare .pf-compare')) { sync(); return; }
      link.dataset.label = link.textContent;
      link.textContent = 'Asking Gemma without your records\u2026';
      link.disabled = true;
      document.getElementById('pf-compare-go')?.click();
    } else if (t.closest('.pf-compare-back')) {
      document.body.dataset.pfBack = '1';
      sync();
      resetLink();
    }
  });
})();
