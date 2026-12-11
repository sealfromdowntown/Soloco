import json

import pytest

from app.builder.loop import run_builder
from app.events import create_run, list_events
from app.gateway import BudgetExceeded, ModelGateway, ReplayGateway, price_call
from tests.conftest import FakeClient, FakeMessage, tool_call


def test_price_call():
    # 1M fresh in + 1M out on gpt-6.2-sol = $2 + $10
    assert price_call("gpt-6.2-sol", 1_000_000, 0, 1_000_000) == pytest.approx(12.0)
    # cached tokens are billed at the cached rate
    assert price_call("gpt-6.2-sol", 1_000_000, 1_000_000, 0) == pytest.approx(0.10)


def test_unknown_model_has_no_price():
    with pytest.raises(KeyError):
        price_call("mystery", 1, 0, 1)


async def test_events_are_sequenced(session):
    await create_run(session, "r1", "w", "builder", "do a thing")
    evs = await list_events(session, "r1")
    assert [e.seq for e in evs] == [0]
    assert evs[0].kind == "run_started"


async def test_cap_stops_run(session):
    await create_run(session, "r1", "w", "builder", "t")
    gw = ModelGateway(
        FakeClient([FakeMessage("a"), FakeMessage("b")], prompt_tokens=1_000_000),
        cap_usd_per_run=1.0,
    )
    await gw.chat(session, "r1", "gpt-6.2-sol", [{"role": "user", "content": "x"}])  # $2
    with pytest.raises(BudgetExceeded):
        await gw.chat(session, "r1", "gpt-6.2-sol", [{"role": "user", "content": "x"}])


def SCRIPT():
    return [
        FakeMessage(
            tool_calls=[
                tool_call("c1", "write_file", json.dumps({"path": "a.txt", "content": "hi"}))
            ]
        ),
        FakeMessage(tool_calls=[tool_call("c2", "run_command", json.dumps({"cmd": "cat a.txt"}))]),
        FakeMessage(content="done"),
    ]


async def test_builder_run_and_approval(session, tmp_path):
    await create_run(session, "r1", "w", "builder", "write a file")
    gw = ModelGateway(FakeClient(SCRIPT()))
    asked = []

    async def approver(action, detail):
        asked.append(detail)
        return True

    out = await run_builder(
        session, "r1", gw, "write a file", tmp_path / "ws", approver, model="gpt-6.2-sol"
    )
    assert out == "done"
    assert (tmp_path / "ws" / "a.txt").read_text() == "hi"
    assert asked == [{"cmd": "cat a.txt"}]
    kinds = [e.kind for e in await list_events(session, "r1")]
    assert kinds[-1] == "run_finished" and "approval_decided" in kinds


async def test_denied_command_is_reported(session, tmp_path):
    await create_run(session, "r1", "w", "builder", "t")
    gw = ModelGateway(FakeClient(SCRIPT()))

    async def deny(action, detail):
        return False

    await run_builder(session, "r1", gw, "t", tmp_path / "ws", deny, model="gpt-6.2-sol")
    results = [e for e in await list_events(session, "r1") if e.kind == "tool_result"]
    assert results[-1].payload["result"] == "denied by founder"


async def test_mock_replay_reproduces_run(session, tmp_path):
    await create_run(session, "r1", "w", "builder", "t")
    gw = ModelGateway(FakeClient(SCRIPT()))

    async def yes(a, d):
        return True

    await run_builder(session, "r1", gw, "t", tmp_path / "ws1", yes, model="gpt-6.2-sol")
    recorded = await list_events(session, "r1")

    await create_run(session, "r2", "w", "builder", "t")
    out = await run_builder(
        session, "r2", ReplayGateway(recorded), "t", tmp_path / "ws2", yes, model="gpt-6.2-sol"
    )
    assert out == "done"
    assert (tmp_path / "ws2" / "a.txt").read_text() == "hi"
