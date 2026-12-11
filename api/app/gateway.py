"""Model gateway: the only place that holds the API key and talks to the model.

Every call is priced, capped and recorded as a `model_call` event. Replay swaps in
ReplayGateway, which serves recorded responses and makes no network calls.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .db import Event
from .events import append_event

# USD per 1M tokens: (input, output, cached input). Check these against the official
# pricing page before trusting any cost number. GPT-6.2 Sol values were read from it in Dec 2026.
PRICES: dict[str, tuple[float, float, float]] = {
    "gpt-6.2-sol": (2.00, 10.00, 0.10),
}


class BudgetExceeded(Exception):
    pass


@dataclass
class ChatResult:
    message: dict  # {"role": "assistant", "content": str|None, "tool_calls": [...]|None}
    cost_usd: float


def price_call(model: str, input_tokens: int, cached_tokens: int, output_tokens: int) -> float:
    if model not in PRICES:
        raise KeyError(f"No price for model {model!r}. Add it to PRICES so caps stay honest.")
    p_in, p_out, p_cached = PRICES[model]
    fresh = max(input_tokens - cached_tokens, 0)
    return (fresh * p_in + cached_tokens * p_cached + output_tokens * p_out) / 1_000_000


async def run_spend(session: AsyncSession, run_id: str) -> float:
    rows = await session.scalars(
        select(Event).where(Event.run_id == run_id, Event.kind == "model_call")
    )
    return sum(e.payload.get("cost_usd", 0.0) for e in rows)


class ModelGateway:
    def __init__(self, client, cap_usd_per_run: float | None = None):
        self.client = client  # an openai.AsyncOpenAI (or anything with the same shape)
        self.cap = cap_usd_per_run if cap_usd_per_run is not None else settings.cap_usd_per_run

    async def chat(
        self,
        session: AsyncSession,
        run_id: str,
        model: str,
        messages: list[dict],
        tools: list[dict] | None = None,
    ) -> ChatResult:
        spent = await run_spend(session, run_id)
        if spent >= self.cap:
            raise BudgetExceeded(f"Run {run_id} spent ${spent:.2f}, cap ${self.cap:.2f}")
        kwargs = {"model": model, "messages": messages}
        if tools:
            kwargs["tools"] = tools
        resp = await self.client.chat.completions.create(**kwargs)
        usage = resp.usage
        cached = getattr(getattr(usage, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        cost = price_call(model, usage.prompt_tokens, cached, usage.completion_tokens)
        msg = resp.choices[0].message.model_dump(exclude_none=True)
        await append_event(
            session,
            run_id,
            "model_call",
            {
                "model": model,
                "input_tokens": usage.prompt_tokens,
                "cached_tokens": cached,
                "output_tokens": usage.completion_tokens,
                "cost_usd": cost,
                "request": {"messages": messages, "tools": tools},
                "response": msg,
            },
        )
        return ChatResult(message=msg, cost_usd=cost)


class ReplayGateway:
    """Mock replay: serves recorded model responses in order. No network, no cost."""

    def __init__(self, recorded: list[Event]):
        self._responses = [e.payload["response"] for e in recorded if e.kind == "model_call"]
        self._i = 0

    async def chat(self, session, run_id, model, messages, tools=None) -> ChatResult:
        if self._i >= len(self._responses):
            raise RuntimeError("Replay ran past the recorded model calls (agent diverged)")
        msg = self._responses[self._i]
        self._i += 1
        await append_event(
            session,
            run_id,
            "model_call",
            {
                "model": model,
                "replayed": True,
                "cost_usd": 0.0,
                "response": msg,
            },
        )
        return ChatResult(message=msg, cost_usd=0.0)
