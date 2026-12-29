// The staff's side of the chat: the model takes one step after the other until it wants to
// wait for the customer.

import { beforeStep, decide, lineOf, MARK, readStep } from "./text.js";

/**
 * @typedef {import("./text.js").Step} Step
 * @typedef {import("./text.js").Turn} Turn
 *
 * @typedef {object} Model
 * @property {(prompt: string) => Promise<{ tool: number, wait: number }>} chances
 * @property {(prompt: string, options: { isReply: boolean, onText?: (text: string) => void }) => Promise<string>} write
 */

// The real staff rarely do more before they wait for an answer.
const MOST_STEPS = 7;
// Letters that surely fit into what the model can read at once. Real chats have about 900.
const LONGEST = 4000;

/**
 * @param {Model} model
 * @param {Turn[]} turns the chat, which ends with the customer's words
 * @param {(text: string) => void} [onText] gets a reply while it is being written
 * @returns {AsyncGenerator<Step>}
 */
export async function* answer(model, turns, onText) {
  /** @type {Step[]} */
  const done = [];
  // In a very long chat, the model forgets how it began.
  let known = turns;
  while (known.length > 1 && beforeStep(known, []).length > LONGEST) known = known.slice(1);
  while (done.length < MOST_STEPS) {
    const prompt = beforeStep(known, done);
    // A turn ends right after its last word. Once there is a line break, another step follows.
    if (done.length > 0 && (await model.chances(prompt.slice(0, -1))).wait >= 0.5) return;
    const { tool, wait } = await model.chances(prompt);
    const plan = decide(tool, wait);
    // An empty answer would leave the customer alone.
    if (plan === "wait" && done.length > 0) return;
    const isReply = plan !== "tool";
    const line = isReply
      ? await model.write(prompt, { isReply, onText })
      : await model.write(prompt + MARK, { isReply });
    const step = readStep(isReply ? line : MARK + line);
    const isEmpty = lineOf(step).replace(MARK, "").trim() === "";
    // A small model sometimes gets stuck and starts over.
    if (isEmpty || done.some((it) => lineOf(it) === lineOf(step))) return;
    done.push(step);
    yield step;
  }
}
