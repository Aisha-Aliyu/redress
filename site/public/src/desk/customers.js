// The people that a visitor can be. None of their names came up in the training.

/**
 * @typedef {object} Customer
 * @property {string} id
 * @property {string} problem
 * @property {string} opening the first message, if the visitor doesn't want to write their own
 * @property {string} name
 * @property {string} username
 * @property {string} email
 * @property {string} order
 * @property {string} account
 * @property {string} address
 * @property {string} level
 * @property {string} pin
 * @property {string} item
 * @property {number} price
 */

/** @type {Customer[]} */
export const CUSTOMERS = [
  {
    id: "jeans",
    problem: "The jeans don't fit",
    opening: "Hi! I bought a pair of jeans, but they are too small. I'd like to return them.",
    name: "Aaliyah Okafor",
    username: "aokafor21",
    email: "aokafor21@email.com",
    order: "7284910035",
    account: "K7RQ2MXW4T",
    address: "418 Lincoln Ave, Newark, CA 35691",
    level: "gold",
    pin: "482951",
    item: "straight jeans",
    price: 64,
  },
  {
    id: "password",
    problem: "I can't log in",
    opening: "Hello, I forgot my password and can't get into my account.",
    name: "Thabo Walker",
    username: "twalker88",
    email: "twalker88@email.com",
    order: "3910284756",
    account: "B4HZ9PLC2N",
    address: "2075 Circle Drive, Brighton, TX 31556",
    level: "silver",
    pin: "730164",
    item: "denim jacket",
    price: 89,
  },
  {
    id: "parcel",
    problem: "My parcel never came",
    opening: "My parcel never arrived. The website says it was delivered.",
    name: "Mia Kowalski",
    username: "mkowalski7",
    email: "mkowalski7@email.com",
    order: "5562038174",
    account: "XJ3W8TQVEA",
    address: "93 Kennedy Street, La Fayette, MI 47590",
    level: "bronze",
    pin: "215837",
    item: "winter boots",
    price: 74,
  },
];
