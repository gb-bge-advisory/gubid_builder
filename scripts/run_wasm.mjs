// Run a WASI program: node scripts/run_wasm.mjs PROGRAM [ARGUMENTS...]
// The program sees the current directory as "/", where relative paths start.
import { readFile } from "node:fs/promises";
import { WASI } from "node:wasi";

const [program, ...rest] = process.argv.slice(2);
if (!program) {
  console.error("usage: node run_wasm.mjs PROGRAM [ARGUMENTS...]");
  process.exit(2);
}
const wasi = new WASI({
  version: "preview1",
  args: [program, ...rest],
  env: process.env,
  preopens: { "/": process.cwd() },
  returnOnExit: true,
});
const module = await WebAssembly.compile(await readFile(program));
const instance = await WebAssembly.instantiate(module, wasi.getImportObject());
process.exitCode = wasi.start(instance);
