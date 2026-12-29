// Draws the results of the training and the exam for the website. The numbers come from the
// files in results/, so nobody has to copy them by hand.
import { readFile, writeFile } from "node:fs/promises";

const results = new URL("../../results/", import.meta.url);
const pages = new URL("../public/", import.meta.url);

/** @param {string} name */
const read = async (name) => JSON.parse(await readFile(new URL(`${name}.json`, results), "utf8"));

/** @param {number} share */
const percent = (share) => `${Math.round(100 * share)}%`;

// --- The exam: a strap that is as long as the share of right answers

const CANDIDATES = [
  { name: "Before the training, with instructions", file: "before", pick: "before-pick" },
  { name: "Classifier and rules, no language model", file: "classifier" },
  { name: "Qwen3-8B with instructions, 60 times as big", look: "huge", file: "big" },
  { name: "Redress", look: "mine", file: "trained-q8_0", pick: "trained-pick" },
];
const PARTS = [
  { key: "exact", title: "Picks the right tool, with the right details" },
  { key: "tool", title: "Picks the right tool, whatever the details" },
  { key: "timing", title: "Knows whether to talk, wait or use a tool" },
  { key: "reply", title: "Finds the real reply among twenty" },
];

/** @param {number} share */
function strap(share) {
  const bar = `<rect class="bar" width="${(100 * share).toFixed(1)}%" height="24" rx="9" />`;
  const end = (100 * share - 1.4).toFixed(1);
  const stitch = `<line class="stitch" x1="9" x2="${end}%" y1="12" y2="12" />`;
  return `<svg aria-hidden="true" height="24"><g class="strap">${bar}${stitch}</g></svg>`;
}

export async function drawExam() {
  const known = await Promise.all(
    CANDIDATES.map(async ({ name, look, file, pick }) => ({
      name,
      look,
      scores: { ...(await read(file)).exam, reply: pick ? (await read(pick)).reply : undefined },
    })),
  );
  const groups = PARTS.map(({ key, title }) => {
    const rows = known
      .filter(({ scores }) => scores[key])
      .map(({ name, look, scores }) => {
        const { right, low, high } = scores[key];
        return `            <tr${look ? ` class="${look}"` : ""}>
              <th scope="row">${name}</th>
              <td>${strap(right)}</td>
              <td><strong>${percent(right)}</strong> <small>${percent(low)} to ${percent(high)}</small></td>
            </tr>`;
      });
    return `          <tbody>
            <tr><th class="title" scope="rowgroup" colspan="3">${title}</th></tr>
${rows.join("\n")}
          </tbody>`;
  });
  return groups.join("\n");
}

// --- The training: ten threads that become one after every round

const WIDTH = 1120;
const HEIGHT = 440;
const EDGE = { left: 8, right: 22, top: 18, bottom: 14 };

/**
 * Takes the noise out of a line. It starts at the knot that the thread comes from.
 * @param {number[]} values
 * @param {number} [start]
 */
function smooth(values, start) {
  const memory = 0.9;
  let now = start ?? values.slice(0, 3).reduce((sum, value) => sum + value, 0) / 3;
  return values.map((value) => {
    now = memory * now + (1 - memory) * value;
    return now;
  });
}

/** @param {number[]} values */
const mean = (values) => values.reduce((sum, value) => sum + value, 0) / values.length;

export async function drawThreads() {
  const rounds = await Promise.all([1, 2, 3, 4].map((round) => read(`round-${round}`)));
  /** @type {number[][][]} */
  const threads = [];
  // Where the threads of a round meet: the middle of their ends.
  /** @type {number[]} */
  const knots = [];
  for (const { parts } of rounds) {
    const round = parts.map((/** @type {{ losses: number[] }} */ { losses }) =>
      smooth(losses, knots.at(-1)),
    );
    threads.push(round);
    knots.push(mean(round.map((/** @type {number[]} */ thread) => thread.at(-1) ?? 0)));
  }
  const all = threads.flat(2);
  const highest = Math.max(...all);
  const lowest = Math.min(...all);
  const wide = (WIDTH - EDGE.left - EDGE.right) / rounds.length;
  const y = (/** @type {number} */ loss) =>
    EDGE.top + ((highest - loss) / (highest - lowest)) * (HEIGHT - EDGE.top - EDGE.bottom);

  const lines = threads.flatMap((round, k) =>
    round.map((/** @type {number[]} */ thread, /** @type {number} */ part) => {
      const x = (/** @type {number} */ step) =>
        EDGE.left + wide * (k + (0.94 * step) / (thread.length - 1));
      const points = thread.map((loss, step) => `${x(step).toFixed(1)} ${y(loss).toFixed(1)}`);
      const start =
        k > 0 ? `${(EDGE.left + wide * k).toFixed(1)} ${y(knots[k - 1]).toFixed(1)}L` : "";
      const end = `L${(EDGE.left + wide * (k + 1)).toFixed(1)} ${y(knots[k]).toFixed(1)}`;
      return `<path class="t${part}" d="M${start}${points.join("L")}${end}"/>`;
    }),
  );
  const dots = knots.map(
    (loss, k) =>
      `<circle cx="${(EDGE.left + wide * (k + 1)).toFixed(1)}" cy="${y(loss).toFixed(1)}" r="9"/>`,
  );
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${WIDTH} ${HEIGHT}">
<title>Ten threads that meet in a knot after each of four rounds</title>
<style>path{fill:none;stroke-width:1.8;stroke-linejoin:round}circle{fill:#fff;stroke:#1c44ca;stroke-width:5}${COLORS.map((color, k) => `.t${k}{stroke:${color}}`).join("")}</style>
${lines.join("\n")}
${dots.join("\n")}
</svg>
`;
}

const COLORS = [
  "#3f62e6",
  "#5f7df0",
  "#8199f5",
  "#a5b6f9",
  "#c9d3fc",
  "#4a6cea",
  "#6f8cf5",
  "#93a9f7",
  "#e3e9fe",
  "#5574ec",
];

/** @param {string} page @param {string} name @param {string} content */
export function put(page, name, content) {
  const [before, rest] = page.split(`<!-- ${name} -->`);
  const [, after] = rest.split(`<!-- /${name} -->`);
  return `${before}<!-- ${name} -->\n${content}\n          <!-- /${name} -->${after}`;
}

// --- The recorded chats

export async function gatherTalks() {
  const [before, after] = await Promise.all([read("before-talks"), read("after-talks")]);
  return Object.fromEntries(
    Object.keys(after).map((name) => [name, { before: before[name], after: after[name] }]),
  );
}

async function writeTalks() {
  const talks = await gatherTalks();
  return `// Written by scripts/draw.js. Both models got the same customers, from customers.json.

/** @type {Record<string, Record<"before" | "after", import("./desk/text.js").Turn[]>>} */
export const TALKS = ${JSON.stringify(talks, null, 2)};
`;
}

if (import.meta.main) {
  const place = new URL("index.html", pages);
  await writeFile(place, put(await readFile(place, "utf8"), "exam", await drawExam()));
  await writeFile(new URL("threads.svg", pages), await drawThreads());
  await writeFile(new URL("src/talks.js", pages), await writeTalks());
}
