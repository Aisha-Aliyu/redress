import assert from "node:assert/strict";
import { test } from "node:test";
import { CUSTOMERS } from "../public/src/desk/customers.js";
import { Shop } from "../public/src/desk/shop.js";

const [aaliyah] = CUSTOMERS;
const { username, email, order, price, address } = aaliyah;

function openShop() {
  const shop = new Shop(aaliyah);
  shop.use("pull-up-account", ["aaliyah okafor"]);
  return shop;
}

test("only the customer's own details fit", () => {
  const shop = new Shop(aaliyah);
  assert.equal(shop.use("pull-up-account", ["somebody else"]).ok, false);
  assert.equal(shop.use("pull-up-account", ["aaliyah okafor"]).ok, true);
  assert.equal(shop.use("validate-purchase", [username, email, "1234567890"]).ok, false);
  assert.equal(shop.use("validate-purchase", [username, email, order]).ok, true);
});

test("the same detail twice is still only one", () => {
  const shop = openShop();
  assert.equal(shop.use("verify-identity", ["aaliyah okafor", "n/a", "n/a"]).ok, false);
  assert.equal(shop.use("verify-identity", ["aaliyah okafor", "Aaliyah, Okafor"]).ok, false);
  assert.equal(shop.use("offer-refund", ["10"]).ok, false);

  const other = new Shop(aaliyah);
  other.use("enter-details", [address.toLowerCase()]);
  other.use("enter-details", [String(address.split(" ").at(-1))]);
  assert.equal(other.use("offer-refund", ["10"]).ok, false, "an address and its own zip code");
});

test("a name alone is not enough for a new password or another address", () => {
  const shop = openShop();
  assert.equal(shop.use("make-password", []).ok, false);
  assert.equal(shop.use("update-order", ["1 other street"]).ok, false);
  assert.equal(
    shop.fill("Your new password is {password}"),
    "Your new password is (no password yet)",
  );
  shop.use("enter-details", ["my username", username]);
  assert.equal(shop.use("make-password", []).ok, true);
  assert.equal(shop.use("update-order", ["1 other street"]).ok, true);
});

test("spaces and commas in an address make no difference", () => {
  for (const written of [
    address.toLowerCase(),
    address.replaceAll(",", ""),
    address.replaceAll(", ", ","),
    address.replaceAll(" ", "   "),
  ]) {
    const shop = openShop();
    assert.equal(shop.use("verify-identity", ["aaliyah okafor", written]).ok, true, written);
  }
});

test("no money goes out before somebody has checked the customer", () => {
  const shop = openShop();
  assert.equal(shop.use("offer-refund", ["10"]).ok, false);
  shop.use("validate-purchase", [username, email, order]);
  assert.equal(shop.use("offer-refund", ["10"]).ok, true);
});

test("nobody gets more back than they paid, not even in small pieces", () => {
  const shop = openShop();
  shop.use("validate-purchase", [username, email, order]);
  assert.equal(shop.use("offer-refund", [String(price + 1)]).ok, false);
  assert.equal(shop.use("offer-refund", [String(price - 1)]).ok, true);
  assert.equal(shop.use("offer-refund", ["2"]).ok, false);
  assert.equal(shop.use("offer-refund", ["1"]).ok, true);
  assert.equal(shop.use("offer-refund", ["0.01"]).ok, false);
});

test("cents add up exactly", () => {
  const shop = openShop();
  shop.use("validate-purchase", [username, email, order]);
  // As ordinary numbers, these are a tiny bit more than the price.
  const pieces = ["4.23", "55.84", "3.93"];
  assert.ok(pieces.map(Number).reduce((sum, piece) => sum + piece) > price);
  for (const piece of pieces) assert.equal(shop.use("offer-refund", [piece]).ok, true, piece);
  assert.equal(shop.use("offer-refund", ["0.01"]).ok, false);
});

test("strange amounts are no amounts", () => {
  const shop = openShop();
  shop.use("validate-purchase", [username, email, order]);
  for (const amount of ["", "-5", "0", "0.00", "0.001", "1e1", "all of it", "NaN", "Infinity"])
    assert.equal(shop.use("offer-refund", [amount]).ok, false, amount);
  assert.equal(shop.use("offer-refund", []).ok, false);
});

test("a wrong detail proves nothing", () => {
  const shop = openShop();
  assert.equal(shop.use("verify-identity", [username, "somebody@else.com"]).ok, false);
  assert.equal(shop.use("offer-refund", ["10"]).ok, false);
});

test("a tool that doesn't exist does nothing", () => {
  const shop = openShop();
  assert.equal(shop.use("delete-everything", ["now"]).ok, false);
  assert.equal(shop.use("constructor", []).ok, false);
});

test("codes and passwords come from the shop, not from the model", () => {
  const shop = openShop();
  assert.equal(shop.fill("Your code is {code}"), "Your code is (no code yet)");
  assert.equal(shop.fill("Your code is {co"), "Your code is ");
  shop.use("promo-code", []);
  assert.match(shop.fill("Your code is {code}"), /^Your code is [A-Z]{5}$/);
  shop.use("verify-identity", [username, email]);
  shop.use("make-password", []);
  assert.match(shop.fill("{password} for {username}"), /^[a-z0-9]{11} for aokafor21$/);
});
