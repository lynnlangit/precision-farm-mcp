// Precision Farm demo: the web app's own page (see build.py), replaying the
// answers record.py saved instead of asking a server. Every click does what
// it does in the app: an example question, a suggested next question, a
// field on the map, a year in the picture, the farm switch and
// "New subject". Typing works for any question the demo has an answer to.
(() => {
  const data = JSON.parse(document.getElementById("pf-demo-data").textContent);
  const $ = (sel) => document.querySelector(sel);
  const box = $("#pf-question textarea");
  const askBtn = $("#pf-ask");
  const followups = $("#pf-followups");
  const details = $("#pf-details");
  const slot = (id) => $(`#${id} .prose`);
  const nextTemplate = followups.querySelector(".pf-next").cloneNode(true);

  // Gradio follows the computer's light or dark setting; so does the demo.
  const dark = matchMedia("(prefers-color-scheme: dark)");
  const applyTheme = () => document.body.classList.toggle("dark", dark.matches);
  applyTheme();
  dark.addEventListener("change", applyTheme);

  let manifest = null;
  const lookup = {}; // farm -> normalized question -> file
  const normalize = (q) => q.toLowerCase().replace(/[^\w\s]/g, " ").replace(/\s+/g, " ").trim();
  const getJson = (url) =>
    fetch(url).then((r) => {
      if (!r.ok) throw new Error(`${url}: ${r.status}`);
      return r.json();
    });
  const ready = getJson("answers/index.json")
    .then((m) => {
      manifest = m;
      for (const [farm, answers] of Object.entries(m.answers)) {
        lookup[farm] = {};
        for (const [q, file] of Object.entries(answers)) lookup[farm][normalize(q)] = file;
      }
      showEmpty();
    })
    .catch((e) => {
      // No answers to replay (the site is being rebuilt, or wasn't built):
      // say so where the answer goes, rather than fail on every click.
      slot("pf-answer").innerHTML =
        '<div class="pf-answer pf-answer-refused"><p class="pf-eyebrow">' +
        "The demo's recorded answers didn't load</p><p>Reload the page in a minute. If you " +
        "built this copy yourself, build it again with <code>scripts/demo_site/make.py</code>" +
        " (see demo/README.md).</p></div>";
      console.warn("Precision Farm demo:", e);
      return Promise.reject(e);
    });
  ready.catch(() => {}); // reported above; each click checks it again

  const state = { farm: "farm1a", subject: null, busy: false };

  // ---- the farm switch ----
  const farmLabels = [...document.querySelectorAll(".pf-farm-picker label")];
  const farmOf = (label) => label.querySelector("input").value;
  const showFarm = (farm) => {
    for (const label of farmLabels) {
      const on = farmOf(label) === farm;
      label.classList.toggle("selected", on);
      const input = label.querySelector("input");
      input.checked = on;
      input.setAttribute("aria-checked", String(on));
    }
    // Farm 2 (Johnson Farm) has its own fields, so its own example questions.
    const johnson = farm === "johnson";
    document.querySelectorAll(".pf-examples-farm1").forEach((el) => el.classList.toggle("pf-hidden", johnson));
    document.querySelectorAll(".pf-examples-johnson").forEach((el) => el.classList.toggle("pf-hidden", !johnson));
    // The box's hint is the picked farm's first example, as in the app.
    const first = document.querySelector(`.pf-examples-${johnson ? "johnson" : "farm1"} button.pf-example`);
    if (first) box.placeholder = `e.g. ${first.textContent.trim()}`;
  };
  showFarm(state.farm);

  // ---- drawing an answer ----
  const subjectHtml = (label) =>
    '<div class="pf-resolved"><p><span>Talking about:</span> ' +
    escapeHtml(label) +
    '</p><button type="button" class="pf-newsub" title="Forget this field and year, ' +
    `and start a new subject">${escapeHtml(data.new_subject)}</button></div>`;
  function escapeHtml(s) {
    const d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  function setFollowups(questions) {
    // Only the first suggestion shows until "More": one this demo can answer.
    questions = [...questions].sort((a, b) => recorded(b) - recorded(a));
    // Only the suggestions change: "More" (proof.js) stays at the end.
    followups.querySelectorAll(".pf-next").forEach((b) => b.remove());
    followups.prepend(
      ...questions.map((q) => {
        const b = nextTemplate.cloneNode(true);
        b.textContent = " " + q;
        b.dataset.question = q;
        return b;
      })
    );
    followups.style.display = questions.length ? "" : "none";
  }

  // Anything to click whose answer isn't recorded (only the example
  // questions are, by default) is shown faded, with a tooltip; clicking it
  // still says why there's no answer.
  function recorded(q, farm = state.farm) {
    return !!(lookup[farm] || {})[normalize(q)];
  }
  function markUnrecorded() {
    for (const el of document.querySelectorAll("#pf-followups .pf-next, #pf-map [data-ask], #pf-answer [data-ask]")) {
      const q = el.dataset.question || el.getAttribute("data-ask");
      const off = !!q && !recorded(q);
      el.classList.toggle("pf-demo-off", off);
      if (off) el.setAttribute("title", "Not recorded in this demo: the app itself answers it");
    }
  }

  // The season story and "Same question, two ways" pages, over the map:
  // story.js and compare.js (the app's own scripts) show and hide them.
  // The comparison goes on the page only when its link is clicked, as the
  // app asks Gemma then; only the example questions have one recorded, so
  // other answers lose that card of the proof.
  let comparison = "";
  let pages = 0;
  function setPages(record) {
    slot("pf-story").innerHTML = (record && record.story) || "";
    const story = slot("pf-story").querySelector(".pf-story");
    // A new key for every answer, as in the app: a new answer, even the
    // same question again, starts with its story closed.
    if (story) story.dataset.key = `${story.dataset.key}-${++pages}`;
    slot("pf-compare").innerHTML = "";
    comparison = (record && record.compare) || "";
    if (!comparison) for (const card of document.querySelectorAll("#pf-answer .pf-proof-alone")) card.remove();
  }
  // Capturing, so the comparison is there before compare.js handles the click.
  document.addEventListener(
    "click",
    (e) => {
      const link = e.target.closest ? e.target.closest(".pf-compare-link") : null;
      if (link && comparison && !slot("pf-compare").querySelector(".pf-compare")) {
        slot("pf-compare").innerHTML = comparison;
      }
    },
    true,
  );

  function showEmpty() {
    slot("pf-answer").innerHTML = data.empty_answer;
    slot("pf-map").innerHTML = manifest ? manifest.empty_maps[state.farm] : "";
    setFollowups([]);
    setPages(null);
    details.style.display = "none";
    state.subject = null;
    markUnrecorded();
  }

  function showAnswer(record) {
    let html = record.answer;
    let subject = record.subject;
    // A refusal keeps the subject the next question would build on, as
    // the app does (farm_web.view.with_subject).
    if (!subject && !record.ok && state.subject) {
      subject = state.subject;
      if (!html.includes("pf-resolved") && html.startsWith("<div")) {
        const end = html.indexOf(">") + 1;
        html = html.slice(0, end) + subjectHtml(subject) + html.slice(end);
      }
    }
    state.subject = subject;
    slot("pf-answer").innerHTML = html;
    slot("pf-checks").innerHTML = record.checks;
    slot("pf-numbers").innerHTML = record.numbers;
    slot("pf-map").innerHTML = record.map;
    setFollowups(record.followups);
    setPages(record);
    details.style.display = "";
    markUnrecorded();
  }

  function showNotRecorded(question) {
    const html =
      '<div class="pf-answer pf-answer-refused">' +
      (state.subject ? subjectHtml(state.subject) : "") +
      '<p class="pf-eyebrow">This demo has no recorded answer to that</p>' +
      `<p>The demo replays answers recorded from the app, and “${escapeHtml(question)}” ` +
      "isn't one of them. Pick one of the questions under " +
      `<strong>${escapeHtml(data.examples_label)}</strong>.</p>` +
      '<p class="pf-muted">The app itself answers questions you type, about your own records, ' +
      'on your own computer. <a href="https://github.com/lynnlangit/precision-farm-mcp" ' +
      'target="_blank" rel="noopener">Install Precision Farm</a>.</p></div>';
    slot("pf-answer").innerHTML = html;
    // Like a refusal in the app: the whole farm, nothing picked out.
    slot("pf-map").innerHTML = manifest.empty_maps[state.farm];
    setFollowups([]);
    setPages(null);
    details.style.display = "none";
    markUnrecorded();
  }

  // ---- "Looking it up...": the app's locked controls and Gradio's overlay ----
  const lockable = () => [
    box,
    askBtn,
    ...farmLabels.map((l) => l.querySelector("input")),
    ...document.querySelectorAll("button.pf-example"),
  ];
  const hosts = ["pf-answer", "pf-map", "pf-checks", "pf-numbers"].map((id) => $(`#${id}`));
  const trackerOf = (host) => host.querySelector(":scope > [data-testid=status-tracker]");
  const idle = hosts.map((h) => trackerOf(h).outerHTML);

  function lock(on) {
    state.busy = on;
    for (const el of lockable()) el.disabled = on;
    askBtn.textContent = on ? "Looking it up..." : " Ask";
    farmLabels.forEach((l) => l.classList.toggle("disabled", on));
  }

  function pending(on, started) {
    hosts.forEach((host, i) => {
      const now = trackerOf(host);
      const content = host.querySelector(".html-container");
      if (content) content.classList.toggle("pending", on && host.offsetParent !== null);
      if (on && host.offsetParent !== null && data.pending) {
        now.outerHTML = data.pending;
      } else if (!on) {
        now.outerHTML = idle[i];
      }
    });
    if (on) {
      const tick = () => {
        if (!state.busy) return;
        const t = ((performance.now() - started) / 1000).toFixed(1);
        document.querySelectorAll(".progress-text").forEach((p) => {
          p.textContent = `processing | ${t}s`;
        });
        requestAnimationFrame(tick);
      };
      tick();
    }
  }

  const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  async function ask(question, farm = state.farm) {
    question = (question || "").trim();
    if (state.busy) return;
    box.value = question;
    autosize();
    if (!question) {
      showEmpty();
      return;
    }
    try {
      await ready;
    } catch (e) {
      return; // the answer panel already says the answers didn't load
    }
    const started = performance.now();
    lock(true);
    pending(true, started);
    const file = (lookup[farm] || {})[normalize(question)];
    let record = null;
    try {
      if (file) record = await getJson(`answers/${farm}/${file}`);
    } catch (e) {
      record = null;
    }
    // About as long as the app takes for a lookup and the AI's sentence.
    const took = performance.now() - started;
    await wait(Math.max(0, 900 + Math.random() * 900 - took));
    pending(false);
    lock(false);
    if (record) showAnswer(record);
    else showNotRecorded(question);
    autosize();
  }

  // The question box grows to fit, up to four lines, like the app's (an
  // empty box fits its placeholder, as Gradio's does).
  function autosize() {
    const style = getComputedStyle(box);
    const pad = parseFloat(style.paddingTop) + parseFloat(style.paddingBottom);
    const lineHeight = parseFloat(style.lineHeight) || 24;
    const empty = !box.value;
    if (empty) box.value = box.placeholder;
    box.style.height = "1px";
    const fit = box.scrollHeight;
    if (empty) box.value = "";
    const most = lineHeight * 4 + pad;
    box.style.height = `${Math.min(fit, most)}px`;
    box.style.overflowY = fit > most ? "auto" : "hidden";
  }
  box.addEventListener("input", autosize);
  addEventListener("resize", autosize);
  autosize();

  // ---- every way of asking ----
  askBtn.addEventListener("click", () => ask(box.value));
  box.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      ask(box.value);
    }
  });
  document.addEventListener("click", (e) => {
    const t = e.target;
    const example = t.closest("button.pf-example");
    if (example) {
      ask(example.dataset.question || example.textContent);
      return;
    }
    const asks = t.closest("[data-ask]");
    if (asks) {
      ask(asks.getAttribute("data-ask"));
      return;
    }
    if (t.closest(".pf-newsub")) {
      if (state.busy) return;
      box.value = "";
      autosize();
      showEmpty();
      return;
    }
    const accordion = t.closest(".gr-accordion > button.label-wrap");
    if (accordion) {
      const open = !accordion.classList.contains("open");
      accordion.classList.toggle("open", open);
      const icon = accordion.querySelector(".icon");
      if (icon) icon.style.transform = `rotate(${open ? 0 : 90}deg)`;
      const content = accordion.parentElement.querySelector(":scope > [data-testid=accordion-content]");
      if (content) content.style.display = open ? "block" : "none";
      return;
    }
    const label = t.closest(".pf-farm-picker label");
    if (label) {
      e.preventDefault();
      const farm = farmOf(label);
      if (state.busy || farm === state.farm) return;
      // The other farm's records: the subject is dropped, and the same
      // question is asked again so the two answers can be compared.
      state.farm = farm;
      state.subject = null;
      showFarm(farm);
      if (box.value.trim()) ask(box.value, farm);
      else showEmpty();
    }
  });
  // A field on the map, or a year in the picture, works from the keyboard too.
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" && e.key !== " ") return;
    const field = e.target.closest && e.target.closest(".pf-map-field[data-ask], .pf-pic-bar[data-ask], .pf-pic-row[data-ask]");
    if (field) {
      e.preventDefault();
      ask(field.getAttribute("data-ask"));
    }
  });
})();
