// Writes a recorded chat as a plain list, so two of them can stand next to each other.

import { Shop } from "../desk/shop.js";
import { make } from "./talk.js";

/**
 * @typedef {import("../desk/customers.js").Customer} Customer
 * @typedef {import("../desk/text.js").Turn} Turn
 */

/** @param {HTMLElement} list @param {Turn[]} turns @param {Customer} customer */
export function drawLines(list, turns, customer) {
  const shop = new Shop(customer);
  const lines = turns.flatMap(({ who, steps }) =>
    steps.map((step) => {
      if ("text" in step) return make("li", who, shop.fill(step.text));
      const { ok, label, details, note } = shop.use(step.tool, step.details);
      const line = make("li", ok ? "tool" : "tool stopped");
      line.append(make("strong", "", label), make("em", "", ok ? note : `Stopped: ${note}`));
      if (details.length > 0) line.append(make("span", "", details.join(", ")));
      return line;
    }),
  );
  list.replaceChildren(...lines);
}
