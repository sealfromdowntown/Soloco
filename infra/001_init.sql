-- Reference schema for Postgres. The API also creates tables from SQLAlchemy models in dev.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS runs (
  id text PRIMARY KEY, workspace_id text NOT NULL, agent text NOT NULL,
  task text NOT NULL, status text NOT NULL, created_at timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS events (
  id bigserial PRIMARY KEY, run_id text NOT NULL REFERENCES runs(id),
  seq int NOT NULL, kind text NOT NULL, payload jsonb NOT NULL,
  ts timestamptz DEFAULT now(), UNIQUE (run_id, seq)
);
-- Append-only: block updates and deletes.
CREATE OR REPLACE FUNCTION events_immutable() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'events are append-only'; END; $$ LANGUAGE plpgsql;
CREATE TRIGGER events_no_update BEFORE UPDATE OR DELETE ON events
  FOR EACH ROW EXECUTE FUNCTION events_immutable();
