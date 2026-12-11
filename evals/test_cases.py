"""Replays every case in evals/cases with recorded responses and checks assertions."""

import json
from pathlib import Path

import pytest
from app.builder.loop import run_builder
from app.db import create_all, make_engine, make_sessionmaker
from app.events import create_run
from app.gateway import ReplayGateway

CASES = sorted((Path(__file__).parent / "cases").glob("*.json"))


class _Ev:
    kind = "model_call"

    def __init__(self, response):
        self.payload = {"response": response}


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
async def test_case(path, tmp_path):
    case = json.loads(path.read_text())
    engine = make_engine(f"sqlite+aiosqlite:///{tmp_path}/e.db")
    await create_all(engine)
    async with make_sessionmaker(engine)() as s:
        await create_run(s, "r", "w", "builder", case["task"])
        gw = ReplayGateway([_Ev(r) for r in case["recorded_responses"]])

        async def yes(a, d):
            return True

        final = await run_builder(
            s, "r", gw, case["task"], tmp_path / "ws", yes, model="gpt-6.2-sol"
        )
    for a in case["assertions"]:
        if a["type"] == "final_message_contains":
            assert a["text"] in final
        else:
            raise AssertionError(f"unknown assertion type {a['type']}")
    await engine.dispose()
