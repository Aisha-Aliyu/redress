![Redress, a support desk that fits in your pocket. A blue polo shirt hangs on a rail, with a phone in its chest pocket](docs/pictures/banner.jpg)

# Redress

Redress is a small language model that learned one job: the support desk of a clothes shop. It answers customers, asks for what it needs, and uses the shop's 21 tools with the right details. It has 135 million weights, so it runs in the browser on a phone, without a server.

Talk to it: [talk-to-redress.vercel.app](https://talk-to-redress.vercel.app). The model itself is on [Hugging Face](https://huggingface.co/Humsy/redress).

To redress something means to put it right, and that is what a support desk is for.

## What the training changed

The same questions about 1,001 chats that no candidate had seen, at every point where the real staff did something:

| | Before the training, with long instructions | Classifier and rules, no language model | Qwen3-8B with the same long instructions | Redress |
| --- | --- | --- | --- | --- |
| The right tool with the right details | 28% (24% to 31%) | 47% (45% to 50%) | 73% (69% to 78%) | 76% (75% to 78%) |
| The right tool, whatever the details | 46% (42% to 50%) | 87% (85% to 88%) | 81% (77% to 85%) | 86% (84% to 88%) |
| Knows whether to talk, wait or use a tool | 60% (58% to 62%) | 77% (76% to 78%) | 63% (61% to 65%) | 77% (77% to 78%) |
| Finds the real reply among 20 | 10% (6% to 14%) | | | 32% (28% to 36%) |

The training took the model from 28% to 76%. That is level with a model 60 times its size. A classifier picks the tool just as well, but it only gets the details right in 47% of the cases, and it can't talk.

The long instructions list all tools and show a whole example chat. They also have the right page of the handbook, so these two models know from the start what the customer is going to want. Redress has to find that out in the chat.

The ranges show where the truth lies in 95 of 100 cases. The two models that only got instructions are slow on ordinary computers, so they answered for 200 of the chats. On exactly these 200, Redress gets 76% and Qwen3-8B 73%, which is too close to call a winner. With customers whose names never came up in the training, Redress still gets 71%.

## How it was trained

The model started as [SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct). Then all of its weights were trained on 8,021 support chats, four times each.

There was no graphics card. Ten of GitHub's free computers shared the work: each one trained its own copy of the model on a tenth of the chats. After every round, the ten copies were averaged into one, and all ten went on from there. This took two hours. One of these computers alone would have needed almost ten.

| Round | One copy alone | Average of all ten |
| --- | --- | --- |
| 1 | 1.351 | 1.248 |
| 2 | 1.242 | 1.175 |
| 3 | 1.177 | 1.144 |
| 4 | 1.145 | 1.139 |

The numbers say how surprised the model was by what the real staff did next, in chats that it hadn't learned from. Lower is better. In every round, the average knew more than a single copy.

## How it works

A chat is plain text, and every line that the model writes is one step. A line that starts with `>` uses a tool:

```
Customer:  Aaliyah Okafor
Model:     > pull-up-account: aaliyah okafor
           Thank you Aaliyah. Can I also have your username, email address, and order ID?
Customer:  aokafor21, aokafor21@email.com, 7284910035
Model:     > validate-purchase: aokafor21; aokafor21@email.com; 7284910035
           Thank you. What is your membership level?
```

The model only suggests. On the website, [ordinary code](site/public/src/desk/shop.js) checks every tool call. Money, a new password or a change to an order takes two of the customer's details that fit, and nobody gets back more than they paid. Codes and passwords come from the shop, because the model leaves a gap for them.

[Decisions](docs/decisions.md) has the reasons behind all of this, and what each choice costs.

## Run it

You need [uv](https://docs.astral.sh/uv/) for the model and [Node](https://nodejs.org) 22 or newer for the website.

```shell
git clone https://github.com/Aisha-Aliyu/redress
cd redress
uv sync
uv run redress --help

cd site
npm install
npm start
```

| Command | What it does |
| --- | --- |
| `uv run pytest` | Tests the chats, the exam and the training, with a tiny model that learns in seconds |
| `uv run redress learn 1 0 --limit 100` | Trains for a few minutes on 100 chats |
| `uv run redress exam try model.gguf` | Gives the exam to a model |
| `npm test` and `npm run test:browser` | Test the website, in the folder `site`. The second one needs Google Chrome |

To train your own version, fork the repository, change [`recipe.json`](recipe.json) on a branch that starts with `train`, and push it. The results arrive on the branch `runs`.

## Where things are

| Place | What is in it |
| --- | --- |
| [`src/redress/chats.py`](src/redress/chats.py) | Downloads the chats and gets them ready |
| [`src/redress/train.py`](src/redress/train.py) | One round on one computer, and the average |
| [`src/redress/exam.py`](src/redress/exam.py) | The questions and the grades |
| [`src/redress/simple.py`](src/redress/simple.py), [`prompt.py`](src/redress/prompt.py) | The rivals: a classifier, and the best instructions for models without training |
| [`src/redress/packed.py`](src/redress/packed.py) | Shrinks the model and runs it with llama.cpp |
| [`.github/workflows`](.github/workflows) | The training on ten computers |
| [`results`](results) | Every number that this page and the website show |
| [`site`](site) | The website, in plain JavaScript |

## Limits

- About one in four tool calls in the exam is wrong. Some of them would be fine in a real shop, because two people don't always do the same thing either. Many wouldn't.
- It expects an answer to its question. Tell it your membership level when it asks where the parcel is, and it writes down "silver" as the place of the parcel. Give it your name in the first message, and it asks for your name.
- It can make things up, like an email address that nobody gave. It also mistypes long IDs now and then. The shop's code stops both, because no customer has these details.
- It doesn't see what the shop's computer answers. The chats that it learned from don't show that either.
- It learned from people who were paid to play a customer and the staff. Real customers write differently.
- It only speaks English, and it knows nothing outside of this shop.

## Thanks

- [SmolLM2](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct) by Hugging Face is the model that this one started as (Apache 2.0).
- The [Action-Based Conversations Dataset](https://github.com/asappresearch/abcd) by ASAPP Research has the 10,000 chats (MIT). They are from a [paper](https://arxiv.org/abs/2104.00783) by Derek Chen and others.
- [llama.cpp](https://github.com/ggml-org/llama.cpp) and [wllama](https://github.com/ngxson/wllama) run it in the browser (MIT).

## License

The code is under the [MIT license](LICENSE). The model is under Apache 2.0, like the one it started as.
