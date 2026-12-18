/* "Watch it get checked": when an answer arrives, play the checking it went
   through, in about six seconds.

   1. Each number in the green answer lights up, and a dotted line runs to
      where it came from: the field on the map, the year on the season strip,
      or the "From your records" chips.
   2. The green answer gets its stamp.
   3. The AI's sentence arrives and its nine checks tick, one by one.
   4. A sentence that failed a check is pulled out of the answer; one that
      passed keeps its stamp.

   The card's HTML is already the finished answer (farm_web.checking); this
   only hides it and reveals it in order. A click or a key skips to the end,
   "Watch it check again" replays it, and with reduced motion on it doesn't
   play at all. Hovering a number afterwards draws its line again.
   Used by the app (a <script> in the page head) and the web demo. */
(function () {
  if (window.pfChecking) return;
  const STEP = 400, DOT = 150, NS = "http://www.w3.org/2000/svg";
  const played = new WeakSet();
  const MONEY_KINDS = ["cost_ledger", "scale_tickets", "unit_prices"];
  let run = null; // the animation playing now: {card, timers, finish}

  function wires() {
    let svg = document.getElementById("pf-wires");
    if (!svg) {
      svg = document.createElementNS(NS, "svg");
      svg.id = "pf-wires";
      svg.setAttribute("aria-hidden", "true");
      svg.innerHTML =
        '<defs><marker id="pf-wire-head" viewBox="0 0 10 10" refX="8" refY="5" ' +
        'markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0L10,5L0,10z"/><\/marker><\/defs>';
      document.body.appendChild(svg);
    }
    return svg;
  }

  function clearWires() {
    const svg = document.getElementById("pf-wires");
    if (svg) svg.querySelectorAll("path.pf-wire").forEach((p) => p.remove());
    document.querySelectorAll(".pf-trace-lit").forEach((e) => e.classList.remove("pf-trace-lit"));
  }

  // Where a traced number points to, as elements on the page.
  function targets(card, to) {
    if (!to) return [];
    if (to.startsWith("field:")) {
      const name = to.slice(6);
      return [...document.querySelectorAll("#pf-map .pf-map-field")].filter(
        (g) => g.getAttribute("data-field") === name);
    }
    if (to.startsWith("season:")) {
      return [...card.querySelectorAll(".pf-season")].filter(
        (b) => b.getAttribute("data-season") === to.slice(7));
    }
    if (to === "seasons") return [...card.querySelectorAll(".pf-season")];
    const chips = [...card.querySelectorAll(".pf-chip-rec")];
    if (to === "money") {
      // Money is worked out from what was spent and what was sold.
      const money = chips.filter((c) => MONEY_KINDS.includes(c.getAttribute("data-kind")));
      if (money.length) return money;
    }
    return chips;
  }

  function wire(from, to) {
    const a = from.getBoundingClientRect(), b = to.getBoundingClientRect();
    if (!a.width || !b.width) return;
    let d;
    if (b.right < a.left) { // to the left: the map
      const x1 = a.left, y1 = a.top + a.height / 2, x2 = b.right + 2, y2 = b.top + b.height / 2;
      d = `M${x1},${y1} C${x1 - 90},${y1} ${x2 + 90},${y2} ${x2},${y2}`;
    } else {
      const down = b.top > a.bottom;
      const x1 = a.left + a.width / 2, y1 = down ? a.bottom : a.top;
      const x2 = b.left + b.width / 2, y2 = down ? b.top - 2 : b.bottom + 2;
      const my = (y1 + y2) / 2;
      d = `M${x1},${y1} C${x1},${my} ${x2},${my} ${x2},${y2}`;
    }
    const p = document.createElementNS(NS, "path");
    p.setAttribute("class", "pf-wire");
    p.setAttribute("d", d);
    p.setAttribute("marker-end", "url(#pf-wire-head)");
    wires().appendChild(p);
  }

  function light(card, span) {
    span.classList.add("pf-trace-lit");
    const all = targets(card, span.getAttribute("data-to"));
    all.forEach((t) => t.classList.add("pf-trace-lit"));
    // One line per target, but a strip of ten years gets one line, to its middle.
    const lines = span.getAttribute("data-to") === "seasons" ? [all[Math.floor(all.length / 2)]] : all;
    lines.filter(Boolean).forEach((t) => wire(span, t));
  }

  function finish() {
    if (!run) return;
    run.timers.forEach(clearTimeout);
    clearWires();
    const card = run.card;
    card.classList.remove("pf-playing", "pf-ai-in", "pf-pulling");
    card.querySelectorAll(".pf-on").forEach((e) => e.classList.remove("pf-on"));
    run = null;
  }

  function play(card) {
    finish();
    const timers = [];
    run = { card, timers };
    card.classList.add("pf-playing");
    let t = 250;
    const at = (ms, fn) => timers.push(setTimeout(fn, ms));

    // 1. The green answer's numbers, one target each (repeats skipped).
    const seen = new Set();
    const lead = [...card.querySelectorAll(".pf-line-verified .pf-trace")].filter((s) => {
      const to = s.getAttribute("data-to");
      if (seen.has(to)) return false;
      seen.add(to);
      return true;
    }).slice(0, 5);
    lead.forEach((span) => {
      at(t, () => { clearWires(); light(card, span); });
      t += STEP + 150;
    });
    // 2. Its stamp.
    at(t, () => {
      clearWires();
      card.querySelector(".pf-line-verified .pf-stamp")?.classList.add("pf-on");
      card.querySelectorAll(".pf-line-verified .pf-trace").forEach((s) => s.classList.add("pf-on"));
      // ...and the records it all came from.
      card.querySelectorAll(".pf-chip-rec").forEach((c) => c.classList.add("pf-trace-lit"));
    });
    t += STEP;

    // 3. The AI's sentence: the one shown, or the one about to be withheld,
    // copied in from "How we checked it" (the card never holds it).
    let ai = card.querySelector(".pf-anim-ai");
    if (ai) {
      const struck = [...document.querySelectorAll("#pf-checks .pf-struck")].pop();
      if (struck) ai.querySelector(".pf-anim-text").textContent = struck.textContent;
      else ai = null;
    }
    ai = ai || card.querySelector(".pf-line-model:not(.pf-anim-ai)");
    if (ai) {
      at(t, () => { clearWires(); card.classList.add("pf-ai-in"); });
      t += 350;
      const dots = [...ai.querySelectorAll(".pf-dot")];
      let failed = false;
      dots.forEach((dot) => {
        at(t, () => dot.classList.add("pf-on"));
        t += DOT;
        if (dot.classList.contains("no")) failed = true;
      });
      if (failed) {
        // 4a. Say why, then pull it out of the answer.
        at(t, () => {
          ai.querySelector(".pf-why")?.classList.add("pf-on");
          ai.querySelector(".pf-anim-text")?.classList.add("pf-on");
        });
        t += 1400;
        at(t, () => card.classList.add("pf-pulling"));
        t += 750;
      } else {
        // 4b. Passed: its stamp.
        at(t, () => ai.querySelector(".pf-stamp")?.classList.add("pf-on"));
        t += 900;
      }
    }
    at(t, finish);
  }

  function arrived(card) {
    if (played.has(card)) return;
    played.add(card);
    const still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (still) return;
    // Let the map beside the answer, sent in the same update, draw first.
    setTimeout(() => card.isConnected && play(card), 120);
  }

  function scan() {
    document.querySelectorAll("#pf-answer .pf-answer.pf-checking").forEach(arrived);
  }

  new MutationObserver(scan).observe(document.documentElement, { childList: true, subtree: true });
  document.addEventListener("DOMContentLoaded", scan);

  // A click or a key skips to the finished answer; the replay link replays.
  document.addEventListener("click", (e) => {
    const replay = e.target.closest && e.target.closest(".pf-replay");
    if (replay) {
      const card = replay.closest(".pf-answer");
      if (card) play(card);
      return;
    }
    if (run) finish();
  }, true);
  document.addEventListener("keydown", () => run && finish(), true);
  window.addEventListener("scroll", () => !run && clearWires(), { passive: true });

  // Afterwards, hovering a number draws its line again.
  document.addEventListener("mouseover", (e) => {
    if (run) return;
    const span = e.target.closest && e.target.closest("#pf-answer .pf-trace");
    if (!span) return;
    clearWires();
    light(span.closest(".pf-answer"), span);
  });
  document.addEventListener("mouseout", (e) => {
    if (!run && e.target.closest && e.target.closest("#pf-answer .pf-trace")) clearWires();
  });

  window.pfChecking = { play, finish };
})();
