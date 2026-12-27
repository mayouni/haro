// Haro in a web page (v0.100, D128): the host of haro.wasm that a page, a worker or Node runs.
//
// haro.wasm asks its host for WASI alone. This file gives it that -- one folder held in memory, the vendored shim
// (@bjorn3/browser_wasi_shim 0.4.2, ../vendor/browser_wasi_shim) -- and three things a page adds, which haro.wasm asks for only
// when the host says it is one (HARO_PAGE in the environment; vm/src/page.zig has the whole account):
//
//   a page    WebWait(tHtml) shows a page and waits for its form. haro writes .haro/page.html and ends its turn; the host shows
//             it (onPage), and the form sent back is given with form(), as a browser writes one: "name=value&name=value".
//   a line    give and FGets wait for a line. The host gives one with line(), and says the input is over with endInput().
//   a start   a program that loads a language's declaration needs the forge run. haro writes .haro/start.txt and ends its turn;
//             the host runs it in a second haro on the same folder and starts the program again.
//
//   const haro = new Haro({ module, files, forge, onOut, onErr, onPage, onWait });
//   const code = await haro.run(['main.haro']);        // ends when the program ends
//   haro.form('who=Ada');  haro.line('Ada');  haro.endInput();  haro.stop();
//   haro.files()                                        // the folder as the program left it: Map of path -> Uint8Array
import { WASI, WASIProcExit, File, Directory, OpenFile, PreopenDirectory, ConsoleStdout, Fd, wasi as defs } from '../vendor/browser_wasi_shim/index.js';

const enc = new TextEncoder();
const dec = new TextDecoder();
const WAIT = { none: 0, page: 1, line: 2, start: 3 };
const HIDDEN = ['.haro', '.haro-cache'];

/// What the visitor types, as the standard input: a read finds a line, or nothing yet (EAGAIN, and haro ends its turn), or the end.
class TypedInput extends Fd {
  constructor() { super(); this.chunks = []; this.ended = false; }
  fd_fdstat_get() { return { ret: 0, fdstat: new defs.Fdstat(defs.FILETYPE_CHARACTER_DEVICE, 0) }; }
  fd_read(size) {
    if (this.chunks.length === 0) return { ret: this.ended ? 0 : defs.ERRNO_AGAIN, data: new Uint8Array(0) };
    const first = this.chunks[0];
    if (first.length <= size) { this.chunks.shift(); return { ret: 0, data: first }; }
    this.chunks[0] = first.subarray(size);
    return { ret: 0, data: first.subarray(0, size) };
  }
}

function bytes(v) { return typeof v === 'string' ? enc.encode(v) : v; }

export class Haro {
  /// module: a WebAssembly.Module of haro.wasm. files: Map or object, path -> text or bytes. forge: async () => Map or object of
  /// the forge's files (name -> text), asked for once, when a program loads a declaration. env: more variables ("NAME=value").
  constructor(opts) {
    this.opts = opts;
    this.root = new Map();
    const given = opts.files instanceof Map ? opts.files : new Map(Object.entries(opts.files || {}));
    for (const [path, v] of given) this.write(path, bytes(v));
    this.input = new TypedInput();
    this.children = 0;
    this.pending = null;
    this.stopped = false;
    this.forms = [];
  }

  // ---- the folder
  dirOf(parts, make) {
    let dir = this.root;
    for (const part of parts) {
      let next = dir.get(part);
      if (!(next instanceof Directory)) {
        if (!make) return null;
        next = new Directory(new Map());
        dir.set(part, next);
      }
      dir = next.contents;
    }
    return dir;
  }
  write(path, data) {
    const parts = path.split('/').filter((p) => p && p !== '.');
    const name = parts.pop();
    this.dirOf(parts, true).set(name, new File(data));
  }
  read(path) {
    const parts = path.split('/').filter((p) => p && p !== '.');
    const name = parts.pop();
    const dir = this.dirOf(parts, false);
    const f = dir && dir.get(name);
    return f instanceof File ? f.data : null;
  }
  remove(path) {
    const parts = path.split('/').filter((p) => p && p !== '.');
    const name = parts.pop();
    const dir = this.dirOf(parts, false);
    if (dir) dir.delete(name);
  }
  /// every file of the folder, the host's own two folders left out
  files() {
    const out = new Map();
    const walk = (dir, at) => {
      for (const [name, node] of dir) {
        if (at === '' && HIDDEN.includes(name)) continue;
        if (node instanceof Directory) walk(node.contents, at + name + '/');
        else out.set(at + name, node.data);
      }
    };
    walk(this.root, '');
    return out;
  }

  // ---- what the visitor gives
  form(body) { this.forms.push(body); this.wake(); }
  line(text) { this.input.chunks.push(enc.encode(text + '\n')); this.wake(); }
  endInput() { this.input.ended = true; this.wake(); }
  stop() { this.stopped = true; this.wake(); }
  wake() { if (this.pending) { const go = this.pending; this.pending = null; go(); } }
  until(ready) {
    return new Promise((done) => {
      const look = () => { if (this.stopped || ready()) done(); else this.pending = look; };
      look();
    });
  }

  // ---- one haro
  async instance(args, stdin, out, err) {
    const env = ['HARO_CACHE=.haro-cache', 'HARO_HOME=.haro/forge', 'HARO_PAGE=1',
      `HARO_UTC_OFFSET=${-new Date().getTimezoneOffset()}`, ...(this.opts.env || [])];
    const fds = [stdin, new ConsoleStdout(out), new ConsoleStdout(err), new PreopenDirectory('.', this.root)];
    const wasi = new WASI(['haro', ...args], env, fds, { debug: false });
    const inst = await WebAssembly.instantiate(this.opts.module, { wasi_snapshot_preview1: wasi.wasiImport });
    wasi.inst = inst;
    return inst;
  }
  turn(inst, name) {
    let code = 0;
    try { inst.exports[name](); } catch (e) { if (e instanceof WASIProcExit) code = e.code; else throw e; }
    return { code, wait: inst.exports.haro_waiting ? inst.exports.haro_waiting() : 0 };
  }

  /// the forge's files, put in the folder once: before the first start when the program needs them (needsForge)
  async forgeFiles() {
    if (this.read('.haro/forge/forge.haro') || !this.opts.forge) return;
    const got = await this.opts.forge();
    const map = got instanceof Map ? got : new Map(Object.entries(got));
    for (const [name, text] of map) this.write('.haro/forge/' + name, bytes(text));
  }
  /// Does the program need the forge's folder before it starts? It does when one of its files is a declaration, and when it
  /// loads a file its own folder does not hold: Haro's standard languages (doors.haro) stand in the forge's folder.
  needsForge() {
    const files = this.files();
    const names = new Set([...files.keys()].map((path) => path.split('/').pop()));
    for (const [path, data] of files) {
      if (!path.endsWith('.haro')) continue;
      const text = dec.decode(data);
      if (/^(?:\s|#[^\n]*\n|--[^\n]*\n)*DEFINE\s/.test(text.slice(0, 4096))) return true;
      for (const m of text.matchAll(/^[ \t]*load[ \t]+["'`]([^"'`\n]+)["'`]/gm)) {
        if (!names.has(m[1].split('/').pop())) return true;
      }
    }
    return false;
  }

  /// A program haro asked for: run to its end on the same folder, its output written where haro will read it.
  async startAsked() {
    const asked = dec.decode(this.read('.haro/start.txt') || new Uint8Array(0)).split('\n');
    this.remove('.haro/start.txt');
    const answer = asked.shift();
    if (!answer || asked.length === 0) throw new Error('haro asked for a program and named none');
    await this.forgeFiles();
    this.children += 1;
    const said = [];
    const none = new TypedInput();
    none.ended = true;
    const inst = await this.instance(asked, none, (b) => said.push(b.slice()), (b) => said.push(b.slice()));
    const { wait } = this.turn(inst, '_start');
    if (wait !== WAIT.none) throw new Error('a program haro started waits, and no one answers it: ' + asked.join(' '));
    let n = 0;
    for (const b of said) n += b.length;
    const all = new Uint8Array(n);
    n = 0;
    for (const b of said) { all.set(b, n); n += b.length; }
    this.write(answer, all);
    return answer;
  }

  showPage() {
    const page = this.read('.haro/page.html');
    if (page === null) return;
    this.remove('.haro/page.html');
    if (this.opts.onPage) this.opts.onPage(dec.decode(page));
  }

  /// Run haro with these arguments to its end; answers its exit code. A program that waits is answered by form(), line() and
  /// endInput(), called before or while it runs. stop() ends the wait: the answer is then null.
  async run(args) {
    const out = this.opts.onOut || (() => {});
    const err = this.opts.onErr || out;
    if (this.needsForge()) await this.forgeFiles();
    let last = '';
    for (let starts = 0; ; starts += 1) {
      if (starts > 64) throw new Error('haro asks for the same program again and again: ' + last);
      const inst = await this.instance(args, this.input, out, err);
      let { code, wait } = this.turn(inst, '_start');
      for (;;) {
        this.showPage();
        if (wait === WAIT.none) return code;
        if (wait === WAIT.start) break;
        if (this.opts.onWait) this.opts.onWait(wait === WAIT.page ? 'page' : 'line');
        if (wait === WAIT.page) {
          await this.until(() => this.forms.length > 0);
          if (this.stopped) return null;
          this.write('.haro/form.txt', enc.encode(this.forms.shift()));
        } else {
          await this.until(() => this.input.chunks.length > 0 || this.input.ended);
          if (this.stopped) return null;
        }
        ({ code, wait } = this.turn(inst, 'haro_resume'));
      }
      const answer = await this.startAsked();
      if (answer === last) throw new Error('the program haro started left no answer: ' + answer);
      last = answer;
    }
  }
}

/// haro.wasm compiled, from a URL (a page) or from its bytes.
export async function haroModule(from) {
  if (from instanceof WebAssembly.Module) return from;
  if (from instanceof Uint8Array || from instanceof ArrayBuffer) return WebAssembly.compile(from);
  // as it arrives where the server names its type, from its bytes where it does not
  const got = await fetch(from);
  try { return await WebAssembly.compileStreaming(got.clone()); } catch { return WebAssembly.compile(await got.arrayBuffer()); }
}
