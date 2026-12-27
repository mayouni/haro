// A Haro program in a web page (v0.100, D128): what a page needs to run one and show it.
//
//   <div id="app"></div>
//   <script type="module">
//     import { HaroApp } from 'https://mayouni.github.io/haro/assets/web/haro-app.js';
//     const app = new HaroApp(document.getElementById('app'));
//     app.run({ 'main.haro': 'print "hello"\n' }, ['main.haro']);
//   </script>
//
// The program runs in a worker (haro-worker.js). What it prints is shown as text; a page it shows with WebWait or WebBye is
// shown in a frame, and the form its visitor sends goes back to the program; a line it asks for with give is typed in a field.
// The frame is sandboxed: the program's page runs apart from the page that holds it, and reaches it by one message alone.
//
// Everything is found beside this file: haro-worker.js, haro-web.js, haro.wasm, forge.json. `base` names another place.
const HERE = new URL('.', import.meta.url).href;

// Put in every page a program shows: a form's sending is given to the page that holds the frame, as a browser would send it.
const FORM_SCRIPT = `<script>
addEventListener('submit', function (ev) {
  ev.preventDefault();
  var data = ev.submitter ? new FormData(ev.target, ev.submitter) : new FormData(ev.target);
  var pairs = [];
  data.forEach(function (value, name) { if (typeof value === 'string') pairs.push([name, value]); });
  parent.postMessage({ haroForm: new URLSearchParams(pairs).toString() }, '*');
}, true);
<\/script>`;

// How a program is shown where the page says nothing about it. Each rule is of the lowest weight, so a page's own style wins.
const STYLE = `
:where(.haro-page){display:block;width:100%;min-height:260px;border:1px solid #bbb;border-radius:8px;background:#fff}
:where(.haro-out){margin:12px 0 0;padding:12px 14px;min-height:3em;max-height:60vh;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;font:16px/1.5 ui-monospace,Consolas,monospace;background:#10262c;color:#f1ead9;border-radius:8px}
:where(.haro-err){color:#ffc9a8}
:where(.haro-typed){color:#9fc3c8}
:where(.haro-ask){display:flex;gap:8px;margin-top:8px}
:where(.haro-field){flex:1;font:16px/1.4 ui-monospace,Consolas,monospace;padding:6px 10px}
.haro-ask[hidden]{display:none}
`;

function ensureStyle() {
  if (document.getElementById('haro-app-style')) return;
  const style = document.createElement('style');
  style.id = 'haro-app-style';
  style.textContent = STYLE;
  document.head.prepend(style);
}

/// A worker whose script may stand on another site than the page: a module that imports it.
function makeWorker(base) {
  const url = new URL('haro-worker.js', base).href;
  if (new URL(url).origin === location.origin) return new Worker(url, { type: 'module' });
  const blob = new Blob([`import ${JSON.stringify(url)};`], { type: 'text/javascript' });
  return new Worker(URL.createObjectURL(blob), { type: 'module' });
}

/// Run haro once, to its end, with nothing shown: its exit code, what it printed and the files it left. A program that waits
/// for its visitor is ended there, and the code is null.
export function haroOnce({ base = HERE, wasm = 'haro.wasm', files, args }) {
  return new Promise((done) => {
    const worker = makeWorker(base);
    let out = '';
    const end = (code, left) => { worker.terminate(); done({ code, out, files: left || null }); };
    worker.onmessage = (ev) => {
      const m = ev.data;
      if (m.type === 'out' || m.type === 'err') out += m.text;
      else if (m.type === 'exit') end(m.code, m.files);
      else if (m.type === 'fault') { out += m.text + '\n'; end(null); } else if (m.type === 'wait') end(null);
    };
    worker.onerror = (ev) => { out += String(ev.message || 'the worker could not be started') + '\n'; end(null); };
    worker.postMessage({ type: 'run', wasm: new URL(wasm, base).href, forge: new URL('forge.json', base).href, files, args });
  });
}

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

export class HaroApp {
  /// mount: the element the program is shown in. opts.base: where haro's files are. opts.wasm: the module's name there
  /// (haro.wasm). opts.onExit(code, files), opts.onState(state): 'running', 'waits for a page', 'waits for a line', 'ended', 'stopped'.
  constructor(mount, opts = {}) {
    this.opts = opts;
    this.base = opts.base || HERE;
    this.worker = null;
    ensureStyle();
    this.out = el('pre', 'haro-out');
    this.out.setAttribute('aria-live', 'polite');
    this.ask = el('form', 'haro-ask');
    this.ask.hidden = true;
    this.field = el('input', 'haro-field');
    this.field.setAttribute('aria-label', 'A line for the program');
    this.field.autocomplete = 'off';
    const send = el('button', 'haro-send', 'Send');
    send.type = 'submit';
    this.over = el('button', 'haro-over', 'End of input');
    this.over.type = 'button';
    this.ask.append(this.field, send, this.over);
    // the frame of the page a program shows is made when a page is shown (showPage): a frame kept hidden and shown later
    // loaded its page and painted nothing
    this.frame = null;
    this.mount = mount;
    mount.append(this.out, this.ask);
    this.ask.addEventListener('submit', (ev) => {
      ev.preventDefault();
      this.print(this.field.value + '\n', 'haro-typed');
      this.post({ type: 'line', text: this.field.value });
      this.field.value = '';
      this.ask.hidden = true;
      this.waits = null;
      this.state('running');
    });
    this.over.addEventListener('click', () => {
      this.post({ type: 'end' });
      this.ask.hidden = true;
      this.waits = null;
      this.state('running');
    });
    addEventListener('message', (ev) => {
      if (!this.frame || ev.source !== this.frame.contentWindow || !ev.data || typeof ev.data.haroForm !== 'string') return;
      if (this.waits !== 'page') return;
      this.waits = null;
      this.state('running');
      this.post({ type: 'form', body: ev.data.haroForm });
    });
  }

  post(message) { if (this.worker) this.worker.postMessage(message); }
  state(text) { if (this.opts.onState) this.opts.onState(text); }
  print(text, cls) {
    const span = el('span', cls || '', text);
    this.out.append(span);
    this.out.scrollTop = this.out.scrollHeight;
  }
  clear() {
    this.out.textContent = '';
    if (this.frame) this.frame.remove();
    this.frame = null;
    this.ask.hidden = true;
  }

  /// The page a program shows, in a sandboxed frame made for it: it takes the place of the page before it.
  showPage(html) {
    const frame = el('iframe', 'haro-page');
    frame.setAttribute('sandbox', 'allow-scripts allow-forms');
    frame.title = 'The page the program shows';
    // opts.pageHead: what the holding page puts before a program's page, such as the look of its scroll bar
    frame.srcdoc = FORM_SCRIPT + (this.opts.pageHead || '') + html;
    if (this.frame) this.frame.replaceWith(frame); else this.mount.prepend(frame);
    this.frame = frame;
  }

  /// Run haro with `args` on `files` (path -> text or bytes). A program that still runs is stopped first.
  run(files, args, env) {
    this.stop();
    this.clear();
    this.worker = makeWorker(this.base);
    this.waits = null;
    this.worker.onmessage = (ev) => {
      const m = ev.data;
      if (m.type === 'out') this.print(m.text);
      else if (m.type === 'err') this.print(m.text, 'haro-err');
      else if (m.type === 'page') this.showPage(m.html);
      else if (m.type === 'wait') {
        this.waits = m.kind;
        if (m.kind === 'line') { this.ask.hidden = false; this.field.focus(); }
        this.state(m.kind === 'page' ? 'waits for a page' : 'waits for a line');
      } else if (m.type === 'exit') {
        this.end();
        this.state('ended');
        if (this.opts.onExit) this.opts.onExit(m.code, m.files);
      } else if (m.type === 'fault') {
        this.print(m.text + '\n', 'haro-err');
        this.end();
        this.state('ended');
        if (this.opts.onExit) this.opts.onExit(null, null);
      }
    };
    this.worker.onerror = (ev) => {
      this.print(String(ev.message || 'the worker could not be started') + '\n', 'haro-err');
      this.end();
      this.state('ended');
      if (this.opts.onExit) this.opts.onExit(null, null);
    };
    this.state('running');
    this.worker.postMessage({
      type: 'run',
      wasm: new URL(this.opts.wasm || 'haro.wasm', this.base).href,
      forge: new URL('forge.json', this.base).href,
      files,
      args,
      env: env || [],
    });
  }

  end() {
    if (this.worker) this.worker.terminate();
    this.worker = null;
    this.ask.hidden = true;
  }
  /// Stop the program where it stands.
  stop() {
    if (!this.worker) return;
    this.end();
    this.state('stopped');
  }
}
