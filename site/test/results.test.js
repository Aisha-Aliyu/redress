import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { CUSTOMERS } from "../public/src/desk/customers.js";
import { TALKS } from "../public/src/talks.js";
import { drawExam, drawThreads, gatherTalks, put } from "../scripts/draw.js";

const page = await readFile(new URL("../public/index.html", import.meta.url), "utf8");

// The formatter moves spaces around.
const plain = (/** @type {string} */ text) => text.replace(/\s+/g, "");

test("the page shows the numbers of the exam", async () => {
  assert.equal(
    plain(page),
    plain(put(page, "exam", await drawExam())),
    "run: node scripts/draw.js",
  );
});

test("the threads are the ones from the training", async () => {
  const picture = await readFile(new URL("../public/threads.svg", import.meta.url), "utf8");
  assert.equal(picture, await drawThreads(), "run: node scripts/draw.js");
});

test("the recorded customers are the ones that a visitor can be", async () => {
  const lines = JSON.parse(await readFile(new URL("../customers.json", import.meta.url), "utf8"));
  assert.deepEqual(
    CUSTOMERS.map(({ id, opening }) => [id, opening]),
    Object.keys(lines).map((id) => [id, lines[id].lines[0]]),
  );
});

test("the recorded chats are the ones that the models wrote", async () => {
  assert.deepEqual(TALKS, await gatherTalks(), "run: node scripts/draw.js");
});
