// haro.wasm under the shim a browser page uses (@bjorn3/browser_wasi_shim 0.4.2, vm/vendor/browser_wasi_shim; tarball sha256
// 9c0281520d0e99f027ec7c1c79b4036c0f8168ed9bf98aba19db4737a1333782): the folder is read from disk into memory, preopened as
// "." -- nothing on disk is touched; stdin is the bytes this process is given; stdout and stderr are written as they come.
//   node run.mjs <haro.wasm> <folder> <program.haro> [args...]
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { argv, exit, stdout, stderr } from 'node:process';
import { WASI, File, OpenFile, PreopenDirectory, Directory, ConsoleStdout } from '../vendor/browser_wasi_shim/index.js';

const [wasmPath, folder, ...rest] = argv.slice(2);

function load(dir) {
  const m = new Map();
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    const st = statSync(p);
    if (st.isDirectory()) m.set(name, new Directory(load(p)));
    else m.set(name, new File(readFileSync(p)));
  }
  return m;
}

let input = new Uint8Array(0);
try { input = readFileSync(0); } catch { /* no stdin */ }

const fds = [
  new OpenFile(new File(input)),
  new ConsoleStdout((b) => stdout.write(b)),
  new ConsoleStdout((b) => stderr.write(b)),
  new PreopenDirectory('.', load(folder)),
];
// the person's offset from UTC, in minutes east, as a page gives it: WASI has no time zone (main.zig utcOffsetSeconds)
const env = ['HARO_CACHE=.haro-cache', `HARO_UTC_OFFSET=${-new Date().getTimezoneOffset()}`];
if (process.env.HARO_IMAGE) env.push('HARO_IMAGE=1');
// a plant's number, for the courts that switch a protection off (spike/v100/plants.py)
if (process.env.HARO_PLANT) env.push(`HARO_PLANT=${process.env.HARO_PLANT}`);
const wasi = new WASI(['haro', ...rest], env, fds, { debug: false });
const inst = await WebAssembly.instantiate(await WebAssembly.compile(readFileSync(wasmPath)), {
  wasi_snapshot_preview1: wasi.wasiImport,
});
let code = 0;
try { code = wasi.start(inst); } catch (e) { stderr.write(String(e) + '\n'); code = 99; }
exit(code);
