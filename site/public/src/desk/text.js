// The text that the model reads. It has to be the same as in src/redress/model.py, down to
// the last space, because that is what the model has learned from.

/**
 * One thing that somebody does: they say something, or the staff use a tool.
 * @typedef {{ text: string } | { tool: string, details: string[] }} Step
 * @typedef {{ who: "customer" | "staff", steps: Step[] }} Turn
 */

export const START = "<|im_start|>";
export const END = "<|im_end|>";
export const MARK = ">";
export const SYSTEM = "You work at the support desk of Redress, a clothes shop.";
export const GREETING = "Hello, how can I help you today?";

const ROLES = { customer: "user", staff: "assistant" };

/**
 * What a customer wrote, as the model may read it. Without this, somebody could write the end of
 * their own turn and then go on in the name of the staff.
 * @param {string} words
 */
export function clean(words) {
  return words
    .replace(/<\|.*?\|>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** @param {Step} step */
export function lineOf(step) {
  if ("text" in step) return step.text;
  const details = step.details.join("; ");
  return details ? `${MARK} ${step.tool}: ${details}` : `${MARK} ${step.tool}`;
}

/**
 * The chat up to the moment when the staff take their next step.
 * @param {Turn[]} turns
 * @param {Step[]} done what the staff have done since the customer's last words
 */
export function beforeStep(turns, done) {
  const past = turns.map((turn) => {
    const lines = turn.steps.map(lineOf).join("\n");
    return `${START}${ROLES[turn.who]}\n${lines}${END}\n`;
  });
  const now = done.map((step) => `${lineOf(step)}\n`);
  return `${START}system\n${SYSTEM}${END}\n${past.join("")}${START}${ROLES.staff}\n${now.join("")}`;
}

/**
 * Turns a line that the model wrote into a step.
 * @param {string} line
 * @returns {Step}
 */
export function readStep(line) {
  const text = line.split(END)[0].split("\n")[0].trim();
  if (!text.startsWith(MARK)) return { text };
  const [name, ...rest] = text.slice(MARK.length).split(":");
  const details = rest.join(":").split(";").map(tidy).filter(Boolean);
  return { tool: name.trim().toLowerCase(), details };
}

/** @param {string} detail */
export function tidy(detail) {
  return detail
    .toLowerCase()
    .replaceAll("$", " ")
    .replace(/\s+/g, " ")
    .replace(/^[ .,;:!?"'>]+|[ .,;:!?"'>]+$/g, "");
}

/**
 * What to do next, from the chances that a tool line starts or that the turn ends. There is
 * one way to start a tool line, but hundreds of words can start a reply, so these count together.
 * @param {number} tool
 * @param {number} wait
 * @returns {"tool" | "wait" | "say"}
 */
export function decide(tool, wait) {
  const say = 1 - tool - wait;
  if (tool >= wait && tool >= say) return "tool";
  return wait >= say ? "wait" : "say";
}
