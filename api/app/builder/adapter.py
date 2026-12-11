"""The interface the rest of the product depends on. Implement it for the Codex SDK
(spikes/codex_spike.py is where you find out how) or for the own loop in loop.py.
Nothing outside this file's contract should know which agent runs underneath."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass
class AgentEvent:
    kind: str  # same kinds as app/events.py
    payload: dict


class BuilderAdapter(Protocol):
    async def start(self, run_id: str, task: str, workdir: Path) -> None: ...
    def events(self, run_id: str) -> AsyncIterator[AgentEvent]: ...
    async def approve(self, run_id: str, approval_id: str, approved: bool) -> None: ...
    async def stop(self, run_id: str) -> None: ...
    async def restore(self, run_id: str, snapshot: Path) -> None: ...
