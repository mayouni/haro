// Haro in a browser, for away.py: many small tasks, each run on one haro.wasm under the shim a page uses, its folder in memory. It judges nothing.
//   node web.mjs <haro.wasm> <tasks.json> <answers.json> <lanes>
// A task is what boards.py gives a board: its files, and steps that run haro, change a file, or list what is kept. A run that does not end is stopped
// with the thread it runs in.
import { readFileSync, writeFileSync } from 'node:fs';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';
import { WASI, File, OpenFile, PreopenDirectory, Directory, ConsoleStdout } from '../../../vm/vendor/browser_wasi_shim/index.js';

const b64 = (b) => Buffer.from(b).toString('base64');
const bytes = (t) => new Uint8Array(Buffer.from(t, 'base64'));

if (isMainThread) {
  const [wasm, tasks, answers, lanes] = process.argv.slice(2);
  const module = new WebAssembly.Module(readFileSync(wasm));
  const { blobs, items } = JSON.parse(readFileSync(tasks, 'utf-8'));
  const said = new Array(items.length);
  let next = 0;
  const lane = () => new Promise((done) => {
    let worker, clock, at;
    const give = () => {
      clearTimeout(clock);
      if (next === items.length) { worker.terminate(); done(); return; }
      at = next++;
      clock = setTimeout(() => {
        said[at] = { said: [...(said[at]?.said ?? []), ['', '', 'no end']], files: {} };
        worker.terminate();
        start();
      }, items[at].limit);
      worker.postMessage([at, items[at]]);
    };
    const start = () => {
      worker = new Worker(new URL(import.meta.url), { workerData: { module, blobs }, resourceLimits: { stackSizeMb: 64, maxOldGenerationSizeMb: 512 } });
      worker.on('message', ([i, a, whole]) => { said[i] = a; if (whole) give(); });
      worker.on('error', (e) => { said[at] = { said: [['', b64(Buffer.from('the thread ended: ' + e)), 97]], files: {} }; clearTimeout(clock); start(); });
      give();
    };
    start();
  });
  await Promise.all(Array.from({ length: Number(lanes) }, lane));
  writeFileSync(answers, JSON.stringify(said));
} else {
  const { module, blobs } = workerData;
  const dirOf = (root, parts) => {
    let d = root;
    for (const p of parts) {
      let n = d.get(p);
      if (!(n instanceof Directory)) d.set(p, n = new Directory(new Map()));
      d = n.contents;
    }
    return d;
  };
  const put = (root, path, data) => {
    const parts = path.split('/').filter((p) => p && p !== '.');
    const name = parts.pop();
    dirOf(root, parts).set(name, new File(data));
  };
  const all = (d, at = '', out = new Map()) => {
    for (const [n, f] of d) if (f instanceof Directory) all(f.contents, at + n + '/', out); else out.set(at + n, f.data);
    return out;
  };
  const same = (a, b) => a.length === b.length && Buffer.compare(a, b) === 0;

  const run = (root, args, env, stdin) => {
    const out = [], err = [];
    const fds = [new OpenFile(new File(stdin)), new ConsoleStdout((b) => out.push(b.slice())), new ConsoleStdout((b) => err.push(b.slice())), new PreopenDirectory('.', root)];
    const wasi = new WASI(['haro', ...args], Object.entries(env).map(([k, v]) => k + '=' + v), fds, { debug: false });
    let code;
    try { code = wasi.start(new WebAssembly.Instance(module, { wasi_snapshot_preview1: wasi.wasiImport })); } catch (e) {
      // the module stopped without an ending of its own: what it broke on, not where, since two builds have their own places
      code = 99;
      err.push(Buffer.from('\n' + String(e)));
    }
    return [b64(Buffer.concat(out)), b64(Buffer.concat(err)), code];
  };

  parentPort.on('message', ([i, t]) => {
    const root = new Map(), a = { said: [], files: {} };
    for (const [n, b] of Object.entries(t.files)) put(root, n, bytes(blobs[b]));
    const before = new Map([...all(root)].map(([n, d]) => [n, d.slice()]));
    const kept = () => dirOf(root, ['.kept', 'images']);
    for (const s of t.steps) {
      const [what, x, y, z] = s;
      if (what === 'run') { a.said.push(run(root, x, { ...t.env, ...y }, bytes(z))); parentPort.postMessage([i, a, false]); }
      else if (what === 'write') put(root, x, bytes(y));
      else if (what === 'gone') { const p = x.split('/'); dirOf(root, p.slice(0, -1)).delete(p.at(-1)); }
      else if (what === 'put') put(root, '.kept/images/' + x, new Uint8Array(y));
      else if (what === 'courts') a.said.push([b64(Buffer.from([...dirOf(root, ['.kept', 'forged']).keys()].join('\n'))), b64(Buffer.from('courts')), 0]);
      else if (what === 'count') a.said.push([b64(Buffer.from([...kept().keys()].sort().join('\n'))), b64(Buffer.from('count')), 0]);
      else if (what === 'damage') {
        for (const [n, f] of kept()) {
          if (!n.endsWith(x)) continue;
          let d = f.data.slice();
          if (y === 'half') d = d.slice(0, d.length >> 1);
          else if (y === 'empty') d = new Uint8Array(0);
          else d[y === 'text' ? Buffer.from(d).indexOf(Buffer.from(z, 'base64')) : z] ^= 1;
          f.data = d;
        }
      } else throw new Error('no step is named ' + what);
    }
    const after = all(root);
    for (const n of new Set([...before.keys(), ...after.keys()])) {
      const d = after.get(n);
      if (d && before.has(n) && same(d, before.get(n))) continue;
      a.files[n] = d ? (d.length < 1 << 20 ? b64(d) : d.length) : null;
    }
    parentPort.postMessage([i, a, true]);
  });
}
