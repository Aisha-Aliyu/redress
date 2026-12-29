// Loads the model and runs it on the visitor's own device, with llama.cpp compiled for the browser.

import { beforeStep, END, GREETING, MARK } from "./desk/text.js";

/** @typedef {import("./desk/staff.js").Model} Model */

const FOLDER = "/vendor/wllama";
const TRIES = 6;

// The library talks a lot. Errors still arrive as exceptions.
const silent = { debug() {}, log() {}, warn() {}, error() {} };

/**
 * Downloads the model, or takes it from the browser's cache if it was here before.
 * @param {{ address: string, bytes: number }} file
 * @param {(loaded: number) => void} onProgress
 */
async function download({ address, bytes }, onProgress) {
  // Some private windows have no cache. Then the file has to come again next time.
  const cache = await globalThis.caches?.open("redress").catch(() => undefined);
  const known = await cache?.match(address);
  if (known !== undefined) return known.blob();
  // An older version of the model would only take up space.
  for (const { url } of (await cache?.keys()) ?? []) await cache?.delete(url);
  /** @type {BlobPart[]} */
  const parts = [];
  let loaded = 0;
  for (let tries = 1; loaded < bytes; tries += 1) {
    try {
      // After a lost connection, only the rest has to come.
      const isRest = loaded > 0;
      const answer = await fetch(address, isRest ? { headers: { Range: `bytes=${loaded}-` } } : {});
      if (answer.status !== (isRest ? 206 : 200) || answer.body === null)
        throw new Error(`The server answered with ${answer.status}.`);
      const reader = answer.body.getReader();
      for (let part = await reader.read(); !part.done; part = await reader.read()) {
        parts.push(part.value);
        loaded += part.value.length;
        onProgress(loaded);
      }
    } catch (error) {
      if (tries === TRIES) throw error;
      await new Promise((resolve) => setTimeout(resolve, 1000 * tries));
    }
  }
  if (loaded !== bytes) throw new Error(`The file has ${loaded} bytes instead of ${bytes}.`);
  const model = new Blob(parts);
  // Without room for it, the model still works.
  await cache?.put(address, new Response(model)).catch(() => {});
  return model;
}

/**
 * @param {{ address: string, bytes: number }} file
 * @param {(loaded: number) => void} onProgress
 * @returns {Promise<Model & { close: () => Promise<void> }>}
 */
export async function openModel(file, onProgress) {
  const [{ Wllama }, model] = await Promise.all([
    /** @type {Promise<typeof import("@wllama/wllama")>} */ (import(`${FOLDER}/index.js`)),
    download(file, onProgress),
  ]);
  // Safari's engine has trouble with memory that several threads share.
  const isSafari = navigator.vendor.startsWith("Apple");
  const wllama = new Wllama(
    {
      "single-thread/wllama.wasm": `${FOLDER}/single.wasm`,
      ...(isSafari ? {} : { "multi-thread/wllama.wasm": `${FOLDER}/multi.wasm` }),
    },
    { logger: silent, suppressNativeLog: true },
  );
  await wllama.loadModel([model], { n_ctx: 2048 });
  const [mark] = await wllama.tokenize(MARK);
  const [end] = await wllama.tokenize(END);
  const [lineBreak] = await wllama.tokenize("\n");

  // What the model has read last. It only has to read what is new.
  /** @type {number[]} */
  let known = [];

  /** @param {string} prompt */
  async function read(prompt) {
    const tokens = await wllama.tokenize(prompt);
    let same = 0;
    // The last token has to be read again, because the chances of the next one come from it.
    while (same < tokens.length - 1 && known[same] === tokens[same]) same += 1;
    await (same === 0 ? wllama.kvClear() : wllama.kvRemove(same, -1));
    await wllama.decode(tokens.slice(same), {});
    known = tokens;
  }

  // Every chat begins the same way, so the first answer comes sooner if the model knows it already.
  await read(beforeStep([{ who: "staff", steps: [{ text: GREETING }] }], []));

  return {
    async chances(prompt) {
      await read(prompt);
      const guesses = await wllama.getLogits(100);
      const of = (/** @type {number} */ id) => guesses.find(({ token }) => token === id)?.p ?? 0;
      return { tool: of(mark), wait: of(end) };
    },

    async write(prompt, { isReply, onText }) {
      await read(prompt);
      const most = isReply ? 90 : 48;
      let text = "";
      for (let count = 0; count < most; count += 1) {
        const guesses = await wllama.getLogits(3);
        // When the model has decided to talk, its first word can't be a tool or the end.
        const isFree = isReply && count === 0;
        const best = guesses.find(({ token }) => !isFree || (token !== mark && token !== end));
        if (best === undefined || best.token === lineBreak || wllama.isTokenEOG(best.token)) break;
        known.push(best.token);
        text = await wllama.detokenize(known.slice(known.length - 1 - count), true);
        onText?.(text);
        await wllama.decode([best.token], {});
      }
      return text;
    },

    close: () => wllama.exit(),
  };
}
