// Rich rendering for tutor replies: citation chips, syntax-highlighted code blocks, Hoare triples.
// Everything is built with DOM nodes and textContent, so nothing the model writes is ever parsed as HTML.

const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

// ---- citations: "[7_AxiomaticSemantics#58]" becomes a chip, if the server knows that chunk ----

const CITE_RE = /\[([^\[\]]+?#[^\[\]\s]+)\]/g;

// Splits text into [{text}] and [{ref}] pieces. Only ids present in `sources` become chips, so a
// bracketed phrase that merely looks like an id (or an id the model invented) stays plain text.
function citeParts(text, sources) {
  const out = [];
  let last = 0, m;
  CITE_RE.lastIndex = 0;
  while ((m = CITE_RE.exec(text))) {
    if (!has(sources, m[1])) continue;
    if (m.index > last) out.push({ text: text.slice(last, m.index) });
    out.push({ ref: m[1] });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ text: text.slice(last) });
  return out;
}

const DOC_ICON = '<svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/></svg>';

function citeLabel(info) {
  return info.title + (info.page ? ' p.' + info.page : ' #' + info.n);
}

// A chip button. `onOpen(ref, chip)` is called when it is clicked.
function citeChip(ref, info, onOpen) {
  const chip = el('button', 'cite');
  chip.type = 'button';
  chip.dataset.ref = ref;
  chip.setAttribute('aria-label', 'Source: ' + citeLabel(info) + (info.ocr ? ', scanned page recovered with OCR' : '') + '. Show preview.');
  chip.innerHTML = DOC_ICON;  // a fixed icon string, never model text
  chip.appendChild(document.createTextNode(citeLabel(info)));
  if (info.ocr) chip.appendChild(el('span', 'tag', 'OCR'));
  chip.addEventListener('click', () => onOpen(ref, chip));
  return chip;
}

// Appends `text` to `parent`, turning known citations into chips.
function appendWithCites(parent, text, sources, onOpen) {
  citeParts(text, sources).forEach((p) => {
    if (p.ref) parent.appendChild(citeChip(p.ref, sources[p.ref], onOpen));
    else parent.appendChild(document.createTextNode(p.text));
  });
}

// ---- syntax highlighting for Prolog, Scheme and lambda terms ----

const SCHEME_KW = { define: 1, lambda: 1, let: 1, 'let*': 1, letrec: 1, if: 1, cond: 1, else: 1, begin: 1, quote: 1, 'set!': 1 };
const SCHEME_OP = { '+': 1, '-': 1, '*': 1, '/': 1, '=': 1, '<': 1, '>': 1, '<=': 1, '>=': 1, car: 1, cdr: 1, cons: 1, 'null?': 1, not: 1, and: 1, or: 1 };
const PL_RE = /(%.*$)|(:-|=:=|=<|>=|->|[<>])|(!)|([A-Z_][A-Za-z0-9_]*)|([a-z][A-Za-z0-9_]*)|(\d+(?:\.\d+)?)|(\s+)|(.)/g;
const SC_RE = /(;.*$)|([()\[\]])|("[^"]*")|(-?\d+(?:\.\d+)?(?![A-Za-z]))|([^\s()\[\]";]+)|(\s+)|(.)/g;
const LC_RE = /(λ)|(\.)|([()])|([A-Z][A-Z0-9_]*(?![A-Za-z0-9_']))|([A-Za-z_][A-Za-z0-9_']*)|(\s+)|(.)/g;

function tokenizeLine(line, lang) {
  const toks = [];
  const add = (t, c) => toks.push({ t: t, c: c });
  let m;
  if (lang === 'Prolog') {
    PL_RE.lastIndex = 0;
    while ((m = PL_RE.exec(line)) && m[0] !== '') {
      if (m[1]) add(m[1], 'tk-com');
      else if (m[2]) add(m[2], 'tk-op');
      else if (m[3]) add(m[3], 'tk-cut');
      else if (m[4]) add(m[4], 'tk-var');
      else if (m[5]) add(m[5], line.charAt(PL_RE.lastIndex) === '(' ? 'tk-fn' : 'tk-atom');
      else if (m[6]) add(m[6], 'tk-num');
      else if (m[7]) add(m[7], 'tk-punct');
      else add(m[8], 'tk-punct');
    }
  } else if (lang === 'Scheme') {
    let prev = '';
    SC_RE.lastIndex = 0;
    while ((m = SC_RE.exec(line)) && m[0] !== '') {
      if (m[1]) add(m[1], 'tk-com');
      else if (m[2]) add(m[2], 'tk-punct');
      else if (m[3] || m[4]) add(m[3] || m[4], 'tk-num');
      else if (m[5]) add(m[5], has(SCHEME_KW, m[5]) ? 'tk-kw' : (has(SCHEME_OP, m[5]) ? 'tk-op' : (prev === '(' ? 'tk-fn' : 'tk-var')));
      else add(m[6] || m[7], 'tk-punct');
      if (!m[6]) prev = m[0];
    }
  } else if (lang === 'Lambda') {
    LC_RE.lastIndex = 0;
    while ((m = LC_RE.exec(line)) && m[0] !== '') {
      if (m[1]) add('λ', 'tk-lam');
      else if (m[2]) add('.', 'tk-lam');
      else if (m[3]) add(m[3], 'tk-punct');
      else if (m[4]) add(m[4], 'tk-kw');
      else if (m[5]) add(m[5], 'tk-var');
      else add(m[6] || m[7], 'tk-punct');
    }
  } else {
    add(line, '');  // a language we do not highlight: plain text
  }
  if (!toks.length) add(' ', 'tk-punct');
  return toks;
}

// The name a fence tag maps to, or the tag itself (shown as-is) for anything else.
function normLang(tag) {
  const t = (tag || '').toLowerCase();
  if (t === 'prolog' || t === 'pl') return 'Prolog';
  if (t === 'scheme' || t === 'racket' || t === 'lisp' || t === 'scm') return 'Scheme';
  if (t === 'lambda' || t === 'lc' || t === 'lambda-calculus') return 'Lambda';
  return tag ? tag : 'Code';
}

function codeBlock(lang, src, caption) {
  const box = el('div', 'code');
  const head = el('div', 'code-head');
  head.appendChild(el('span', '', lang));
  head.appendChild(el('span', '', caption || ''));
  const body = el('div', 'code-body');
  src.replace(/\n+$/, '').split('\n').forEach((line) => {
    const ln = el('span', 'ln');
    tokenizeLine(line, lang).forEach((tk) => ln.appendChild(el('span', tk.c, tk.t)));
    body.appendChild(ln);
  });
  box.append(head, body);
  return box;
}

// ---- Hoare triples: Pre / Statement / Post cards ----

function hoareCard(h) {
  const grid = el('div', 'hoare');
  grid.setAttribute('role', 'group');
  grid.setAttribute('aria-label', 'Hoare triple');
  [['pre', 'Pre', h.pre], ['stmt', 'Statement', h.stmt], ['post', 'Post', h.post]].forEach(([cls, label, value]) => {
    const cell = el('div', 'hoare-cell ' + cls);
    cell.appendChild(el('small', '', label));
    cell.appendChild(el('code', '', value));
    grid.appendChild(cell);
  });
  return grid;
}

// ---- splitting a reply into prose, fenced code blocks and one-line Hoare triples ----

const FENCE_RE = /```([A-Za-z0-9_+-]*)[^\n]*\n([\s\S]*?)(?:```|$)/g;
const HOARE_LINE_RE = /^\s*\{([^{}]+)\}\s+(.+?)\s+\{([^{}]+)\}\s*$/;

// Returns { prose, blocks }: `prose` is the reply with fences and triple lines removed, and `blocks`
// is the list of {type:'code', lang, src} and {type:'hoare', pre, stmt, post} that were taken out, in order.
function splitRich(text) {
  const blocks = [];
  let prose = text.replace(FENCE_RE, (_, tag, src) => {
    blocks.push({ type: 'code', lang: normLang(tag), src: src });
    return '';
  });
  prose = prose.split('\n').filter((line) => {
    const m = HOARE_LINE_RE.exec(line);
    if (!m) return true;
    blocks.push({ type: 'hoare', pre: m[1].trim(), stmt: m[2].trim(), post: m[3].trim() });
    return false;
  }).join('\n');
  return { prose: prose.replace(/\n{3,}/g, '\n\n').trim(), blocks: blocks };
}
