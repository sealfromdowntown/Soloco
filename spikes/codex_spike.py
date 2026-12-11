"""Week 1 spike: can the OpenAI Codex SDK do what the Builder adapter needs?

Fill in each check against the CURRENT Codex SDK docs (https://learn.chatgpt.com/docs/codex-sdk
and the Codex app server docs). I could not confirm any of these from the docs, so nothing
here calls the SDK yet: no guessed method names. Write PASS/FAIL and evidence for each, then
decide: wrap the SDK, or switch to api/app/builder/loop.py.

CHECK 1  API key only      Runs with OPENAI_API_KEY and no ChatGPT login, inside an E2B sandbox.
CHECK 2  Approvals         A shell command can pause until your code approves or denies it.
CHECK 3  Streamed events   Each step (message, command, file edit) reaches your code as it happens,
                           so you can write it to the events table.
CHECK 4  Resume / fork     A thread can be resumed or forked, and you can restore a workspace
                           snapshot first. Try on 3 recorded runs.
CHECK 5  Cost              Token usage per run is reported, so the gateway cap can be enforced.
"""

CHECKS = {
    "api_key_only": None,
    "approvals": None,
    "streamed_events": None,
    "resume_or_fork": None,
    "token_usage": None,
}

if __name__ == "__main__":
    for name, result in CHECKS.items():
        print(f"{name:18} {result if result is not None else 'NOT TESTED'}")
