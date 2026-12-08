// Interactive step-through widgets for tool results: mergesort, weakest precondition,
// beta reduction and Prolog search. One generic stepper, with a stage renderer per kind.

function chipGroup(arr, cls) {
  const group = el('span', 'chip-group');
  arr.forEach((n) => group.appendChild(el('span', 'chip' + (cls ? ' ' + cls : ''), String(n))));
  return group;
}

function arrowLabel(text) {
  return el('span', 'visual-arrow', text);
}

// A compact widget: one step visible at a time, with prev/next, an auto-play toggle, a progress bar
// and a footer line. `config`:
//   title                       heading
//   steps                       the list of steps
//   renderStage(stage, step, i) fills the stage for one step
//   footer(i, steps)            the line under the progress bar
//   extras(controls, api)       optional extra controls (the Prolog cut switch)
// Returns an api with setSteps(steps) for widgets whose steps can be swapped.
function renderStepper(col, config) {
  const wrap = el('div', 'visual');
  wrap.appendChild(el('div', 'visual-title', config.title));
  const stage = el('div', 'stepper-stage');
  wrap.appendChild(stage);

  const controls = el('div', 'stepper-controls');
  const prevBtn = el('button', 'step-btn', '‹');
  prevBtn.type = 'button';
  prevBtn.setAttribute('aria-label', 'Previous step');
  const counter = el('span', 'step-counter');
  const nextBtn = el('button', 'step-btn', '›');
  nextBtn.type = 'button';
  nextBtn.setAttribute('aria-label', 'Next step');
  const playBtn = el('button', 'step-btn play', '▶');
  playBtn.type = 'button';
  playBtn.setAttribute('aria-label', 'Play or pause');
  controls.append(prevBtn, counter, nextBtn, playBtn);
  wrap.appendChild(controls);

  const progress = el('div', 'stepper-progress');
  const bar = el('div', 'bar');
  progress.appendChild(bar);
  wrap.appendChild(progress);
  const footer = el('div', 'visual-result');
  wrap.appendChild(footer);

  let steps = config.steps;
  let idx = 0;
  let timer = null;

  function stopPlay() {
    if (timer) {
      clearInterval(timer);
      timer = null;
      playBtn.textContent = '▶';
    }
  }

  function render() {
    stage.replaceChildren();
    config.renderStage(stage, steps[idx], idx);
    counter.textContent = 'Step ' + (idx + 1) + ' / ' + steps.length;
    bar.style.width = ((idx + 1) / steps.length) * 100 + '%';
    prevBtn.disabled = idx === 0;
    nextBtn.disabled = idx === steps.length - 1;
    footer.textContent = config.footer(idx, steps);
    if (idx === steps.length - 1) stopPlay();
    scrollToBottom();
  }

  prevBtn.addEventListener('click', () => { stopPlay(); idx = Math.max(0, idx - 1); render(); });
  nextBtn.addEventListener('click', () => { stopPlay(); idx = Math.min(steps.length - 1, idx + 1); render(); });
  playBtn.addEventListener('click', () => {
    if (timer) { stopPlay(); return; }
    playBtn.textContent = '⏸';
    timer = setInterval(() => {
      if (idx >= steps.length - 1) { stopPlay(); return; }
      idx += 1;
      render();
    }, 850);
  });

  const api = {
    setSteps(next) { stopPlay(); steps = next; idx = 0; render(); }
  };
  if (config.extras) config.extras(controls, api);
  render();
  col.appendChild(wrap);
  scrollToBottom();
  return api;
}

// ---- mergesort ----

function mergesortStage(stage, step) {
  const wrap = el('div', 'visual-step ' + step.type);
  const chips = el('div', 'chips-row');
  if (step.type === 'split') {
    chips.append(chipGroup(step.array), arrowLabel('split'), chipGroup(step.left, 'left'), chipGroup(step.right, 'right'));
  } else {
    chips.append(chipGroup(step.left, 'left'), chipGroup(step.right, 'right'), arrowLabel('merge'), chipGroup(step.result, 'merged'));
  }
  wrap.appendChild(chips);
  stage.appendChild(wrap);
}

function mergesortVisual(col, v) {
  const first = v.steps[0];
  renderStepper(col, {
    title: 'Mergesort trace of [' + (first ? first.array : v.result).join(', ') + ']',
    steps: v.steps,
    renderStage: mergesortStage,
    footer: () => 'Sorted: [' + v.result.join(', ') + ']',
  });
}

// ---- weakest precondition ----

function wpVisual(col, v) {
  renderStepper(col, {
    title: v.title,
    steps: v.steps,
    renderStage(stage, s) {
      const kind = el('div', 'kind');
      const prog = el('div', 'wp-prog');
      v.stmts.forEach((text, i) => {
        const line = el('div', 'wp-line' + (i === s.idx ? ' active' : (s.idx >= 0 && i > s.idx ? ' done' : '')));
        line.append(el('span', '', String(i + 1)), el('span', '', text));
        prog.appendChild(line);
      });
      const formula = el('div', 'wp-formula');
      formula.append(el('span', 'lbl', s.idx < 0 ? 'Postcondition' : 'Before this statement'), el('span', '', s.before));
      if (s.idx >= 0) {
        formula.appendChild(el('span', 'lbl', 'After replacing ' + v.stmts[s.idx].split(':=')[0].trim()));
        const after = el('span');
        s.parts.forEach((p) => after.appendChild(el('span', p.hl ? 'hl' : '', p.t)));
        formula.appendChild(after);
      }
      kind.append(prog, formula, el('div', 'kind-note', s.note));
      stage.appendChild(kind);
    },
    footer: (i, steps) => i === steps.length - 1 ? 'Weakest precondition: ' + v.result : 'Working backwards from the postcondition',
  });
}

// ---- beta reduction ----

function termSpans(parent, segs, hlClass) {
  segs.forEach((p) => parent.appendChild(el('span', p.hl ? hlClass : '', p.t)));
}

function betaVisual(col, v) {
  renderStepper(col, {
    title: v.title,
    steps: v.steps,
    renderStage(stage, s, i) {
      const kind = el('div', 'kind');
      kind.appendChild(el('span', 'lbl', 'Term'));
      const before = el('div', 'beta-term');
      termSpans(before, s.before, 'hl');
      kind.appendChild(before);
      kind.appendChild(el('div', 'beta-rule', s.none
        ? 'No redex: this term is already in normal form.'
        : 'β: (λx. B) A → B[x := A].' + (s.renamed ? ' Renamed ' + s.renamed + ' first so no free variable is captured.' : '')
          + (v.macros && i === 0 ? ' AND, TRUE and the other names are expanded to their λ-definitions.' : '')));
      if (!s.none) {
        kind.appendChild(el('span', 'lbl', 'After this step'));
        const after = el('div', 'beta-term after');
        termSpans(after, s.after, 'hl2');
        kind.appendChild(after);
      }
      stage.appendChild(kind);
    },
    footer: (i, steps) => i < steps.length - 1 ? 'Leftmost-outermost redex first'
      : (v.normal ? 'Normal form: ' + v.final : 'Stopped after ' + v.count + ' steps. This term may not terminate.'),
  });
}

// ---- Prolog search, with a switch that removes the cut ----

const PL_TAGS = { call: 'Call', try: 'Try', ok: 'OK', fail: 'Fail', cut: 'Cut', pruned: 'Pruned', sol: 'Answer', done: 'Done' };

function prologVisual(col, v) {
  let useCut = true;
  const run = () => v.variants[useCut ? 'on' : 'off'];
  renderStepper(col, {
    title: v.title,
    steps: run().events,
    renderStage(stage, s, i) {
      const kind = el('div', 'kind');
      const tree = el('div', 'pl-tree');
      const inner = el('div', 'pl-inner');
      run().events.slice(0, i + 1).forEach((e, j) => {
        const row = el('div', 'pl-row ' + e.kind + (j === i ? ' now' : ''));
        row.style.paddingLeft = (e.depth * 14 + 4) + 'px';
        row.append(el('span', 'pl-tag ' + e.kind, PL_TAGS[e.kind]), el('span', 'pl-txt', e.text));
        inner.appendChild(row);
      });
      tree.appendChild(inner);
      kind.appendChild(tree);
      stage.appendChild(kind);
    },
    footer(i, steps) {
      if (i < steps.length - 1) return 'Step through the search, then flip the cut';
      const sols = run().sols;
      return (useCut ? 'With the cut: ' : 'Without the cut: ') + sols.length + (sols.length === 1 ? ' answer' : ' answers')
        + (sols.length ? ' (' + sols.join(' ; ') + ')' : '');
    },
    extras(controls, api) {
      const pill = el('button', 'step-btn pill', 'Cut: on');
      pill.type = 'button';
      pill.setAttribute('aria-pressed', 'true');
      pill.addEventListener('click', () => {
        useCut = !useCut;
        pill.textContent = useCut ? 'Cut: on' : 'Cut: off';
        pill.setAttribute('aria-pressed', String(useCut));
        api.setSteps(run().events);
      });
      controls.appendChild(pill);
    },
  });
}

function addVisual(col, visual) {
  if (!visual) return;
  if (visual.kind === 'mergesort') mergesortVisual(col, visual);
  else if (visual.kind === 'wp') wpVisual(col, visual);
  else if (visual.kind === 'beta') betaVisual(col, visual);
  else if (visual.kind === 'prolog') prologVisual(col, visual);
}
