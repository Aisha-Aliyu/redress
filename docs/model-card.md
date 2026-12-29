---
license: apache-2.0
language: en
base_model: HuggingFaceTB/SmolLM2-135M-Instruct
base_model_relation: finetune
pipeline_tag: text-generation
library_name: transformers
tags:
  - customer-support
  - tool-use
  - gguf
---

# Redress

A language model with 135 million weights that learned one job: the support desk of a clothes shop. It answers customers and decides which of the shop's tools to use, with which details. It is small enough to run in a browser on a phone.

- Try it: https://talk-to-redress.vercel.app
- Code, training and tests: https://github.com/Aisha-Aliyu/redress

## Results

All numbers come from {chats} chats that the model never saw. The ranges show where the truth lies in 95 of 100 cases.

| | Before the training, with long instructions | Classifier and rules | Qwen3-8B with long instructions | Redress |
|---|---|---|---|---|
{table}

The two models with long instructions took the exam with {big_chats} of the chats, because they are slow on a computer without a graphics card.

## How to use it

The model reads a chat in the ChatML format and writes one step per line. A line that starts with `>` uses a tool.

```
<|im_start|>system
You work at the support desk of Redress, a clothes shop.<|im_end|>
<|im_start|>assistant
Hello, how can I help you today?<|im_end|>
<|im_start|>user
Hi! I bought a pair of jeans, but they are too small. I'd like to return them.<|im_end|>
<|im_start|>assistant
I can help you with that. Can I have your full name or account ID?<|im_end|>
<|im_start|>user
Aaliyah Okafor<|im_end|>
<|im_start|>assistant
> pull-up-account: aaliyah okafor
Thank you Aaliyah. Can I also have your username, email address, and order ID?<|im_end|>
```

Start with the greeting, because the staff said hello first in most of the chats that the model has learned from.

A turn ends right after its last word, so look at the chance of `<|im_end|>` before you add a line break. From 50% on, it is the customer's turn. Otherwise add the line break and compare the chance of `>` with the chances of all other tokens together. The most likely single token is the wrong thing to look at there, because hundreds of words can start a reply. Write tool lines without any randomness.

Codes, passwords and user names that only the shop's computer can know come out as `{code}`, `{password}` and `{username}`. Your program has to fill them in.

## Training

- Base model: SmolLM2-135M-Instruct by Hugging Face (Apache 2.0)
- Data: 8,021 chats of the Action-Based Conversations Dataset by ASAPP Research (MIT). Two people played customer and staff in each of them, so these aren't chats of a real shop.
- Method: all weights, on ten computers without a graphics card. Each one trained on a tenth of the chats. After each of the four rounds, their copies of the model were averaged.

## Limits

- About one in four tool calls in the exam is wrong, so a program has to check every one of them. Never let it move money on its own.
- It expects an answer to its question. If the customer says something else, it may write down the wrong thing.
- It can make up details, and it mistypes long IDs now and then.
- It learned from people who were paid to play a customer and the staff. Real customers write differently.
- It only speaks English, and it knows nothing outside of this shop.
