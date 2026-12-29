import copy
import json
import re
from pathlib import Path

import pytest
import torch
from helpers import tiny_model

from redress.chats import load
from redress.cli import save_model
from redress.exam import choices, moments
from redress.model import before_step, encode
from redress.train import Reader, Recipe, average, learn, lessons, losses_of, rate_at, with_lora

ROOT = Path(__file__).parent.parent
QUICK = Recipe("tiny", rounds=1, parts=2, rate=6e-3, batch=1500)


def loss(model, tokenizer, chats) -> float:
    with torch.no_grad():
        return float(losses_of(model, [encode(tokenizer, chat) for chat in chats]).mean())


def test_the_workflow_has_as_many_rounds_as_the_recipe():
    recipe = Recipe.read(ROOT / "recipe.json")
    rounds = re.findall(r"^      round: (\d+)$", (ROOT / ".github/workflows/train.yml").read_text(), re.MULTILINE)
    assert list(map(int, rounds)) == list(range(1, recipe.rounds + 1))


def test_the_computers_share_all_chats_and_no_chat_twice():
    recipe = Recipe("tiny", parts=7)
    parts = [lessons(recipe, 2, part) for part in range(7)]
    ids = [chat.id for part in parts for chat in part]
    assert sorted(ids) == sorted(chat.id for chat in load("train"))
    assert [chat.id for chat in lessons(recipe, 3, 0)] != [chat.id for chat in parts[0]]


def test_the_learning_rate_starts_carefully_and_falls_from_round_to_round():
    recipe = Recipe("tiny", rounds=3, rate=1.0)
    rates = [[rate_at(recipe, turn, step, 100) for step in range(100)] for turn in (1, 2, 3)]
    for one in rates:
        assert one[0] < 0.15 * max(one)
        assert one[12:] == sorted(one[12:], reverse=True)
    assert 1 > max(rates[0]) > max(rates[1]) > max(rates[2]) > rates[2][-1] > 0
    assert rates[2][-1] < 0.03


def test_the_loss_ignores_what_the_customer_says(model, tokenizer, chats):
    ids, labels = encode(tokenizer, chats[0])
    logits = model(torch.tensor([ids])).logits[0, :-1].detach()
    wanted = [-float(logits[k - 1].log_softmax(-1)[label]) for k, label in enumerate(labels) if label != -100]
    assert torch.allclose(losses_of(model, [(ids, labels)]), torch.tensor(wanted), atol=1e-4)


def test_a_longer_chat_in_the_same_batch_changes_nothing(model, tokenizer, chats):
    short, long = encode(tokenizer, chats[0]), encode(tokenizer, chats[1])
    long = (long[0] + long[0], long[1] + long[1])
    alone = losses_of(model, [short])
    assert torch.allclose(alone, losses_of(model, [short, long])[: len(alone)], atol=1e-4)


def test_the_average_of_two_copies_has_learned_too(model, tokenizer, chats, tmp_path):
    before = loss(model, tokenizer, chats[36:])
    for part in (0, 1):
        copied, report = learn(copy.deepcopy(model), tokenizer, QUICK, 1, part, chats[part:36:2] * 8)
        assert len(report["losses"]) > 10
        assert loss(copied, tokenizer, chats[36:]) < 0.8 * before
        save_model(copied, tokenizer, tmp_path / str(part))
    weights = average([tmp_path / "0", tmp_path / "1"])
    model.load_state_dict(weights, strict=False)
    assert loss(model, tokenizer, chats[36:]) < 0.8 * before


def test_an_average_is_an_average(tokenizer, tmp_path):
    one, two = tiny_model(tokenizer), tiny_model(tokenizer)
    with torch.no_grad():
        for a, b in zip(one.parameters(), two.parameters(), strict=True):
            a.fill_(1.0)
            b.fill_(4.0)
    save_model(one, tokenizer, tmp_path / "one")
    save_model(two, tokenizer, tmp_path / "two")
    mean = average([tmp_path / "one", tmp_path / "two", tmp_path / "one"])
    assert all(torch.allclose(weight, torch.tensor(2.0)) for weight in mean.values())


def test_the_same_recipe_gives_the_same_model(tokenizer, chats):
    recipe, weights = Recipe("tiny", rounds=1, rate=6e-3, batch=1500, rank=4), []
    for noise in (1, 2):
        model = tiny_model(tokenizer)
        # Whatever happened before the training must not matter.
        torch.manual_seed(noise)
        trained, _ = learn(model, tokenizer, recipe, 1, 0, chats)
        weights.append(list(trained.parameters()))
    assert all(torch.equal(one, two) for one, two in zip(*weights, strict=True))


def test_lora_melts_into_the_model(model, tokenizer, chats):
    before = copy.deepcopy(model)
    trained, _ = learn(model, tokenizer, Recipe("tiny", rounds=1, rate=1e-2, batch=1500, rank=4), 1, 0, chats)
    assert not hasattr(trained, "peft_config")
    assert [name for name, _ in trained.named_parameters()] == [name for name, _ in before.named_parameters()]
    same = [torch.equal(a, b) for a, b in zip(trained.parameters(), before.parameters(), strict=True)]
    assert any(same)
    assert not all(same)


def test_a_melted_model_says_the_same(model, tokenizer, chats):
    lora = with_lora(model, 4)
    for name, weight in lora.named_parameters():
        if "lora_B" in name:
            torch.nn.init.normal_(weight, std=0.02)
    lora.eval()
    apart = losses_of(lora, [encode(tokenizer, chats[0])])
    assert torch.allclose(apart, losses_of(lora.merge_and_unload(), [encode(tokenizer, chats[0])]), atol=1e-3)


def test_a_pick_is_the_reply_with_the_most_likely_words(model, tokenizer, chats, monkeypatch):
    monkeypatch.setattr("redress.train.has_short_floats", lambda: False)
    reader = Reader(model, tokenizer)
    for choice in choices(moments(chats), 5):
        start = reader.tokens(before_step(choice.question.turns, choice.question.done))
        means = []
        for reply in choice.replies:
            words = reader.tokens(reply)
            chances = model(torch.tensor([start + words])).logits[0].detach().log_softmax(-1)
            means.append(sum(float(chances[len(start) + k - 1, word]) for k, word in enumerate(words)) / len(words))
        assert reader.pick([(choice.question, choice.replies)]) == [means.index(max(means))]


def test_a_recipe_with_a_typo_is_refused(tmp_path):
    file = tmp_path / "recipe.json"
    file.write_text(json.dumps({"base": "tiny", "learning-rate": 1}))
    with pytest.raises(TypeError):
        Recipe.read(file)
