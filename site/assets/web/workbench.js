// Haro's workbench: a program written in the page, run by haro.wasm in the page (haro-app.js). Nothing leaves the browser.
import { HaroApp, haroOnce } from './haro-app.js';

const BASE = new URL('.', import.meta.url).href;
const KEEP = 'haro-workbench-1';
const $ = (id) => document.getElementById(id);
const select = $('bench-example');
const tabs = $('bench-files');
const code = $('bench-code');
const state = $('bench-state');
const note = $('bench-note');

let examples = [];
let library = null; // Softanza's core library, fetched when an example loads it
let work = { name: '', main: 'main.haro', files: {}, softanza: false, current: 'main.haro' };

const app = new HaroApp($('bench-out'), {
  base: BASE,
  onState: (text) => { state.textContent = text; },
  onExit: (exit, left) => {
    if (exit !== null) state.textContent = 'ended with ' + exit;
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
  const add = document.createElement('button');
  add.type = 'button';
  add.textContent = '+ file';
  add.addEventListener('click', () => {
    const given = prompt('The name of the new file', 'notes.haro');
    if (!given || work.files[given] !== undefined) return;
    keep();
    work.files[given] = '';
    show(given);
    keep();
  });
  tabs.append(add);
  note.textContent = work.softanza ? "This example also loads Softanza's core library, whose files are added when it runs." : '';
}

function open(example) {
  work = { name: example.name, main: example.main, files: { ...example.files }, softanza: !!example.softanza, current: example.main };
  select.value = example.name;
  show(example.main);
  keep();
  app.clear();
  state.textContent = '';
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

async function run(args) {
  app.run(await allFiles(), args);
}

$('bench-run').addEventListener('click', () => run([work.main]));
$('bench-check').addEventListener('click', () => run(['check', work.main]));
$('bench-stop').addEventListener('click', () => app.stop());
$('bench-format').addEventListener('click', async () => {
  if (!work.current.endsWith('.haro')) return;
  state.textContent = 'formatting';
  const got = await haroOnce({ base: BASE, files: await allFiles(), args: ['fmt', work.current] });
  if (got.code === 0 && got.out) { code.value = got.out; keep(); state.textContent = 'formatted'; } else {
    app.clear();
    app.print(got.out || 'haro fmt gave no text\n', 'haro-err');
    state.textContent = 'left as it is';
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
code.addEventListener('input', keep);
code.addEventListener('keydown', (ev) => {
  if (ev.key === 'Tab' && !ev.ctrlKey && !ev.altKey && !ev.metaKey) {
    ev.preventDefault();
    code.setRangeText('\t', code.selectionStart, code.selectionEnd, 'end');
    keep();
  } else if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey)) {
    ev.preventDefault();
    run([work.main]);
  }
});

examples = await (await fetch(new URL('examples.json', BASE))).json();
for (const example of examples) {
  const option = document.createElement('option');
  option.value = example.name;
  option.textContent = example.title;
  select.append(option);
}
let kept = null;
try { kept = JSON.parse(localStorage.getItem(KEEP)); } catch { kept = null; }
if (kept && kept.files && kept.files[kept.current] !== undefined) {
  work = kept;
  select.value = work.name;
  show(work.current);
} else open(examples[0]);
$('haro-bench').dataset.ready = 'yes';
