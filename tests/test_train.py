import copy

import torch

from redress.model import encode
from redress.train import Recipe, collate, losses_of, train, with_lora


def test_the_loss_ignores_what_the_customer_says(model, tokenizer, chats):
    ids, labels = encode(tokenizer, chats[0])
    batch = collate([(ids, labels)], "cpu")
    logits = model(batch["input_ids"]).logits[0, :-1].detach()
    wanted = [-float(logits[k - 1].log_softmax(-1)[label]) for k, label in enumerate(labels) if label != -100]
    assert torch.allclose(losses_of(model, batch), torch.tensor(wanted), atol=1e-4)


def test_padding_changes_nothing(model, tokenizer, chats):
    short, long = encode(tokenizer, chats[0]), encode(tokenizer, chats[1])
    long = (long[0] + long[0], long[1] + long[1])
    alone = losses_of(model, collate([short], "cpu"))
    together = losses_of(model, collate([short, long], "cpu"))[: len(alone)]
    assert torch.allclose(alone, together, atol=1e-4)


def test_a_model_learns(model, tokenizer, chats):
    recipe = Recipe("tiny", rank=0, epochs=10, rate=6e-3, batch=1500, renamed=0)
    before = copy.deepcopy(model)
    trained, history = train(model, tokenizer, recipe, chats[:32], chats[32:])
    assert history["dev"][-1][1] < 0.6 * history["dev"][0][1]
    assert history["trained"] == sum(weight.numel() for weight in trained.parameters())
    batch = collate([encode(tokenizer, chats[39])], "cpu")
    assert losses_of(trained, batch).mean() < 0.5 * losses_of(before, batch).mean()


def test_the_same_seed_gives_the_same_model(tokenizer, chats):
    from helpers import tiny_model

    recipe = Recipe("tiny", rank=4, epochs=1, batch=1500, renamed=0)
    one, two = (train(tiny_model(tokenizer), tokenizer, recipe, chats, chats[:4])[1]["dev"] for _ in range(2))
    assert one == two


def test_lora_only_trains_its_own_weights_and_melts_into_the_model(model, tokenizer, chats):
    before = copy.deepcopy(model)
    recipe = Recipe("tiny", rank=4, epochs=2, rate=1e-2, batch=1500, renamed=0)
    trained, history = train(model, tokenizer, recipe, chats, chats[:4])
    assert history["trained"] < 0.3 * sum(weight.numel() for weight in before.parameters())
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
    batch = collate([encode(tokenizer, chats[0])], "cpu")
    apart = losses_of(lora, batch)
    assert torch.allclose(apart, losses_of(lora.merge_and_unload(), batch), atol=1e-3)
