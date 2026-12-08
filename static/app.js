const messagesEl = document.getElementById("messages");
const typingRow = document.getElementById("typingRow");
const input = document.getElementById("input");
const sendBtn = document.getElementById("sendBtn");
const resetBtn = document.getElementById("resetBtn");
const clock = document.getElementById("clock");
const suggestEl = document.getElementById("suggest");
const progressEl = document.getElementById("progress");
const headerAvatar = document.querySelector(".app-header .avatar");

const GREETING = "Hi! Ask me anything about COMP-4400: Hoare logic, Prolog, Scheme, lambda calculus, or the LLM/RAG unit.";
const RESET_GREETING = "New conversation. Ask me anything about COMP-4400: Hoare logic, Prolog, Scheme, lambda calculus, or the LLM/RAG unit.";

let busy = false;
let lastTopic = "other";   // the topic the hint / simpler / example chips act on, as reported by the server
let activeQuiz = null;     // the quick check that is currently the last thing in the chat, if any
let streak = 0;

function updateClock() {
  const now = new Date();
  let h = now.getHours() % 12;
  if (h === 0) h = 12;
  const m = String(now.getMinutes()).padStart(2, "0");
  clock.textContent = `${h}:${m}`;
}
updateClock();
setInterval(updateClock, 15000);

function scrollToBottom() {
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

const orbMarkup = `<span class="orb-face"><span class="orb-color"><i class="orb-blob violet"></i><i class="orb-blob rose"></i><i class="orb-blob warm"></i></span><svg viewBox="0 0 100 100"><path class="orb-eye" transform="translate(37 0)"/><path class="orb-eye" transform="translate(63 0)"/></svg></span>`;
const celebrations = `<svg class="orb-burst" viewBox="0 0 100 100" aria-hidden="true"><path class="orb-heart" d="M21 9C11-1 0 11 21 27C42 11 31-1 21 9Z"/><path class="orb-heart" d="M76-11C62-27 45-8 76 16C107-8 90-27 76-11Z"/><path class="orb-star" d="M98 0Q99 12 110 14Q99 15 98 27Q96 15 85 14Q96 12 98 0Z"/></svg>`;

function setAvatar(node, mode = "normal") {
  node.dataset.orb = mode;
  node.setAttribute("aria-hidden", "true");
  node.innerHTML = orbMarkup + (mode === "happy" ? celebrations : "");
  if (mode === "happy") {
    const face = node.querySelector(".orb-face");
    const settle = () => {
      if (face.parentElement === node) setAvatar(node);
    };
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) setTimeout(settle, 2800);
    else face.addEventListener("animationend", (event) => {
      if (event.animationName === "tutor-joy") settle();
    });
  }
}

function avatarEl(mode) {
  const node = el("div", "avatar-sm");
  setAvatar(node, mode);
  return node;
}

document.querySelectorAll(".avatar, .avatar-sm").forEach(node => setAvatar(node, node.closest("#typingRow") ? "thinking" : "normal"));

function positiveAcknowledgment(text) {
  const normalized = text.toLowerCase().replace(/[’]/g, "'").trim();
  if (/[?]|\b(?:not|don't|didn't|still|but|confused|unclear|wrong)\b/.test(normalized)) return false;
  return /\b(?:thank(?:s| you)|got it|makes sense|i (?:get|understand|see) (?:it|now)|i understand|that helped|helpful|perfect|awesome|great explanation|clear now)\b/.test(normalized);
}

async function post(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  let data = null;
  try { data = await res.json(); } catch (e) { /* not JSON */ }
  if (!res.ok) throw new Error((data && data.error) || `server returned ${res.status}`);
  return data;
}

// ---- progress strip: one mastery ring per unit, and the streak ----

function updateProgress(p) {
  streak = p.streak;
  progressEl.hidden = !p.show;
  progressEl.replaceChildren();
  p.units.forEach((u) => {
    const unit = el("div", "unit");
    unit.title = u.title;
    const ring = el("div", "ring");
    ring.style.setProperty("--p", u.pct);
    ring.appendChild(el("b", "", u.score));
    unit.append(ring, el("span", "", u.name));
    progressEl.appendChild(unit);
  });
  const box = el("div", "streak");
  box.setAttribute("role", "img");
  box.setAttribute("aria-label", `Current streak: ${p.streak} correct in a row`);
  const num = el("span", "num");
  num.innerHTML = '<svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2l2.9 6.3 6.9.8-5.1 4.7 1.4 6.8L12 17l-6.1 3.6 1.4-6.8L2.2 9.1l6.9-.8L12 2z"/></svg>';
  num.appendChild(document.createTextNode(String(p.streak)));
  box.append(num, el("span", "", "streak"));
  progressEl.appendChild(box);
}

// ---- messages ----

function addUserBubble(text) {
  const row = el("div", "row user");
  row.appendChild(el("div", "bubble user", text));
  messagesEl.appendChild(row);
  scrollToBottom();
}

// Shows or hides the preview card for one citation, under the message that cites it.
function toggleCite(col, ref) {
  const wasOpen = col._openRef === ref;
  col.querySelectorAll(".cite.open").forEach((c) => c.classList.remove("open"));
  col._citeHost.replaceChildren();
  col._openRef = null;
  if (wasOpen) return;
  col._openRef = ref;
  col.querySelectorAll(".cite").forEach((c) => { if (c.dataset.ref === ref) c.classList.add("open"); });
  col._citeHost.appendChild(citeCard(col._sources[ref]));
  scrollToBottom();
}

function citeCard(info) {
  const card = el("div", "cite-card");
  const excerpt = () => el("div", "slide-text", info.excerpt);
  if (info.file && info.page) {
    const img = el("img", "slide-img");
    img.alt = `Preview of ${info.title}, page ${info.page}`;
    img.src = "/api/slide?id=" + encodeURIComponent(info.id);
    img.addEventListener("load", scrollToBottom);
    img.addEventListener("error", () => img.replaceWith(excerpt()));  // no PDF to render: show the text instead
    card.appendChild(img);
  } else {
    card.appendChild(excerpt());
  }
  const meta = el("div", "cite-meta");
  meta.appendChild(el("b", "", info.file ? info.file.split("/").pop() : info.title));
  meta.appendChild(el("span", "", info.kind + (info.page ? " · page " + info.page : " · chunk " + info.n)
    + (info.score !== null && info.score !== undefined ? " · match " + info.score.toFixed(2) : "")));
  card.appendChild(meta);
  if (info.ocr) card.appendChild(el("div", "cite-note", "Scanned page. OCR recovers its text so it can be searched and cited."));
  return card;
}

/**
 * One tutor message: the bubble (with citation chips), then in order any code and Hoare cards,
 * the citation preview slot, the quick-check card and the step-through visual.
 * opts: quizLabel, quiz, happy, sources, hoare, code, visual
 */
function addBotBubble(text, opts = {}) {
  const sources = opts.sources || {};
  const row = el("div", "row bot");
  row.appendChild(avatarEl(opts.happy ? "happy" : "normal"));
  if (opts.happy && headerAvatar) setAvatar(headerAvatar, "happy");

  const col = el("div", "col");
  col._sources = sources;
  col._openRef = null;
  const openCite = (ref) => toggleCite(col, ref);
  col._openCite = openCite;

  const meta = el("div", "meta");
  meta.appendChild(el("span", "name", "Tutor"));
  col.appendChild(meta);

  const bubble = el("div", "bubble bot" + (opts.quiz ? " quiz" : ""));
  if (opts.quiz) {
    bubble.appendChild(el("span", "quiz-label", opts.quizLabel || "Quick check"));
    bubble.appendChild(document.createElement("br"));
  }
  const { prose, blocks } = opts.quiz ? { prose: text, blocks: [] } : splitRich(text);
  appendWithCites(bubble, prose, sources, openCite);
  col.appendChild(bubble);

  blocks.forEach((b) => col.appendChild(b.type === "code" ? codeBlock(b.lang, b.src, "") : hoareCard(b)));
  if (opts.hoare) col.appendChild(hoareCard(opts.hoare));
  if (opts.code) col.appendChild(codeBlock(opts.code.lang, opts.code.src, opts.code.caption));
  col._citeHost = el("div");
  col.appendChild(col._citeHost);
  if (opts.quiz) addQuizCard(col, opts.quiz);
  addVisual(col, opts.visual);

  row.appendChild(col);
  messagesEl.appendChild(row);
  scrollToBottom();
  return col;
}

function addDetails(lines) {
  if (!lines || lines.length === 0) return;
  const toggle = el("button", "details-toggle", "show details (retrieval, tool calls)");
  toggle.type = "button";
  const box = el("div", "details-box", lines.join("\n"));
  box.hidden = true;
  toggle.addEventListener("click", () => {
    box.hidden = !box.hidden;
    toggle.textContent = box.hidden ? "show details (retrieval, tool calls)" : "hide details";
    scrollToBottom();
  });
  messagesEl.appendChild(toggle);
  messagesEl.appendChild(box);
}

// ---- quick-check card: pick an answer, ask for a hint, or skip ----

function addQuizCard(col, quiz) {
  const card = el("div", "quiz-card");
  const head = el("div", "quiz-head");
  head.appendChild(el("span", "quiz-unit", quiz.unit));
  const pips = el("span", "pips");
  pips.setAttribute("role", "img");
  const pipEls = [0, 1, 2].map(() => pips.appendChild(el("i", "pip")));
  head.appendChild(pips);
  card.appendChild(head);

  const showStreak = (n) => {
    const filled = n === 0 ? 0 : ((n - 1) % 3) + 1;
    pipEls.forEach((p, i) => p.classList.toggle("on", i < filled));
    pips.setAttribute("aria-label", `Streak: ${n} correct in a row`);
  };
  showStreak(streak);

  const state = { done: false, hintShown: false };
  const buttons = quiz.choices.map((text, i) => {
    const b = el("button", "choice");
    b.type = "button";
    b.append(el("span", "letter", "ABCD".charAt(i)), el("span", "txt", text));
    b.addEventListener("click", () => answer(i));
    card.appendChild(b);
    return b;
  });

  const hintBox = el("div", "hint");
  hintBox.hidden = true;
  const hintLabel = el("b", "", "Hint.");
  hintBox.append(hintLabel, document.createTextNode(" " + quiz.hint));
  card.appendChild(hintBox);

  const tools = el("div", "quiz-tools");
  const hintBtn = el("button", "link-btn", "Show a hint");
  hintBtn.type = "button";
  const skipBtn = el("button", "link-btn", "Skip");
  skipBtn.type = "button";
  tools.append(hintBtn, skipBtn);
  card.appendChild(tools);

  const feedback = el("div");
  feedback.hidden = true;
  card.appendChild(feedback);

  const toggleHint = () => {
    if (state.done) return;
    state.hintShown = !state.hintShown;
    hintBox.hidden = !state.hintShown;
    hintBtn.textContent = state.hintShown ? "Hide hint" : "Show a hint";
    scrollToBottom();
    renderSuggestions();
  };

  const finish = (explanation, source, cls, title) => {
    state.done = true;
    hintBox.hidden = true;
    tools.hidden = true;
    feedback.className = "feedback " + cls;
    feedback.hidden = false;
    feedback.replaceChildren(el("b", "", title));
    appendWithCites(feedback, explanation, {}, null);
    if (source) {
      col._sources[source.id] = source;
      feedback.appendChild(document.createTextNode(" "));
      feedback.appendChild(citeChip(source.id, source, col._openCite));
    }
    lastTopic = quiz.topic;
    scrollToBottom();
    renderSuggestions();
  };

  const lock = (on) => buttons.forEach((b) => { b.disabled = on; });

  async function answer(i) {
    if (state.done || state.busy) return;
    state.busy = true;
    lock(true);
    try {
      const r = await post("/api/quiz/answer", { id: quiz.id, choice: i });
      buttons.forEach((b, j) => {
        b.classList.add(j === r.answer ? "is-right" : (j === i ? "is-wrong" : "dim"));
        if (j === r.answer) b.appendChild(markIcon(true));
        else if (j === i) b.appendChild(markIcon(false));
      });
      showStreak(r.streak);
      updateProgress(r.progress);
      finish(r.why, r.source, r.correct ? "right" : "wrong",
        r.correct ? "Correct." : `Not quite. The answer is ${"ABCD".charAt(r.answer)}.`);
      if (r.streak_hit) card.appendChild(el("span", "streak-note", "Three in a row"));
      if (r.correct && headerAvatar) setAvatar(headerAvatar, "happy");
    } catch (err) {
      state.busy = false;
      lock(false);
      feedback.className = "feedback wrong";
      feedback.hidden = false;
      feedback.textContent = `Could not check that answer: ${err.message}`;
    }
  }

  async function skip() {
    if (state.done || state.busy) return;
    state.busy = true;
    lock(true);
    try {
      const r = await post("/api/quiz/skip", { id: quiz.id });
      buttons.forEach((b, j) => { if (j !== r.answer) b.classList.add("dim"); else b.classList.add("is-right"); });
      finish(r.why, r.source, "skip", `Skipped. The answer is ${"ABCD".charAt(r.answer)}.`);
    } catch (err) {
      state.busy = false;
      lock(false);
    }
  }

  hintBtn.addEventListener("click", toggleHint);
  skipBtn.addEventListener("click", skip);
  col.appendChild(card);

  activeQuiz = {
    pending: () => !state.done,
    hintShown: () => state.hintShown,
    toggleHint: toggleHint,
    skip: skip,
  };
}

function markIcon(right) {
  const mark = el("span", "mark");
  mark.innerHTML = right
    ? '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#2f8f5b" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l5 5 9-10"/></svg>'
    : '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#c4473f" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  return mark;
}

// ---- suggested replies ----

function suggestionList() {
  const say = (label, text) => ({ label: label, go: () => send(text || label) });
  if (activeQuiz) {
    if (activeQuiz.pending()) {
      return [
        { label: activeQuiz.hintShown() ? "Hide the hint" : "Give me a hint", go: activeQuiz.toggleHint },
        { label: "Skip this one", go: activeQuiz.skip },
      ];
    }
    return [say("Another question"), say("Explain it simpler"), say("Show a worked example")];
  }
  if (lastTopic === "other") {
    return [
      say("What is a green cut?"),
      say("Weakest precondition", "Weakest precondition of x := x + 1; y := x * 2 for y > 4"),
      say("Reduce a lambda term", "Reduce (λf. λx. f x) g"),
      say("Trace mergesort", "Trace mergesort on [8, 3, 5, 1, 9, 2]"),
    ];
  }
  return [say("Give me a hint"), say("Explain it simpler"), say("Show a worked example"), say("Quiz me")];
}

function renderSuggestions() {
  suggestEl.replaceChildren();
  if (busy) { suggestEl.hidden = true; return; }
  suggestionList().forEach((s) => {
    const b = el("button", "sg");
    b.type = "button";
    b.appendChild(el("span", "pill", s.label));
    b.addEventListener("click", s.go);
    suggestEl.appendChild(b);
  });
  suggestEl.hidden = false;
}

// ---- sending ----

function setBusy(on) {
  busy = on;
  input.disabled = on;
  sendBtn.disabled = on;
  typingRow.hidden = !on;
  if (on) scrollToBottom();
  renderSuggestions();
}

async function send(forced) {
  const fromChip = typeof forced === "string";
  const text = (fromChip ? forced : input.value).trim();
  if (!text || busy) return;
  addUserBubble(text);
  if (!fromChip) {
    input.value = "";
    autoGrow();
  }
  activeQuiz = null;  // the chat has moved on from any quick check
  setBusy(true);
  try {
    const data = await post("/api/send", { message: text });
    lastTopic = data.last_topic || lastTopic;
    if (data.progress) updateProgress(data.progress);
    setBusy(false);
    addBotBubble(data.reply, {
      happy: !data.quiz && positiveAcknowledgment(text),
      sources: data.sources,
      hoare: data.hoare,
      code: data.code,
      visual: data.visual,
    });
    addDetails(data.log);
    if (data.quiz) {
      addBotBubble(data.quiz.question, { quiz: data.quiz, quizLabel: "Quick check · " + data.quiz.unit, happy: true });
    }
  } catch (err) {
    setBusy(false);
    addBotBubble(`Something went wrong talking to the tutor: ${err.message}`);
  } finally {
    renderSuggestions();
    input.focus();
  }
}

function autoGrow() {
  input.style.height = "auto";
  input.style.height = `${Math.min(input.scrollHeight, 110)}px`;
}

sendBtn.addEventListener("click", () => send());
input.addEventListener("input", () => {
  // Typing a backslash gives a λ, since there is no λ key.
  if (input.value.includes("\\")) {
    const caret = input.selectionStart;
    input.value = input.value.replace(/\\/g, "λ");
    input.setSelectionRange(caret, caret);
  }
  autoGrow();
});
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    send();
  }
});

resetBtn.addEventListener("click", async () => {
  let reset = null;
  try { reset = await post("/api/reset"); } catch (e) { /* keep going: the window still clears */ }
  messagesEl.innerHTML = '<div class="day-divider"><span>Today</span></div>';
  lastTopic = "other";
  activeQuiz = null;
  if (reset && reset.progress) updateProgress(reset.progress);
  addBotBubble(RESET_GREETING);
  renderSuggestions();
});

// quiz progress is saved on disk, so the rings are already filled when the app opens
fetch("/api/progress").then((r) => r.json()).then(updateProgress).catch(() => {});
renderSuggestions();
input.focus();
