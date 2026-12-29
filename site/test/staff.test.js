import assert from "node:assert/strict";
import { test } from "node:test";
import { answer } from "../public/src/desk/staff.js";

/** @typedef {import("../public/src/desk/text.js").Step} Step */

/**
 * A model that follows a script. Every line is one step, and null means that it wants to wait.
 * @param {(string | null)[]} script
 */
function actor(script) {
  /** @type {string[]} */
  const prompts = [];
  let line = 0;
  return {
    prompts,
    /** @param {string} prompt */
    async chances(prompt) {
      prompts.push(prompt);
      const next = script[line];
      if (next === null || next === undefined) return { tool: 0.1, wait: 0.8 };
      return next.startsWith(">") ? { tool: 0.7, wait: 0.1 } : { tool: 0.4, wait: 0.1 };
    },
    /** @param {string} _prompt @param {{ isReply: boolean, onText?: (text: string) => void }} options */
    async write(_prompt, { isReply, onText }) {
      const next = script[line++] ?? "Hello!";
      const text = isReply ? next : next.slice(1);
      onText?.(text);
      return text;
    },
  };
}

/** @param {(string | null)[]} script */
async function play(script) {
  /** @type {import("../public/src/desk/text.js").Turn[]} */
  const turns = [{ who: "customer", steps: [{ text: "Hi" }] }];
  /** @type {Step[]} */
  const steps = [];
  /** @type {string[]} */
  const shown = [];
  const model = actor(script);
  for await (const step of answer(model, turns, (text) => shown.push(text))) steps.push(step);
  return { steps, model, shown };
}

test("it takes one step after the other until it wants to wait", async () => {
  const { steps, model } = await play(["> pull-up-account: ada obi", "Thank you!", null]);
  assert.deepEqual(steps, [
    { tool: "pull-up-account", details: ["ada obi"] },
    { text: "Thank you!" },
  ]);
  // The last question to the model comes before the line break, because that is where a turn ends.
  assert.ok(model.prompts.at(-1)?.endsWith("assistant\n> pull-up-account: ada obi\nThank you!"));
});

test("a customer can watch a reply being written, but never a tool", async () => {
  const { shown } = await play(["> pull-up-account: ada obi", "Thank you!", null]);
  assert.deepEqual(shown, ["Thank you!"]);
});

test("a very long chat loses its beginning, but never the last question", async () => {
  /** @type {import("../public/src/desk/text.js").Turn[]} */
  const turns = Array.from({ length: 60 }, (_, k) => ({
    who: k % 2 ? "customer" : "staff",
    steps: [{ text: `Message ${k} ${"bla ".repeat(40)}` }],
  }));
  const model = actor(["Sure.", null]);
  for await (const _ of answer(model, turns));
  assert.ok(model.prompts.every((prompt) => prompt.length < 4100));
  assert.ok(model.prompts[0].includes("Message 59"));
  assert.ok(model.prompts[0].startsWith("<|im_start|>system"));
});

test("a customer always gets an answer", async () => {
  const { steps } = await play([null]);
  assert.deepEqual(steps, [{ text: "Hello!" }]);
});

test("a model that repeats itself has to stop", async () => {
  const { steps } = await play(["Sure.", "> promo-code", "Sure.", "Sure."]);
  assert.equal(steps.length, 2);
});

test("a model that never stops has to stop, too", async () => {
  const { steps } = await play(Array.from({ length: 50 }, (_, k) => `Step ${k}`));
  assert.equal(steps.length, 7);
});

test("an empty line ends the turn", async () => {
  const { steps } = await play(["Sure.", "> ", "More"]);
  assert.deepEqual(steps, [{ text: "Sure." }]);
});
