/* "Show me the proof" and "More": the two things a quiet answer keeps
   folded away.

   The answer card arrives with its picture showing and its proof hidden
   (farm_web.proof); this only toggles classes, and the stylesheet does the
   rest. A new answer is a new card, so it always starts closed.
   Used by the app (a <script> in the page head) and the web demo. */
(function () {
  if (window.pfProof) return;
  window.pfProof = true;

  function setProof(card, open) {
    card.classList.toggle("pf-proof-open", open);
    card.querySelector(".pf-proof-btn")?.setAttribute("aria-expanded", String(open));
  }

  // Open the folded panel that holds the detail, and bring it into view.
  function openPanel(which) {
    const panel = document.getElementById(which === "checks" ? "pf-checks" : "pf-numbers");
    if (!panel) return;
    const fold = panel.querySelector("details.pf-fold");
    if (fold) fold.open = true;
    let target = panel;
    if (which === "records") {
      panel.querySelectorAll("details.pf-where, details.pf-where details.pf-records").forEach((d) => {
        d.open = true;
        target = d;
      });
    }
    // After the panels, just shown, have their place on the page.
    requestAnimationFrame(() => target.scrollIntoView({ block: "start", behavior: "smooth" }));
  }

  function setMore(open) {
    document.querySelectorAll(".pf-main-row").forEach((el) => el.classList.toggle("pf-more-open", open));
    document.getElementById("pf-more")?.setAttribute("aria-expanded", String(open));
  }

  document.addEventListener("click", (e) => {
    const t = e.target.closest ? e.target : null;
    if (!t) return;
    const door = t.closest(".pf-proof-btn");
    if (door) {
      const card = door.closest(".pf-answer");
      if (card) setProof(card, !card.classList.contains("pf-proof-open"));
      return;
    }
    const link = t.closest(".pf-open");
    if (link) {
      const card = link.closest(".pf-answer");
      if (card) setProof(card, true);
      openPanel(link.getAttribute("data-open"));
      return;
    }
    const rest = t.closest(".pf-lead-more");
    if (rest) {
      rest.setAttribute("aria-expanded", "true");
      rest.closest(".pf-lead")?.classList.add("pf-lead-open");
      return;
    }
    if (t.closest("#pf-more")) {
      setMore(!document.querySelector(".pf-main-row.pf-more-open"));
    }
  });

  // A new answer folds "More" again.
  let last = null;
  new MutationObserver(() => {
    const card = document.querySelector("#pf-answer .pf-answer");
    if (card === last) return;
    last = card;
    setMore(false);
  }).observe(document.documentElement, { childList: true, subtree: true });
})();
