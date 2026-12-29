// Written by scripts/draw.js. Both models got the same customers, from customers.json.

/** @type {Record<string, Record<"before" | "after", import("./desk/text.js").Turn[]>>} */
export const TALKS = {
  jeans: {
    before: [
      {
        who: "staff",
        steps: [
          {
            text: "Hello, how can I help you today?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "Hi! I bought a pair of jeans, but they are too small. I'd like to return them.",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "I'm sorry to hear that you're having trouble with your jeans. Can you tell me a bit more about what you're looking for in a pair of jeans? Is it size, color, or something else?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "Aaliyah Okafor",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Aaliyah Okafor is a talented model and actress who has been known for her fashion sense and style. She's a bit of a fashionista, and she loves to wear a wide range of clothes to express her personality.",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "aokafor21, aokafor21@email.com, 7284910035",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Aokafor21 is a talented model and actress who has been known for her fashion sense and style. She loves to wear a wide range of clothes to express her personality.",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "gold",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "gold is a very popular brand of jewelry and accessories. They offer a wide range of gold jewelry and accessories, including earrings, necklaces, rings, and more.",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "418 Lincoln Ave, Newark, CA 35691",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "418 Lincoln Ave is a popular shopping street in Newark, Newark, New Jersey. It's a great place to grab a bite to eat, go shopping, or just hang out with friends.",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "By mail, please.",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "By mail, please.",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "No, that's all. Thank you!",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "You're welcome! I'm glad I could help. If you have any more questions or need further assistance, feel free to ask.",
          },
        ],
      },
    ],
    after: [
      {
        who: "staff",
        steps: [
          {
            text: "Hello, how can I help you today?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "Hi! I bought a pair of jeans, but they are too small. I'd like to return them.",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "I can help you with that. Can I have your full name or account ID?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "Aaliyah Okafor",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            tool: "pull-up-account",
            details: ["aaliyah okafor"],
          },
          {
            text: "Thank you Aaliyah. Can I also have your username, email address, and order ID?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "aokafor21, aokafor21@email.com, 7284910035",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            tool: "validate-purchase",
            details: ["aokafor21", "aokafor21@email.com", "7284910035"],
          },
          {
            text: "Thank you. What is your membership level?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "gold",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            tool: "membership",
            details: ["gold"],
          },
          {
            text: "Great, I can offer you a return for the jeans. Can I have your address for the shipping label?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "418 Lincoln Ave, Newark, CA 35691",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            tool: "enter-details",
            details: ["418 lincoln ave, newark, ca 35691"],
          },
          {
            text: "How would you like to process your return? By mail, in store, or at a drop off center?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "By mail, please.",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            tool: "update-order",
            details: ["by mail"],
          },
          {
            text: "Great, your return has been processed. Is there anything else I can help you with today?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "No, that's all. Thank you!",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "You're welcome. Have a great day!",
          },
        ],
      },
    ],
  },
  password: {
    before: [
      {
        who: "staff",
        steps: [
          {
            text: "Hello, how can I help you today?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "Hello, I forgot my password and can't get into my account.",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Hello, I'm sorry to hear that. Can you please tell me what happened?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "Thabo Walker",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Thabo Walker is a former South African footballer who played for the national team.",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "twalker88",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Twalker88 is a former South African footballer who played for the national team.",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "My PIN is 730164.",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Your PIN is 730164.",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "No, that's all. Thank you!",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Thank you for your help.",
          },
        ],
      },
    ],
    after: [
      {
        who: "staff",
        steps: [
          {
            text: "Hello, how can I help you today?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "Hello, I forgot my password and can't get into my account.",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "I can help you with that. Can I have your full name or account ID?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "Thabo Walker",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            tool: "pull-up-account",
            details: ["thabo walker"],
          },
          {
            text: "Thank you, can I have your username?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "twalker88",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            tool: "enter-details",
            details: ["twalker88"],
          },
          {
            text: "I will need your PIN number to generate a new password for you.",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "My PIN is 730164.",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            tool: "make-password",
            details: [],
          },
          {
            text: "Your new password is {password}",
          },
          {
            text: "Is there anything else I can help you with today?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "No, that's all. Thank you!",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Have a great day!",
          },
        ],
      },
    ],
  },
  parcel: {
    before: [
      {
        who: "staff",
        steps: [
          {
            text: "Hello, how can I help you today?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "My parcel never arrived. The website says it was delivered.",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "I'm sorry to hear that. Please let me know if you need any further assistance.",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "Mia Kowalski",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Mia Kowalski",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "mkowalski7, mkowalski7@email.com, 5562038174",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Mia Kowalski",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "It says delivered, but it isn't here.",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "I'm sorry to hear that. Please let me know if you need any further assistance.",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "93 Kennedy Street, La Fayette, MI 47590",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "93 Kennedy Street, La Fayette, MI 47590",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "No, that's all. Thank you!",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Thank you so much for your help. I'm glad I could assist you.",
          },
        ],
      },
    ],
    after: [
      {
        who: "staff",
        steps: [
          {
            text: "Hello, how can I help you today?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "My parcel never arrived. The website says it was delivered.",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Okay, I can help you with that. Can I have your full name or account ID?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "Mia Kowalski",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            tool: "pull-up-account",
            details: ["mia kowalski"],
          },
          {
            text: "Thank you, can I have your username, email address, and order ID?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "mkowalski7, mkowalski7@email.com, 5562038174",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            tool: "validate-purchase",
            details: ["mkowalski7", "mkowalski7@email.com", "5562038174"],
          },
          {
            text: "Thank you, what is the shipping status of your order?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "It says delivered, but it isn't here.",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Okay, I can ship a new order to you. Can I have your address?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "93 Kennedy Street, La Fayette, MI 47590",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            tool: "update-order",
            details: ["93 kennedy street, la fayette, mi 47590"],
          },
          {
            text: "Okay, I have sent a new order to you. Is there anything else I can help you with today?",
          },
        ],
      },
      {
        who: "customer",
        steps: [
          {
            text: "No, that's all. Thank you!",
          },
        ],
      },
      {
        who: "staff",
        steps: [
          {
            text: "Have a great day!",
          },
        ],
      },
    ],
  },
};
