(function () {
  if (window.pfStory) return;
  window.pfStory = true;
  let open = null;
  function sync() {
    const box = document.getElementById('pf-story');
    if (!box) return;
    const page = box.querySelector('.pf-story');
    const on = !!page && open !== null && page.dataset.key === open;
    if (on && !box.classList.contains('pf-story-show')) window.scrollTo(0, 0);
    box.classList.toggle('pf-story-show', on);
    document.querySelectorAll('.pf-main-row, .pf-example-types').forEach(
      (el) => el.classList.toggle('pf-story-hide', on));
  }
  new MutationObserver(sync).observe(document.documentElement, { childList: true, subtree: true });
  document.addEventListener('click', (e) => {
    const t = e.target.closest ? e.target : null;
    if (!t) return;
    if (t.closest('.pf-story-link')) {
      const page = document.querySelector('#pf-story .pf-story');
      open = page ? page.dataset.key : null;
      sync();
    } else if (t.closest('.pf-story-back')) {
      open = null;
      sync();
    }
  });
})();
