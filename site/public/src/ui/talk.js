// Draws the chat. What people say goes to the left, and every tool that the model uses is
// printed on a receipt next to it.

import { calm } from "./watch.js";

/** @typedef {import("../desk/shop.js").Result} Result */

/** @param {string} name @param {string} className @param {string} [text] */
export function make(name, className, text) {
  const element = document.createElement(name);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

export class Talk {
  /** @param {HTMLElement} list */
  constructor(list) {
    this.list = list;
    // The shape of a chat, from index.html. It shows until there is a real one.
    this.bones = [...list.children];
  }

  clear() {
    const head = make("li", "slip head");
    const paper = make("div", "");
    paper.append(
      make("strong", "", "Redress support desk"),
      make("span", "", "Everything the model does"),
    );
    head.append(paper);
    this.list.replaceChildren(head);
  }

  showBones() {
    this.list.replaceChildren(...this.bones);
  }

  /** @param {"customer" | "staff"} who @param {string} text */
  say(who, text) {
    const bubble = make("li", `say ${who}`);
    bubble.append(
      make("span", "hidden", who === "customer" ? "You: " : "Support: "),
      make("p", "", text),
    );
    this.add(bubble);
    return bubble;
  }

  /** @param {Result} result */
  print({ ok, label, details, note }) {
    const slip = make("li", ok ? "slip" : "slip stopped");
    const paper = make("div", "");
    paper.append(make("strong", "", label), ...details.map((detail) => make("span", "", detail)));
    paper.append(make("em", "", ok ? note : `Stopped: ${note}`));
    slip.append(paper);
    this.add(slip);
  }

  /** Shows that somebody is writing. The dots go away with the function that comes back. */
  wait() {
    const bubble = make("li", "say staff waiting");
    bubble.append(
      make("span", "hidden", "Support is writing"),
      make("i", ""),
      make("i", ""),
      make("i", ""),
    );
    this.add(bubble);
    return () => bubble.remove();
  }

  /** @param {HTMLElement} item */
  add(item) {
    this.list.append(item);
    this.follow();
  }

  /** Scrolls to the newest message. */
  follow() {
    this.list.scrollTo({ top: this.list.scrollHeight, behavior: calm.matches ? "auto" : "smooth" });
  }
}
