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
  const file = await readFile(new URL("../customers.json", import.meta.url), "utf8");
  /** @type {Record<string, { lines: string[] }>} */
  const recorded = JSON.parse(file);
  assert.deepEqual(
    CUSTOMERS.map(({ id, opening }) => [id, opening]),
    Object.keys(recorded).map((id) => [id, recorded[id].lines[0]]),
  );
  /** @type {Record<string, (keyof typeof CUSTOMERS[number])[]>} */
  const told = {
    jeans: ["name", "username", "email", "order", "level", "address"],
    password: ["name", "username", "pin"],
    parcel: ["name", "username", "email", "order", "address"],
  };
  for (const customer of CUSTOMERS) {
    const said = recorded[customer.id].lines.join("\n");
    for (const detail of told[customer.id])
      assert.ok(said.includes(String(customer[detail])), `${customer.id}: ${detail}`);
  }
});

test("the recorded chats are the ones that the models wrote", async () => {
  assert.deepEqual(TALKS, await gatherTalks(), "run: node scripts/draw.js");
});
