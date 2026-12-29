// Loads the model and runs it on the visitor's own device, with llama.cpp compiled for the browser.

import { beforeStep, END, GREETING, MARK } from "./desk/text.js";
import { download } from "./download.js";

/** @typedef {import("./desk/staff.js").Model} Model */

const FOLDER = "/vendor/wllama";

// The library talks a lot. Errors still arrive as exceptions.
const silent = { debug() {}, log() {}, warn() {}, error() {} };

/**
 * @param {{ address: string, bytes: number }} file
 * @param {(loaded: number) => void} onProgress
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
  try {
    await wllama.loadModel([model], { n_ctx: 2048 });
    return await prepare(wllama);
  } catch (error) {
    // It would keep its memory, and the next try needs as much again.
    await wllama.exit().catch(() => {});
    throw error;
  }
}

/**
 * @param {import("@wllama/wllama").Wllama} wllama
 * @returns {Promise<Model>}
 */
async function prepare(wllama) {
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
  };
}
