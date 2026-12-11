"use client";
import { useEffect, useState } from "react";

type Run = { id: string; agent: string; task: string; status: string };
type Ev = { seq: number; kind: string; payload: Record<string, unknown>; ts: string };

export default function Home() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [task, setTask] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [events, setEvents] = useState<Ev[]>([]);

  const load = () => fetch("/api/runs").then((r) => r.json()).then(setRuns);
  useEffect(() => { load(); }, []);
  useEffect(() => {
    if (open) fetch(`/api/runs/${open}/events`).then((r) => r.json()).then(setEvents);
  }, [open]);

  async function create() {
    await fetch("/api/runs", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task }),
    });
    setTask("");
    load();
  }

  return (
    <main>
      <h1>Drawing Board</h1>
      <input value={task} onChange={(e) => setTask(e.target.value)} placeholder="Task for the Builder" size={50} />
      <button onClick={create} disabled={!task}>Start run</button>
      <ul>
        {runs.map((r) => (
          <li key={r.id}><a href="#" onClick={() => setOpen(r.id)}>{r.id}</a> [{r.agent}] {r.task} ({r.status})</li>
        ))}
      </ul>
      {open && (
        <section>
          <h2>Timeline for {open}</h2>
          {/* Phase 1 job: replace this list with the React Flow canvas and the run timeline. */}
          <ol>{events.map((e) => <li key={e.seq}><b>{e.kind}</b> <code>{JSON.stringify(e.payload).slice(0, 160)}</code></li>)}</ol>
        </section>
      )}
    </main>
  );
}
