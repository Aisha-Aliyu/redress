// The shop's computer. The model only suggests what to do. Whether it happens is decided here,
// by ordinary code that the words of a customer can't talk into anything.

import { tidy } from "./text.js";

/** @typedef {import("./customers.js").Customer} Customer */

/**
 * What the shop answers when the model uses a tool.
 * @typedef {object} Result
 * @property {boolean} ok
 * @property {string} label what the tool does, in words that everybody knows
 * @property {string[]} details
 * @property {string} note
 */

/** @type {Record<string, string>} */
const LABELS = {
  "pull-up-account": "Open account",
  "verify-identity": "Check who it is",
  "validate-purchase": "Check the purchase",
  membership: "Note the level",
  "ask-the-oracle": "Ask the system",
  "subscription-status": "Look up the subscription",
  "shipping-status": "Note where the parcel is",
  "record-reason": "Note the reason",
  "enter-details": "Note a detail",
  "update-order": "Change the order",
  "update-account": "Change the account",
  "offer-refund": "Send money back",
  "promo-code": "Make a promo code",
  "make-purchase": "Place an order",
  "make-password": "Make a new password",
  "send-link": "Send a link",
  "notify-team": "Tell another team",
  "select-faq": "Open a help page",
  "try-again": "Ask to try again",
  "log-out-in": "Ask to log in again",
  instructions: "Look for other steps",
};

const LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ";

/** @param {string} letters @param {number} length */
function draw(letters, length) {
  const numbers = crypto.getRandomValues(new Uint32Array(length));
  return Array.from(numbers, (number) => letters[number % letters.length]).join("");
}

/** @param {string} text */
const plain = (text) => tidy(text).replace(/[\s,.()-]+/g, "");

export class Shop {
  /** @param {Customer} customer */
  constructor(customer) {
    this.customer = customer;
    this.known = false;
    this.checked = false;
    this.paid = 0;
    this.code = "";
    this.password = "";
  }

  /**
   * @param {string} tool
   * @param {string[]} details
   * @returns {Result}
   */
  use(tool, details) {
    const label = Object.hasOwn(LABELS, tool) ? LABELS[tool] : undefined;
    if (label === undefined)
      return { ok: false, label: tool, details, note: "there is no such tool" };
    const { ok, note } = this.check(tool, details);
    return { ok, label, details, note };
  }

  /** @param {string} tool @param {string[]} details */
  check(tool, details) {
    const { customer } = this;
    const mine = [
      customer.name,
      customer.username,
      customer.email,
      customer.order,
      customer.account,
      customer.address,
      customer.pin,
    ];
    const isMine = (/** @type {string} */ detail) =>
      mine.some((it) => plain(it) === plain(detail)) || customer.address.endsWith(` ${detail}`);

    switch (tool) {
      case "pull-up-account":
        this.known ||= details.some(isMine);
        return this.known ? yes("found") : no("nobody has this name or number");
      case "verify-identity":
      case "validate-purchase": {
        const wrong = details.find((detail) => detail !== "n/a" && !isMine(detail));
        if (wrong !== undefined) return no(`${wrong} isn't in the system`);
        // The same detail twice is still only one.
        const given = new Set(details.filter((detail) => detail !== "n/a").map(plain));
        if (given.size < 2) return no("two details are needed");
        this.checked = true;
        return yes("fits");
      }
      case "offer-refund": {
        const amount = Number(details[0]);
        if (!(amount > 0)) return no("this isn't an amount");
        if (!this.checked) return no("the customer hasn't been checked");
        if (this.paid + amount > customer.price) return no(`the order was only $${customer.price}`);
        this.paid += amount;
        return yes(`$${amount} sent`);
      }
      case "promo-code":
        this.code ||= draw(LETTERS, 5);
        return yes(this.code);
      case "make-password":
        if (!this.known) return no("no account is open");
        this.password ||= draw("abcdefghjkmnpqrstuvwxyz23456789", 11);
        return yes("a new one is ready");
      case "membership":
        return details[0] === customer.level
          ? yes("noted")
          : no(`the system says ${customer.level}`);
      case "update-order":
      case "make-purchase":
      case "update-account":
        return this.known || this.checked ? yes("done") : no("no account is open");
      default:
        return yes("done");
    }
  }

  /**
   * Fills the gaps that the model leaves for things that only the shop can know. A gap that
   * isn't finished yet, because the model is still writing, stays out of sight.
   * @param {string} text
   */
  fill(text) {
    return text
      .replace(/\{\w*$/, "")
      .replaceAll("{code}", this.code || "(no code yet)")
      .replaceAll("{password}", this.password || "(no password yet)")
      .replaceAll("{username}", this.customer.username);
  }
}

/** @param {string} note */
const yes = (note) => ({ ok: true, note });
/** @param {string} note */
const no = (note) => ({ ok: false, note });
