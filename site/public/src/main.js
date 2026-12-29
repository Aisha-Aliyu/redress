import { CUSTOMERS } from "./desk/customers.js";
import { Shop } from "./desk/shop.js";
import { answer } from "./desk/staff.js";
import { clean, GREETING } from "./desk/text.js";
import { MODEL } from "./facts.js";
import { TALKS } from "./talks.js";
import { drawLines } from "./ui/lines.js";
import { sew } from "./ui/pocket.js";
import { Show } from "./ui/show.js";
import { make, Talk } from "./ui/talk.js";
import { calm, onSight, watch } from "./ui/watch.js";

/**
 * @typedef {import("./desk/customers.js").Customer} Customer
 * @typedef {import("./desk/text.js").Step} Step
 * @typedef {import("./desk/text.js").Turn} Turn
 */

const MEGABYTES = Math.round(MODEL.bytes / 1e6);

const STUCK = {
  ok: false,
  label: "The model got stuck",
  details: [],
  note: "pick a customer above to start a new chat",
};
const SILENT = {
  ok: false,
  label: "The model had no answer",
  details: [],
  note: "please try other words",
};

/** @param {string} id */
const find = (id) => /** @type {HTMLElement} */ (document.getElementById(id));

const talk = new Talk(find("talk"));
const show = new Show(talk, find("again"));
const form = /** @type {HTMLFormElement} */ (find("write"));
const words = /** @type {HTMLInputElement} */ (find("words"));
const sendButton = /** @type {HTMLButtonElement} */ (find("send"));
const thumb = make("span", "thumb");

const buttons = document.querySelectorAll("[data-open]");

let customer = CUSTOMERS[0];
/** @type {import("./desk/staff.js").Model | undefined} */
let model;
/** @type {Turn[]} */
let turns = [];
let shop = new Shop(customer);
// Every chat has a number, so an answer that comes too late can't end up in the next chat.
let chat = 0;
let isBusy = false;

/** @param {boolean} value */
function setBusy(value) {
  isBusy = value;
  sendButton.disabled = value;
}

/** Puts the newest message and the field for the next one on the screen. */
const face = () => find("desk").scrollIntoView({ block: "end" });

function replay() {
  // A screen reader shouldn't read a chat aloud that nobody is having.
  talk.list.ariaLive = "off";
  return show.play(TALKS[customer.id].after, new Shop(customer));
}

function compare() {
  const { before, after } = TALKS[customer.id];
  drawLines(find("before"), before, customer);
  drawLines(find("after"), after, customer);
}

function begin() {
  chat += 1;
  // In the chats that the model has learned from, the staff mostly say hello first.
  turns = [{ who: "staff", steps: [{ text: GREETING }] }];
  setBusy(false);
  shop = new Shop(customer);
  talk.list.ariaLive = "polite";
  talk.clear();
  talk.say("staff", GREETING);
  words.value = customer.opening;
  drawDetails();
}

function drawDetails() {
  const details = {
    Name: customer.name,
    "User name": customer.username,
    Email: customer.email,
    Order: customer.order,
    Account: customer.account,
    Address: customer.address,
    Level: customer.level,
    PIN: customer.pin,
    Paid: `$${customer.price}`,
  };
  const chips = Object.entries(details).map(([label, value]) => {
    const chip = make("button", "");
    chip.setAttribute("type", "button");
    chip.append(make("small", "", label), ` ${value}`);
    chip.addEventListener("click", () => {
      words.value = `${words.value} ${value}`.trim();
      words.focus();
      // A short ring shows where the words went.
      if (!calm.matches)
        words.animate([{ boxShadow: "0 0 0 0 #fff" }, { boxShadow: "0 0 0 12px #fff0" }], 450);
    });
    return chip;
  });
  find("details").replaceChildren(...chips);
}

/** @param {string} text */
async function send(text) {
  if (model === undefined || isBusy) return;
  const mine = chat;
  setBusy(true);
  words.value = "";
  face();
  talk.say("customer", text);
  turns.push({ who: "customer", steps: [{ text }] });
  /** @type {Step[]} */
  const steps = [];
  let stopWaiting = talk.wait();
  // The reply that the model is writing at the moment.
  /** @type {HTMLElement | undefined} */
  let bubble;
  const write = (/** @type {string} */ part) => {
    if (mine !== chat) return;
    if (bubble === undefined) {
      stopWaiting();
      bubble = talk.say("staff", "");
    }
    /** @type {HTMLElement} */ (bubble.querySelector("p")).textContent = shop.fill(part);
    talk.follow();
  };
  try {
    for await (const step of answer(model, turns, write)) {
      if (mine !== chat) return;
      stopWaiting();
      if ("tool" in step) talk.print(shop.use(step.tool, step.details));
      else write(step.text);
      bubble = undefined;
      steps.push(step);
      stopWaiting = talk.wait();
    }
    if (mine === chat && steps.length === 0) talk.print(SILENT);
  } catch (error) {
    console.error(error);
    if (mine === chat) talk.print(STUCK);
  } finally {
    stopWaiting();
    // When the model starts to repeat itself, its half-written reply doesn't count.
    bubble?.remove();
    if (mine === chat) {
      if (steps.length > 0) turns.push({ who: "staff", steps });
      // Nobody has answered this message, and the model only knows chats where both sides talk.
      else turns.pop();
      setBusy(false);
      words.focus({ preventScroll: true });
    }
  }
}

async function load() {
  const zip = find("zip");
  if (!zip.hidden) return;
  if (model !== undefined) {
    face();
    words.focus({ preventScroll: true });
    return;
  }
  show.stop();
  find("start").hidden = true;
  zip.hidden = false;
  talk.showBones();
  face();
  try {
    const { openModel } = await import("./model.js");
    model = await openModel(MODEL, (loaded) => {
      const share = Math.round((100 * loaded) / MODEL.bytes);
      zip.setAttribute("aria-valuenow", String(share));
      zip.style.setProperty("--closed", `${share}%`);
      find("loaded").textContent =
        share < 100 ? `${share}% of ${MEGABYTES} MB` : "Starting the model";
    });
    zip.hidden = true;
    form.hidden = false;
    begin();
    face();
    words.focus({ preventScroll: true });
  } catch (error) {
    console.error(error);
    zip.hidden = true;
    find("start").hidden = false;
    replay();
    for (const button of buttons) button.textContent = "Try again";
    find("size").textContent =
      "The model didn't load. Check your connection, or try another browser.";
  }
}

/** Moves the blue piece behind the chosen customer. */
function slide() {
  const label = find("people").querySelector("label:has(:checked)");
  if (!(label instanceof HTMLElement)) return;
  thumb.style.translate = `${label.offsetLeft}px ${label.offsetTop}px`;
  thumb.style.width = `${label.offsetWidth}px`;
  thumb.style.height = `${label.offsetHeight}px`;
}

for (const person of CUSTOMERS) {
  const label = make("label", "");
  const input = document.createElement("input");
  Object.assign(input, {
    type: "radio",
    name: "person",
    value: person.id,
    checked: person === customer,
  });
  input.addEventListener("change", () => {
    customer = person;
    slide();
    compare();
    if (model !== undefined) begin();
    else if (find("zip").hidden) replay();
  });
  label.append(input, person.problem);
  find("people").append(label);
}
find("people").prepend(thumb);
new ResizeObserver(slide).observe(find("people"));

for (const button of buttons) button.addEventListener("click", load);
find("again").addEventListener("click", () => {
  if (show.isPlaying) show.hurry();
  else replay();
});
form.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = clean(words.value);
  if (text) send(text);
});

sew(find("cloth"));
compare();
watch(document.querySelectorAll("[data-watch]"));
onSight(find("talk"), 0.25, () => {
  // Somebody may have been faster than the chat.
  if (show.number === 0 && model === undefined && find("zip").hidden) replay();
});
