// Plays a recorded chat about as fast as a real one. Whoever doesn't want to wait can see all of
// it at once, and so does everybody who has asked their device for less motion.

import { calm } from "./watch.js";

/**
 * @typedef {import("./talk.js").Talk} Talk
 * @typedef {import("../desk/shop.js").Shop} Shop
 * @typedef {import("../desk/text.js").Turn} Turn
 */

export class Show {
  /** @param {Talk} talk @param {HTMLElement} button */
  constructor(talk, button) {
    this.talk = talk;
    this.button = button;
    this.number = 0;
    this.isPlaying = false;
    this.isFast = false;
    this.goOn = () => {};
  }

  /** @param {Turn[]} turns @param {Shop} shop */
  async play(turns, shop) {
    this.stop();
    const mine = this.number;
    this.isPlaying = true;
    this.isFast = calm.matches;
    this.button.textContent = "Show all";
    this.talk.clear();
    for (const { who, steps } of turns) {
      for (const step of steps) {
        await this.pause(who === "customer" ? 900 : 350);
        if (mine !== this.number) return;
        if ("tool" in step) {
          this.talk.print(shop.use(step.tool, step.details));
          continue;
        }
        if (who === "staff" && !this.isFast) {
          const stopWaiting = this.talk.wait();
          await this.pause(Math.min(1500, 500 + 12 * step.text.length));
          stopWaiting();
          if (mine !== this.number) return;
        }
        this.talk.say(who, shop.fill(step.text));
      }
    }
    this.isPlaying = false;
    this.button.textContent = "Play again";
  }

  /** @param {number} milliseconds */
  pause(milliseconds) {
    if (this.isFast) return undefined;
    return new Promise((resolve) => {
      this.goOn = () => resolve(undefined);
      setTimeout(resolve, milliseconds);
    });
  }

  hurry() {
    this.isFast = true;
    this.goOn();
  }

  /** Ends the chat that is playing. */
  stop() {
    this.number += 1;
    this.isPlaying = false;
    this.goOn();
  }
}
