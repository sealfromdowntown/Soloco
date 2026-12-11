from types import SimpleNamespace

import pytest

from app.db import create_all, make_engine, make_sessionmaker


@pytest.fixture
async def session(tmp_path):
    engine = make_engine(f"sqlite+aiosqlite:///{tmp_path}/t.db")
    await create_all(engine)
    async with make_sessionmaker(engine)() as s:
        yield s
    await engine.dispose()


class FakeMessage:
    def __init__(self, content=None, tool_calls=None):
        self._d = {"role": "assistant"}
        if content is not None:
            self._d["content"] = content
        if tool_calls:
            self._d["tool_calls"] = tool_calls

    def model_dump(self, exclude_none=True):
        return dict(self._d)


def tool_call(id_, name, args_json):
    return {"id": id_, "type": "function", "function": {"name": name, "arguments": args_json}}


class FakeClient:
    """Scripted stand-in for openai.AsyncOpenAI: returns the given messages in order."""

    def __init__(self, messages, prompt_tokens=1000, completion_tokens=100):
        self._msgs = list(messages)
        self._usage = SimpleNamespace(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            prompt_tokens_details=SimpleNamespace(cached_tokens=0),
        )
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        m = self._msgs.pop(0)
        return SimpleNamespace(usage=self._usage, choices=[SimpleNamespace(message=m)])
