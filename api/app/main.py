from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import Run, create_all, make_engine, make_sessionmaker
from .events import create_run, list_events

engine = make_engine()
Session = make_sessionmaker(engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_all(engine)
    yield


app = FastAPI(title="Drawing Board API", lifespan=lifespan)


async def get_session():
    async with Session() as s:
        yield s


class NewRun(BaseModel):
    workspace_id: str = "dev"
    agent: str = "builder"
    task: str


@app.get("/health")
async def health():
    return {"ok": True}


@app.post("/runs")
async def post_run(body: NewRun, session: AsyncSession = Depends(get_session)):
    import uuid

    run_id = uuid.uuid4().hex[:12]
    await create_run(session, run_id, body.workspace_id, body.agent, body.task)
    # TODO Phase 1: start the Builder in a background task here.
    return {"id": run_id}


@app.get("/runs")
async def get_runs(session: AsyncSession = Depends(get_session)):
    rows = await session.scalars(select(Run).order_by(Run.created_at.desc()).limit(50))
    return [{"id": r.id, "agent": r.agent, "task": r.task, "status": r.status} for r in rows]


@app.get("/runs/{run_id}/events")
async def get_events(run_id: str, session: AsyncSession = Depends(get_session)):
    if await session.get(Run, run_id) is None:
        raise HTTPException(404, "run not found")
    return [
        {"seq": e.seq, "kind": e.kind, "payload": e.payload, "ts": e.ts.isoformat()}
        for e in await list_events(session, run_id)
    ]
