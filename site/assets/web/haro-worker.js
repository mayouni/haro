// Haro in a web worker (v0.100, D128): a page's own thread stays free while a program runs, and stopping a program is ending
// its worker. The page sends messages and receives messages; haro-app.js does both for a page that wants no detail.
//
//   to the worker    { type: 'run', wasm: url, forge: url, files: { path: text or bytes }, args: ['main.haro'], env: [] }
//                    { type: 'form', body: 'name=value&name=value' }   { type: 'line', text }   { type: 'end' }
//   from the worker  { type: 'out', text }   { type: 'err', text }   { type: 'page', html }   { type: 'wait', kind: 'page' | 'line' }
//                    { type: 'exit', code, files: { path: bytes } }    { type: 'fault', text }
import { Haro, haroModule } from './haro-web.js';

let haro = null;
const modules = new Map();

self.onmessage = async (ev) => {
  const m = ev.data;
  if (m.type === 'form') return haro && haro.form(m.body);
  if (m.type === 'line') return haro && haro.line(m.text);
  if (m.type === 'end') return haro && haro.endInput();
  if (m.type !== 'run') return undefined;
  try {
    if (!modules.has(m.wasm)) modules.set(m.wasm, await haroModule(m.wasm));
    const outText = new TextDecoder();
    const errText = new TextDecoder();
    haro = new Haro({
      module: modules.get(m.wasm),
      files: m.files,
      env: m.env || [],
      forge: async () => (await fetch(m.forge)).json(),
      onOut: (b) => self.postMessage({ type: 'out', text: outText.decode(b, { stream: true }) }),
      onErr: (b) => self.postMessage({ type: 'err', text: errText.decode(b, { stream: true }) }),
      onPage: (html) => self.postMessage({ type: 'page', html }),
      onWait: (kind) => self.postMessage({ type: 'wait', kind }),
    });
    const code = await haro.run(m.args);
    self.postMessage({ type: 'exit', code, files: Object.fromEntries(haro.files()) });
  } catch (e) {
    self.postMessage({ type: 'fault', text: String(e && e.message ? e.message : e) });
  }
  return undefined;
};
