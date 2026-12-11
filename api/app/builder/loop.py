"""A small own agent loop (the fallback if the Codex SDK spike fails).

Tools: read_file, write_file, run_command. run_command asks the approver first.
Replace the local workdir with an E2B sandbox in Phase 1. Never run this on your
real machine with untrusted tasks: run_command executes shell commands.
"""

import json
import shutil
import subprocess
from collections.abc import Awaitable, Callable
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..events import append_event

Approver = Callable[[str, dict], Awaitable[bool]]

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file in the workspace.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write a text file in the workspace.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "Run a shell command in the workspace.",
            "parameters": {
                "type": "object",
                "properties": {"cmd": {"type": "string"}},
                "required": ["cmd"],
            },
        },
    },
]

SYSTEM = (
    "You are the Builder agent. Complete the task by editing files in the workspace and "
    "running tests. When done, reply with a short summary and no tool calls."
)


def _safe(workdir: Path, rel: str) -> Path:
    p = (workdir / rel).resolve()
    if not p.is_relative_to(workdir.resolve()):
        raise ValueError(f"Path escapes workspace: {rel}")
    return p


def snapshot(workdir: Path, snap_root: Path, seq: int) -> Path:
    dest = snap_root / f"step-{seq}"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(workdir, dest)
    return dest


def restore(snap: Path, workdir: Path) -> None:
    if workdir.exists():
        shutil.rmtree(workdir)
    shutil.copytree(snap, workdir)


async def run_builder(
    session: AsyncSession,
    run_id: str,
    gateway,
    task: str,
    workdir: Path,
    approver: Approver,
    model: str | None = None,
    snap_root: Path | None = None,
) -> str:
    model = model or settings.model_build
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": task}]
    for turn in range(settings.max_turns):
        result = await gateway.chat(session, run_id, model, messages, TOOLS)
        msg = result.message
        messages.append(msg)
        calls = msg.get("tool_calls") or []
        if not calls:
            await append_event(
                session, run_id, "message", {"role": "assistant", "text": msg.get("content", "")}
            )
            await append_event(session, run_id, "run_finished", {"status": "done"})
            return msg.get("content", "")
        for call in calls:
            name = call["function"]["name"]
            args = json.loads(call["function"]["arguments"] or "{}")
            await append_event(session, run_id, "tool_call", {"name": name, "args": args})
            out, is_error = await _execute(session, run_id, workdir, name, args, approver)
            await append_event(
                session, run_id, "tool_result", {"name": name, "result": out, "is_error": is_error}
            )
            if snap_root is not None and name == "write_file" and not is_error:
                snapshot(workdir, snap_root, turn)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": out})
    await append_event(session, run_id, "run_finished", {"status": "failed", "reason": "max_turns"})
    return ""


async def _execute(session, run_id, workdir, name, args, approver) -> tuple[str, bool]:
    try:
        if name == "read_file":
            return _safe(workdir, args["path"]).read_text(), False
        if name == "write_file":
            p = _safe(workdir, args["path"])
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(args["content"])
            return f"wrote {args['path']}", False
        if name == "run_command":
            await append_event(
                session, run_id, "approval_requested", {"action": "run_command", "detail": args}
            )
            ok = await approver("run_command", args)
            await append_event(
                session, run_id, "approval_decided", {"approved": ok, "by": "founder"}
            )
            if not ok:
                return "denied by founder", True
            r = subprocess.run(
                args["cmd"], shell=True, cwd=workdir, capture_output=True, text=True, timeout=120
            )
            return (r.stdout + r.stderr)[-4000:], r.returncode != 0
        return f"unknown tool {name}", True
    except Exception as e:  # tool errors go back to the model, not up the stack
        return f"error: {e}", True
