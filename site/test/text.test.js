import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { beforeStep, decide, GREETING, readStep } from "../public/src/desk/text.js";

// These examples come from the Python code that trained the model.
const shared = JSON.parse(await readFile(new URL("shared.json", import.meta.url), "utf8"));

test("the model reads the same text here as in its training", () => {
  assert.equal(GREETING, shared.greeting);
  for (const { turns, done, text } of shared.prompts) assert.equal(beforeStep(turns, done), text);
});

test("a line of the model means the same here as in the exam", () => {
  for (const { line, step } of shared.lines) assert.deepEqual(readStep(line), step, line);
});

test("the model decides here as in the exam", () => {
  for (const { tool, wait, plan } of shared.plans) assert.equal(decide(tool, wait), plan);
});
