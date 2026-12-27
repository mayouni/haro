// Haro's workbench: a program written in the page, run by haro.wasm in the page (haro-app.js). The program and its answers
// stay in the browser.
import { HaroApp, haroOnce } from './haro-app.js';

const BASE = new URL('.', import.meta.url).href;
const KEEP = 'haro-workbench-2';
const $ = (id) => document.getElementById(id);
const bench = $('haro-bench');
const cols = $('bench-cols');
const split = $('bench-split');
const shade = $('bench-shade');
const select = $('bench-example');
const tabs = $('bench-files');
const code = $('bench-code');
const paint = $('bench-hl');
const state = $('bench-state');
const where = $('bench-where');
const note = $('bench-note');
const about = $('bench-about');
const maxButton = $('bench-max');
const codeToggle = $('bench-code-toggle');
const outToggle = $('bench-out-toggle');

let examples = [];
let library = null; // Softanza's core library, fetched when an example loads it
let work = { name: '', main: 'main.haro', files: {}, softanza: false, current: 'main.haro' };
let marked = new Set(); // the lines Haro named, in the file being edited
let version = '';

// ---- the editor: the program coloured as Haro reads it, under the field a person types in

const WORDS = new Set(('func def class record choice end if elseif else for in to step while switch case try catch finally return exit loop '
  + 'load print give new and or not true false none maybe of from this').split(' '));
const TOKEN = /(#[^\n]*|^[ \t]*--[^\n]*)|("[^"\n]*"|'[^'\n]*'|`[^`]*`)|\b(\d+(?:\.\d+)?f?)\b|([A-Za-z_][A-Za-z0-9_]*)/gm;
const LETTERED = /^(p?[bidfntxkvmroehs])([A-Z][A-Za-z0-9_]*)$/;

function esc(text) {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;');
}

/// A Haro text as HTML: comments, texts, numbers, Haro's words, a declaration's words, and in a name the letter of its type.
function coloured(text) {
  let out = '';
  let at = 0;
  for (const m of text.matchAll(TOKEN)) {
    out += esc(text.slice(at, m.index));
    at = m.index + m[0].length;
    if (m[1] !== undefined) out += `<span class="c">${esc(m[1])}</span>`;
    else if (m[2] !== undefined) out += `<span class="s">${esc(m[2])}</span>`;
    else if (m[3] !== undefined) out += `<span class="n">${m[3]}</span>`;
    else {
      const word = m[4];
      const name = LETTERED.exec(word);
      if (WORDS.has(word)) out += `<span class="k">${word}</span>`;
      else if (/^[A-Z][A-Z_]+$/.test(word)) out += `<span class="w">${word}</span>`;
      else if (name) out += `<span class="l">${name[1]}</span>${name[2]}`;
      else out += word;
    }
  }
  return out + esc(text.slice(at));
}

function repaint() {
  const haro = work.current.endsWith('.haro');
  const lines = code.value.split('\n');
  let html = '';
  for (let n = 0; n < lines.length; n += 1) {
    html += `<div class="ln${marked.has(n + 1) ? ' bad' : ''}">${haro ? coloured(lines[n]) : esc(lines[n])}</div>`;
  }
  paint.innerHTML = html;
  // the field keeps room for its scroll bar: the painted layer keeps the same, so both fold a line at the same place
  paint.style.paddingRight = (16 + code.offsetWidth - code.clientWidth) + 'px';
  follow();
}

function follow() {
  paint.scrollTop = code.scrollTop;
}

/// where the person is in the file, and which Haro this is: the right end of the line under the workbench
function place() {
  const before = code.value.slice(0, code.selectionStart).split('\n');
  const here = `Line ${before.length}, column ${before[before.length - 1].length + 1}`;
  where.textContent = version ? `${here} · Haro ${version}` : here;
}

/// The lines Haro named in what it printed: `Line 9 ...` of a run, `9:7  error` of a check.
function markLines(text) {
  marked = new Set();
  for (const m of text.matchAll(/(?:^|\n)Line (\d+) /g)) marked.add(Number(m[1]));
  for (const m of text.matchAll(/\n\s+(\d+):\d+\s+(?:error|warn)/g)) marked.add(Number(m[1]));
  // a refusal in another file of the program names that file: its lines are not this one's
  const other = /in file (\S+)/.exec(text);
  if (other && !other[1].endsWith(work.current)) marked = new Set();
  repaint();
}

// ---- what happened, in a person's words: how long Haro worked, the waits for its visitor left out

let asked = 'run';
let worked = 0;
let since = null;

function seconds() {
  const s = worked / 1000;
  return (s < 10 ? s.toFixed(2) : s.toFixed(1)) + ' s';
}

function clock(on) {
  if (on && since === null) since = performance.now();
  if (!on && since !== null) { worked += performance.now() - since; since = null; }
}

const app = new HaroApp($('bench-out'), {
  base: BASE,
  // a program's page scrolls with a bar in the workbench's colours, shown only where there is more to see
  pageHead: '<style>html{scrollbar-width:thin;scrollbar-color:#c4b287 transparent}</style>',
  onState: (text) => {
    if (text === 'running') { clock(true); state.textContent = asked === 'check' ? 'Checking…' : 'Running…'; }
    else if (text === 'waits for a page') { clock(false); state.textContent = 'Waiting for you, in the page above the output'; }
    else if (text === 'waits for a line') { clock(false); state.textContent = 'Waiting for a line, in the field under the output'; }
    else if (text === 'stopped') { clock(false); state.textContent = 'Stopped'; }
  },
  onExit: (exit, left) => {
    clock(false);
    if (exit === null) state.textContent = 'Haro could not be started: see the output';
    else if (asked === 'check') state.textContent = exit === 0 ? `Checked in ${seconds()}: nothing a run would refuse` : `Checked in ${seconds()}: the report names what a run would refuse`;
    else state.textContent = exit === 0 ? `Executed in ${seconds()}` : `Stopped by a refusal after ${seconds()}: see the output`;
    markLines(app.out.textContent);
    if (left) takeWritten(left);
  },
});

function keep() {
  work.files[work.current] = code.value;
  try { localStorage.setItem(KEEP, JSON.stringify(work)); } catch { /* a browser that keeps nothing */ }
}

function show(name) {
  work.current = name;
  code.value = work.files[name] ?? '';
  code.scrollTop = 0;
  marked = new Set();
  repaint();
  place();
  tabs.textContent = '';
  for (const file of Object.keys(work.files)) {
    const tab = document.createElement('button');
    tab.type = 'button';
    tab.textContent = file === work.main ? file + ' (runs)' : file;
    tab.setAttribute('role', 'tab');
    tab.setAttribute('aria-selected', file === name ? 'true' : 'false');
    tab.addEventListener('click', () => { keep(); show(file); });
    tabs.append(tab);
  }
  note.textContent = work.softanza ? "This example also loads Softanza's core library, whose files are added when it runs." : '';
}

function describe() {
  const example = examples.find((e) => e.name === work.name);
  about.textContent = example ? example.about : '';
}

function open(example) {
  work = { name: example.name, main: example.main, files: { ...example.files }, softanza: !!example.softanza, current: example.main };
  select.value = example.name;
  show(example.main);
  describe();
  keep();
  app.stop();
  app.clear();
  state.textContent = 'Press Run';
}

/// every file haro is given: the person's, and Softanza's library when the example loads it
async function allFiles() {
  keep();
  if (!work.softanza) return { ...work.files };
  if (!library) library = await (await fetch(new URL('softanza.json', BASE))).json();
  return { ...library, ...work.files };
}

/// a text file the program wrote is shown as a file of the work
function takeWritten(left) {
  const text = new TextDecoder('utf-8', { fatal: true });
  let added = false;
  for (const [path, data] of Object.entries(left)) {
    if (path.startsWith('softanza/') || work.files[path] !== undefined) continue;
    try { work.files[path] = text.decode(data); added = true; } catch { /* no text */ }
  }
  if (added) { show(work.current); keep(); }
}

async function run(kind) {
  asked = kind;
  worked = 0;
  since = null;
  marked = new Set();
  repaint();
  showPane('out', true);
  app.run(await allFiles(), kind === 'check' ? ['check', work.main] : [work.main]);
}

// ---- the panes: either can be hidden, the bar between them shares the width, and Maximise opens the workbench over the page

function showPane(which, on) {
  const cls = which === 'code' ? 'no-code' : 'no-out';
  const other = which === 'code' ? 'no-out' : 'no-code';
  bench.classList.toggle(cls, !on);
  if (!on) bench.classList.remove(other); // one of the two is always shown
  codeToggle.setAttribute('aria-pressed', bench.classList.contains('no-code') ? 'false' : 'true');
  outToggle.setAttribute('aria-pressed', bench.classList.contains('no-out') ? 'false' : 'true');
  repaint();
}

function maximise(on) {
  bench.classList.toggle('max', on);
  shade.hidden = !on;
  document.documentElement.classList.toggle('bench-max', on);
  maxButton.setAttribute('aria-pressed', on ? 'true' : 'false');
  maxButton.setAttribute('aria-label', on ? 'Close the large workbench' : 'Maximise the workbench');
  maxButton.title = on ? 'Close (Escape)' : 'Maximise';
  if (on) bench.setAttribute('role', 'dialog'); else bench.removeAttribute('role');
  repaint();
}

function share(percent) {
  cols.style.setProperty('--split', Math.min(80, Math.max(20, percent)) + '%');
  repaint();
}

split.addEventListener('pointerdown', (ev) => {
  split.setPointerCapture(ev.pointerId);
  const move = (e) => {
    const box = cols.getBoundingClientRect();
    share(((e.clientX - box.left) / box.width) * 100);
  };
  const up = () => {
    split.removeEventListener('pointermove', move);
    split.removeEventListener('pointerup', up);
    split.removeEventListener('pointercancel', up);
  };
  split.addEventListener('pointermove', move);
  split.addEventListener('pointerup', up);
  split.addEventListener('pointercancel', up);
  ev.preventDefault();
});
split.addEventListener('keydown', (ev) => {
  if (ev.key !== 'ArrowLeft' && ev.key !== 'ArrowRight') return;
  const now = parseFloat(getComputedStyle(cols).getPropertyValue('--split')) || 60;
  share(now + (ev.key === 'ArrowLeft' ? -4 : 4));
  ev.preventDefault();
});

$('bench-run').addEventListener('click', () => run('run'));
$('bench-check').addEventListener('click', () => run('check'));
$('bench-stop').addEventListener('click', () => app.stop());
codeToggle.addEventListener('click', () => showPane('code', bench.classList.contains('no-code')));
outToggle.addEventListener('click', () => showPane('out', bench.classList.contains('no-out')));
maxButton.addEventListener('click', () => maximise(!bench.classList.contains('max')));
shade.addEventListener('click', () => maximise(false));
$('bench-close').addEventListener('click', () => maximise(false));
addEventListener('keydown', (ev) => {
  if (ev.key === 'Escape' && bench.classList.contains('max')) maximise(false);
});
$('bench-format').addEventListener('click', async () => {
  if (!work.current.endsWith('.haro')) return;
  state.textContent = 'Formatting…';
  const got = await haroOnce({ base: BASE, files: await allFiles(), args: ['fmt', work.current] });
  if (got.code === 0 && got.out) { code.value = got.out; keep(); repaint(); state.textContent = 'Formatted'; } else {
    app.clear();
    app.print(got.out || 'haro fmt gave no text\n', 'haro-err');
    state.textContent = 'Left as it is: see the output';
  }
});
$('bench-save').addEventListener('click', async () => {
  const files = await allFiles();
  const title = work.main.replace(/\.haro$/, '');
  const page = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title}</title>
<style>body{font:18px/1.5 system-ui,sans-serif;max-width:900px;margin:32px auto;padding:0 20px}</style>
</head>
<body>
<div id="app"></div>
<script type="module">
// A Haro program as a web page. Haro itself is loaded from ${BASE}
import { HaroApp } from ${JSON.stringify(BASE + 'haro-app.js')};
const files = ${JSON.stringify(files).replace(/<\/script/gi, '<\\/script')};
new HaroApp(document.getElementById('app')).run(files, [${JSON.stringify(work.main)}]);
<\/script>
</body>
</html>
`;
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([page], { type: 'text/html' }));
  link.download = title + '.html';
  link.click();
  URL.revokeObjectURL(link.href);
});

select.addEventListener('change', () => {
  const example = examples.find((e) => e.name === select.value);
  if (example) open(example);
});
code.addEventListener('input', () => { marked = new Set(); keep(); repaint(); place(); });
code.addEventListener('scroll', follow);
for (const what of ['keyup', 'click', 'select', 'focus']) code.addEventListener(what, place);
code.addEventListener('keydown', (ev) => {
  if (ev.key === 'Tab' && !ev.ctrlKey && !ev.altKey && !ev.metaKey) {
    ev.preventDefault();
    code.setRangeText('\t', code.selectionStart, code.selectionEnd, 'end');
    keep();
    repaint();
  } else if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey)) {
    ev.preventDefault();
    run('run');
  }
});
// the editor's box changes when a pane is hidden, the bar is dragged, the corner is pulled or the window changes
let again = 0;
new ResizeObserver(() => { cancelAnimationFrame(again); again = requestAnimationFrame(repaint); }).observe(code);

examples = await (await fetch(new URL('examples.json', BASE))).json();
const groups = new Map();
for (const example of examples) {
  if (!groups.has(example.group)) {
    const group = document.createElement('optgroup');
    group.label = example.group;
    groups.set(example.group, group);
    select.append(group);
  }
  const option = document.createElement('option');
  option.value = example.name;
  option.textContent = example.title;
  groups.get(example.group).append(option);
}
let kept = null;
try { kept = JSON.parse(localStorage.getItem(KEEP)); } catch { kept = null; }
if (kept && kept.files && kept.files[kept.current] !== undefined && examples.some((e) => e.name === kept.name)) {
  work = kept;
  select.value = work.name;
  show(work.current);
  describe();
  state.textContent = 'Press Run';
} else open(examples.find((e) => e.name === 'agent') || examples[0]);
try { version = (await (await fetch(new URL('BUILD.json', BASE))).json()).version; } catch { version = ''; }
place();
bench.dataset.ready = 'yes';
