"""Event schema v1. Agree this with your friend before building on it.

Every event has: run_id, seq (0,1,2...), kind, payload. Kinds:
  run_started   {task, agent}
  model_call    {model, input_tokens, cached_tokens, output_tokens, cost_usd, request, response}
  tool_call     {name, args}
  tool_result   {name, result, is_error}
  approval_requested {action, detail}
  approval_decided   {approved, by}
  message       {role, text}
  run_finished  {status, reason?}
"""

from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import Event, Run

Kind = Literal[
    "run_started",
    "model_call",
    "tool_call",
    "tool_result",
    "approval_requested",
    "approval_decided",
    "message",
    "run_finished",
]


async def append_event(session: AsyncSession, run_id: str, kind: Kind, payload: dict) -> Event:
    last = await session.scalar(select(func.max(Event.seq)).where(Event.run_id == run_id))
    ev = Event(run_id=run_id, seq=(last + 1) if last is not None else 0, kind=kind, payload=payload)
    session.add(ev)
    await session.commit()
    return ev


async def list_events(session: AsyncSession, run_id: str) -> list[Event]:
    res = await session.scalars(select(Event).where(Event.run_id == run_id).order_by(Event.seq))
    return list(res)


async def create_run(session: AsyncSession, run_id: str, workspace_id: str, agent: str, task: str):
    run = Run(id=run_id, workspace_id=workspace_id, agent=agent, task=task)
    session.add(run)
    await session.commit()
    await append_event(session, run_id, "run_started", {"task": task, "agent": agent})
    return run
