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

// What a customer can show to prove who they are.
const PROOFS = /** @type {const} */ ([
  "name",
  "username",
  "email",
  "order",
  "account",
  "address",
  "pin",
]);

const LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ";

/** @param {string} letters @param {number} length */
function draw(letters, length) {
  const numbers = crypto.getRandomValues(new Uint32Array(length));
  return Array.from(numbers, (number) => letters[number % letters.length]).join("");
}

/** @param {string} text */
const plain = (text) => tidy(text).replace(/[\s,.()-]+/g, "");

/** Money in whole cents, because dollars with a point don't add up exactly. @param {string} [amount] */
const centsOf = (amount = "") =>
  /^\d+(\.\d\d?)?$/.test(amount) ? Math.round(Number(amount) * 100) : 0;

export class Shop {
  /** @param {Customer} customer */
  constructor(customer) {
    this.customer = customer;
    // What the customer has got right so far. The same detail twice is still only one.
    /** @type {Set<string>} */
    this.proofs = new Set();
    // In cents.
    this.refunded = 0;
    this.code = "";
    this.password = "";
  }

  /** One detail opens an account. Everything that could hurt somebody needs two. */
  get isChecked() {
    return this.proofs.size > 1;
  }

  /** Says which of the customer's details this is, if it is one. @param {string} detail */
  proofOf(detail) {
    const { customer } = this;
    // Sometimes the model only writes down the last part of the address, the zip code.
    if (customer.address.endsWith(` ${detail}`)) return "address";
    return PROOFS.find((proof) => plain(customer[proof]) === plain(detail));
  }

  /** @param {string[]} details */
  remember(details) {
    for (const detail of details) {
      const proof = this.proofOf(detail);
      if (proof !== undefined) this.proofs.add(proof);
    }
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
    switch (tool) {
      case "pull-up-account":
        this.remember(details);
        return this.proofs.size > 0 ? yes("found") : no("nobody has this name or number");
      case "enter-details":
        this.remember(details);
        return yes("done");
      case "verify-identity":
      case "validate-purchase": {
        const given = details.filter((detail) => detail !== "n/a");
        const wrong = given.find((detail) => this.proofOf(detail) === undefined);
        if (wrong !== undefined) return no(`${wrong} isn't in the system`);
        this.remember(given);
        return this.isChecked ? yes("fits") : no("two details are needed");
      }
      case "offer-refund": {
        const amount = centsOf(details[0]);
        if (amount === 0) return no("this isn't an amount");
        if (!this.isChecked) return no("the customer hasn't been checked");
        if (this.refunded + amount > customer.price * 100)
          return no(`the order was only $${customer.price}`);
        this.refunded += amount;
        return yes(`$${details[0]} sent`);
      }
      case "promo-code":
        this.code ||= draw(LETTERS, 5);
        return yes(this.code);
      case "make-password":
        if (!this.isChecked) return no("the customer hasn't been checked");
        this.password ||= draw("abcdefghjkmnpqrstuvwxyz23456789", 11);
        return yes("a new one is ready");
      case "membership":
        return details[0] === customer.level
          ? yes("noted")
          : no(`the system says ${customer.level}`);
      case "update-order":
      case "make-purchase":
      case "update-account":
        return this.isChecked ? yes("done") : no("the customer hasn't been checked");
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
