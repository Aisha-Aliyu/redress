import assert from "node:assert/strict";
import { test } from "node:test";
import { download } from "../public/src/download.js";

const FILE = { address: "https://example.com/model", bytes: 10 };
const WHOLE = Uint8Array.from({ length: FILE.bytes }, (_, place) => place);
const BUSY = -1;

/**
 * A server that sends a few bytes and then stops. Nothing else comes when the list is over.
 * @param {import("node:test").TestContext} t
 * @param {number[]} sizes how many bytes come each time
 */
function serve(t, sizes) {
  /** @type {(string | undefined)[]} */
  const asked = [];
  /** @type {number[]} */
  const pauses = [];
  t.mock.method(
    globalThis,
    "fetch",
    async (/** @type {string} */ _, /** @type {{ headers?: { Range: string } }} */ { headers }) => {
      const from = Number(headers?.Range.match(/\d+/)?.[0] ?? 0);
      const size = sizes[asked.length] ?? 0;
      asked.push(headers?.Range);
      if (size === BUSY) return new Response(null, { status: 503 });
      return new Response(WHOLE.slice(from, from + size), { status: headers ? 206 : 200 });
    },
  );
  t.mock.method(
    globalThis,
    "setTimeout",
    (/** @type {() => void} */ go, /** @type {number} */ time) => {
      pauses.push(time);
      queueMicrotask(go);
    },
  );
  return { asked, pauses };
}

/** @param {(loaded: number) => void} [onProgress] */
const load = async (onProgress = () => {}) =>
  new Uint8Array(await (await download(FILE, onProgress)).arrayBuffer());

test("after a lost connection, only the rest has to come", async (t) => {
  const { asked, pauses } = serve(t, [4, BUSY, 6]);
  /** @type {number[]} */
  const progress = [];
  assert.deepEqual(await load((loaded) => progress.push(loaded)), WHOLE);
  assert.deepEqual(asked, [undefined, "bytes=4-", "bytes=4-"]);
  assert.deepEqual(progress, [4, 10]);
  assert.deepEqual(pauses, [1000, 2000]);
});

test("a bad connection may break many times, as long as something comes", async (t) => {
  const { pauses } = serve(t, Array(FILE.bytes).fill(1));
  assert.deepEqual(await load(), WHOLE);
  assert.deepEqual(pauses, Array(FILE.bytes - 1).fill(1000));
});

test("it gives up when nothing comes anymore", async (t) => {
  const { asked, pauses } = serve(t, [4]);
  await assert.rejects(load(), /stopped in the middle/);
  assert.equal(asked.length, 6);
  assert.deepEqual(pauses, [1000, 2000, 3000, 4000, 5000]);
});

test("a busy server is the reason that a visitor can look up", async (t) => {
  serve(t, Array(6).fill(BUSY));
  await assert.rejects(load(), /answered with 503/);
});

test("a file with the wrong size isn't the model", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response(new Uint8Array(12)));
  await assert.rejects(load(), /12 bytes instead of 10/);
});

test("the next visit takes it from the browser, and an old version makes room", async (t) => {
  /** @type {Map<string, Response>} */
  const kept = new Map([["https://example.com/old", new Response("old")]]);
  const cache = {
    match: async (/** @type {string} */ address) => kept.get(address)?.clone(),
    keys: async () => [...kept.keys()].map((url) => ({ url })),
    delete: async (/** @type {string} */ url) => kept.delete(url),
    put: async (/** @type {string} */ address, /** @type {Response} */ file) => {
      kept.set(address, file);
    },
  };
  const value = { open: async () => cache };
  Object.defineProperty(globalThis, "caches", { configurable: true, value });
  t.after(() => Reflect.deleteProperty(globalThis, "caches"));
  const { asked } = serve(t, [FILE.bytes]);
  assert.deepEqual(await load(), WHOLE);
  assert.deepEqual(await load(), WHOLE);
  assert.equal(asked.length, 1);
  assert.deepEqual([...kept.keys()], [FILE.address]);
});
