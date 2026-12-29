// Puts the website together in dist/: the files from public/, the library that runs the model
// from node_modules, and the address of the website where a file has {{site}} in it.
import { cp, readdir, readFile, rm, writeFile } from "node:fs/promises";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = fileURLToPath(new URL("..", import.meta.url));
const from = join(here, "public");
const to = join(here, "dist");
// Vercel says which address the website gets.
const host = process.env.VERCEL_PROJECT_PRODUCTION_URL;
const site = host ? `https://${host}` : "http://localhost:3000";

await rm(to, { recursive: true, force: true });
await cp(from, to, { recursive: true });
for (const name of await readdir(to, { recursive: true })) {
  if (![".html", ".txt", ".xml"].includes(extname(name))) continue;
  const text = await readFile(join(to, name), "utf8");
  await writeFile(join(to, name), text.replaceAll("{{site}}", site));
}

for (const [source, name] of [
  ["esm/index.min.js", "index.js"],
  ["esm/single-thread/wllama.wasm", "single.wasm"],
  ["esm/multi-thread/wllama.wasm", "multi.wasm"],
  ["LICENCE", "LICENCE.txt"],
]) {
  await cp(join(here, "node_modules/@wllama/wllama", source), join(to, "vendor/wllama", name));
}
