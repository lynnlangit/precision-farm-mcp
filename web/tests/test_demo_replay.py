"""The web demo's build tools (scripts/demo_site): Gemma's recorded replies
are found again whatever changes between runs, a missing one is never
mistaken for "the model isn't running", and nothing from this computer
reaches the published page. No model, servers or browser."""

from __future__ import annotations

import json
import sys

import ollama
import pytest

from farm_host.farms import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts" / "demo_site"))

import build  # noqa: E402
import demo_env  # noqa: E402
import gemma_replay  # noqa: E402
import record  # noqa: E402

MESSAGES = [{"role": "user", "content": "How dry was 2018?"}]


def fake_reply(content: str):
    return ollama.ChatResponse(
        model="gemma3:4b", done=True, eval_count=12, message={"role": "assistant", "content": content}
    )


@pytest.fixture
def ollama_restored(monkeypatch):
    """install() patches the ollama package; put it back after each test."""
    for name in ("chat", "generate"):
        monkeypatch.setattr(ollama, name, getattr(ollama, name))
    for name in ("list", "pull"):
        monkeypatch.setattr(ollama.Client, name, getattr(ollama.Client, name))


def recorded(tmp_path, monkeypatch, content="It was dry.", messages=MESSAGES):
    replies = gemma_replay.Replies(tmp_path / "r.jsonl", "record")
    monkeypatch.setattr(replies, "_real_chat", lambda **k: fake_reply(content))
    replies.chat(model="gemma3:4b", messages=messages, options={"temperature": 0})
    replies.save()
    return tmp_path / "r.jsonl"


def test_a_recorded_reply_plays_back(tmp_path, monkeypatch):
    path = recorded(tmp_path, monkeypatch)
    replies = gemma_replay.Replies(path, "replay")
    response = replies.chat(model="gemma3:4b", messages=MESSAGES, options={"temperature": 0})
    assert response.message.content == "It was dry."
    assert response.eval_count == 12  # the app logs these timings
    assert replies.missing == []


def test_a_missing_reply_is_not_a_connection_error(tmp_path):
    replies = gemma_replay.Replies(tmp_path / "none.jsonl", "replay")
    with pytest.raises(gemma_replay.NotRecorded) as caught:
        replies.chat(model="gemma3:4b", messages=MESSAGES)
    # The app turns these two into a polite "the model isn't running"
    # answer; a missing recording must never be shown as one.
    assert not isinstance(caught.value, (ConnectionError, ollama.ResponseError))
    assert len(replies.missing) == 1


def test_a_different_question_is_a_different_reply(tmp_path, monkeypatch):
    path = recorded(tmp_path, monkeypatch)
    replies = gemma_replay.Replies(path, "replay")
    with pytest.raises(gemma_replay.NotRecorded):
        replies.chat(model="gemma3:4b", messages=[{"role": "user", "content": "How wet was 2019?"}],
                     options={"temperature": 0})


def test_timestamps_and_farm_folders_dont_change_the_key(tmp_path):
    replies = gemma_replay.Replies(tmp_path / "r.jsonl", "replay", farm_roots=("/a/data/synthetic",))

    def key(text):
        return replies.key("gemma3:4b", [{"role": "user", "content": text}])

    assert key('{"built_at": "2026-12-10T15:11:21.5+00:00"}') == key(
        '{"built_at": "2025-01-02T03:04:05Z"}'
    )
    assert key("read /a/data/synthetic/yield.csv") == key(f"read {REPO_ROOT}/yield.csv")
    assert key("2018 rain") != key("2019 rain")


def test_saved_replies_are_sorted_and_pruned(tmp_path, monkeypatch):
    replies = gemma_replay.Replies(tmp_path / "r.jsonl", "record")
    monkeypatch.setattr(replies, "_real_chat", lambda **k: fake_reply("x"))
    for q in ("b", "a", "c"):
        replies.chat(model="m", messages=[{"role": "user", "content": q}])
    assert replies.save() == 3
    keys = [json.loads(line)["key"] for line in (tmp_path / "r.jsonl").read_text().splitlines()]
    assert keys == sorted(keys)

    again = gemma_replay.Replies(tmp_path / "r.jsonl", "replay")
    again.chat(model="m", messages=[{"role": "user", "content": "a"}])
    assert again.save(prune=True) == 1


def test_install_routes_ollama_through_the_replies(tmp_path, monkeypatch, ollama_restored):
    path = recorded(tmp_path, monkeypatch)
    gemma_replay.install("replay", path)
    assert ollama.chat(model="gemma3:4b", messages=MESSAGES, options={"temperature": 0},
                       keep_alive="60m").message.content == "It was dry."
    assert ollama.generate(model="gemma3:4b", prompt="") is None  # warming up does nothing
    # The app's setup and prerequisite checks see the model as pulled.
    assert [m.model for m in ollama.Client().list().models] == ["gemma3:4b"]


def test_auto_approval_refuses_folders_it_didnt_make(tmp_path):
    with pytest.raises(SystemExit):
        demo_env.approve_generated(tmp_path, tmp_path / "confirmed.json")


def test_demo_farms_never_point_at_data(monkeypatch):
    from farm_host import farms

    monkeypatch.setattr(farms, "FARMS", dict(farms.FARMS))
    monkeypatch.setattr(demo_env, "FARMS", farms.FARMS)
    demo_env.use_demo_farms()
    for farm in farms.FARMS.values():
        assert farm.data_dir.is_relative_to(demo_env.DATA)
        assert farm.confirm_store.is_relative_to(demo_env.DATA)


@pytest.mark.parametrize("scrub", [record.scrub, build.scrub])
def test_no_folder_from_this_computer_on_the_page(scrub):
    text = (
        f'<code>{REPO_ROOT}/demo/.build/data/synthetic/</code> '
        f'title="found under {REPO_ROOT}/data/synthetic-clean"'
    )
    out = scrub(text)
    assert str(REPO_ROOT) not in out
    assert "<code>data/synthetic/</code>" in out


def test_every_click_on_an_answer_is_followed():
    rec = {
        "followups": ["Why was East 80 a bad year?"],
        "map": '<g data-ask="Was East 80 a bad field or just a bad year?">',
        "answer": '<button data-ask="Do the yield monitor and scale tickets agree on East 80 in 2020?">',
    }
    assert record.clicks(rec) == [
        "Why was East 80 a bad year?",
        "Was East 80 a bad field or just a bad year?",
        "Do the yield monitor and scale tickets agree on East 80 in 2020?",
    ]
