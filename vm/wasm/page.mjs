// haro.wasm held as a page holds it (haro-web.js), from Node: a job played to its end, with a visitor's answers given when the
// program waits for them. The court of v0.100 runs its cases with this, and a person can too.
//
//   node page.mjs <haro.wasm> <folder> <job.json>
//
// The job: { "args": ["main.haro"], "answers": [{"form": "who=Ada"}, {"line": "Ada"}, {"end": true}], "forge": "<folder of the
// forge's files>", "env": ["NAME=value"], "runs": 1 }. An answer may carry "times": n. The folder is read into memory; nothing on disk
// is written. What is printed is one JSON object: for each run its exit code, output, the pages shown, what was printed before
// each wait, and the files the folder holds at the end; and how many programs the host started for haro.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { argv, stdout } from 'node:process';
import { Haro } from './haro-web.js';

const [wasmPath, folder, jobPath] = argv.slice(2);
const job = JSON.parse(readFileSync(jobPath, 'utf8'));
const dec = new TextDecoder();

function load(dir, at, into) {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) load(p, at + name + '/', into);
    else into.set(at + name, new Uint8Array(readFileSync(p)));
  }
  return into;
}

const module = await WebAssembly.compile(readFileSync(wasmPath));
let files = load(folder, '', new Map());
let kept = null;
const result = { runs: [], children: 0 };

for (let n = 0; n < (job.runs || 1); n += 1) {
  const answers = [];
  for (const a of job.answers || []) for (let k = 0; k < (a.times || 1); k += 1) answers.push(a);
  const chunks = [];
  const run = { code: null, out: '', pages: [], seen: [], waits: 0, error: null };
  const said = () => dec.decode(Buffer.concat(chunks));
  const haro = new Haro({
    module,
    files,
    env: job.env || [],
    forge: async () => (job.forge ? load(job.forge, '', new Map()) : new Map()),
    onOut: (b) => chunks.push(Buffer.from(b)),
    onPage: (html) => run.pages.push(html),
    onWait: (kind) => {
      run.waits += 1;
      run.seen.push(said());
      const a = answers.shift();
      if (a === undefined) {
        run.error = `the program waits for a ${kind} and no answer is left`;
        haro.stop();
      } else if (kind === 'page' && a.form !== undefined) haro.form(a.form);
      else if (kind === 'line' && a.line !== undefined) haro.line(a.line);
      else if (kind === 'line' && a.end) haro.endInput();
      else {
        run.error = `the program waits for a ${kind} and the next answer is ${JSON.stringify(a)}`;
        haro.stop();
      }
    },
  });
  if (kept) haro.root = kept;
  try {
    run.code = await haro.run(job.args);
  } catch (e) {
    run.error = String(e && e.stack ? e.stack : e);
  }
  run.out = said();
  if (answers.length && !run.error) run.error = `${answers.length} answer(s) were never asked for`;
  run.files = [...haro.files().keys()].sort();
  result.children += haro.children;
  result.runs.push(run);
  kept = haro.root;
  files = new Map();
}
stdout.write(JSON.stringify(result) + '\n');
