# AI Interview Coach

A web app that runs realistic, AI-driven DSA mock interviews. You solve a coding
problem in an in-browser editor while an AI interviewer walks you through the
real stages of an interview — clarify, brute force, complexity, optimize, code,
edge cases, dry run — and gives you a structured scorecard at the end.

The point of the project is the **orchestration around the model**: an explicit
interview state machine controlled by application code, where the LLM only ever
does two bounded jobs (generate the next interviewer turn, and the final
evaluation). The LLM never runs the interview.

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # add your free Groq key from console.groq.com/keys
uvicorn app.main:app --reload
```

Open http://localhost:8000, register, pick a problem, start talking.

No Groq key yet? Set `LLM_PROVIDER=fake` in `.env` and you can click through the
whole app (auth, stages, code runner, scorecard) with a canned interviewer.

Run the tests (no API key, no network needed):

```bash
pytest tests/                    # or, with zero packages installed:
python -m tests.test_engine
python -m tests.test_runner
```

## Architecture

```
Browser (static/index.html — vanilla JS, no build step)
   │  REST + JWT
   ▼
FastAPI (app/main.py — HTTP, auth, persistence ONLY)
   ├── engine.py     the state machine turn logic (pure Python)
   ├── stages.py     the 9 stages + per-stage prompts (pure Python)
   ├── llm.py        adapter: GroqLLM (real) / FakeLLM (tests)
   ├── runner.py     sandboxed code execution (pure Python)
   ├── scorecard.py  final evaluation (pure Python)
   ├── auth.py       PBKDF2 passwords + JWT (pure Python)
   └── database.py   SQLAlchemy models, SQLite by default
```

The layering rule that makes this codebase easy to reason about: **everything
below main.py is pure Python with no framework, no database and no network.**
main.py is the only file that knows HTTP exists. That's why the entire state
machine is unit-tested with a fake LLM — zero tokens, zero flakiness.

## The core idea: interview as a state machine

Nine ordered stages:

```
CLARIFY → BRUTE_FORCE → BRUTE_COMPLEXITY → OPTIMIZE → OPTIMAL_COMPLEXITY
        → CODE → EDGE_CASES → DRY_RUN → WRAP_UP
```

Each turn (`POST /interview/turn`) does exactly one LLM call:

1. Build a prompt scoped to the current stage: the stage's instructions plus
   **only the ground-truth fields that stage is allowed to see**.
2. The model returns strict JSON: `{"stage_goal_met": bool, "message": str}`.
3. **Application code** decides the transition:
   advance if the goal was met, OR the candidate clicked "I'm ready", OR the
   stage hit its turn cap (default 6 — the interviewer then states the expected
   answer and moves on, so nobody gets stuck forever).

Three design details worth knowing cold:

- **Server-owned state.** The client sends only `{session_id, message,
  wants_advance}`. Stage and history live in the database, so the client can't
  skip stages or forge transcript entries.
- **Answer-leakage guard.** During CLARIFY the model isn't even told the optimal
  approach, so "just tell me the answer" can't leak what the prompt doesn't
  contain. Each stage gets the minimum ground truth needed to judge
  (see `ground_truth_fields` in stages.py — and the test that enforces it).
- **LLM proposes, code disposes.** Model output is parsed defensively
  (`parse_llm_json`), and malformed output degrades gracefully instead of
  crashing a session. Same pattern in the scorecard: scores are clamped 1–5 in
  code before touching the database.

## How code running works

`POST /interview/run-code` executes the candidate's Python against the
problem's stdin/stdout test cases, stores a snapshot, and appends a short
results summary to the transcript as a `system` entry — so the interviewer
"sees" the run on the next turn without any extra LLM call.

Two runner modes (`RUNNER` in .env):

- `subprocess` (default): `python -I solution.py` in a temp dir with a hard
  timeout. `-I` ignores env vars and site-packages. Fine for local use.
- `docker`: each run gets a throwaway container with `--network none`,
  `--memory 128m`, `--cpus 0.5`, `--pids-limit 64`, `--read-only`,
  `--user nobody`, code mounted read-only, plus the timeout.

**Honest safety model** (say this in interviews): the Docker mode stops the
practical attacks — network exfiltration, fork bombs, memory/CPU exhaustion,
filesystem writes — but containers share the host kernel, so a kernel exploit
could still escape. The production-grade answer is a stronger sandbox like
gVisor or Firecracker microVMs (what real code-execution platforms use).

## API surface

| Endpoint | What it does |
|---|---|
| `POST /auth/register`, `POST /auth/login` | email+password → JWT |
| `GET /problems` | list problems (ground truth stripped) |
| `POST /interview/start` | create session, returns opening CLARIFY message |
| `POST /interview/turn` | one candidate message → one interviewer reply |
| `POST /interview/run-code` | run editor code against test cases |
| `POST /interview/end` | generate + store the scorecard (idempotent) |
| `GET /progress` | per-user averages + weakest dimension |
| `GET /health` | liveness check |

## Data model

`users` → `sessions` (which problem, current stage, status) →
`transcript_entries` (every message, with the stage it happened in) +
`code_snapshots` (every run) + `scorecards` (one per session).
Problems themselves live in `app/problems.py` as reviewable Python data,
including the ground-truth fields the interviewer judges against.

## Deliberate simplifications (and the scaling story)

This is a portfolio project, sized so every line is explainable. Each shortcut
below is a ready-made "how would you scale it" answer:

| Here | At scale | Why it's fine here |
|---|---|---|
| SQLite | Postgres (change `DATABASE_URL`, nothing else) | one user, one file, zero setup |
| Session state in the DB | Redis for the hot working set (stage + recent turns) | a SQLite read is microseconds at this scale |
| Problems in a Python file | a `problems` table + admin tooling | 6 problems, reviewed by hand |
| Subprocess runner | Docker mode here → gVisor/Firecracker for untrusted multi-tenant code | you're running your own code on your own machine |
| Sync FastAPI handlers | async handlers + a worker queue for LLM calls | one interview at a time |
| JWT with no revocation | short-lived access + refresh tokens, token denylist | acceptable trade-off, and you can explain it |

## Project tour (reading order)

1. `app/stages.py` — the state machine definition. Start here.
2. `app/engine.py` — one turn: prompt → LLM → transition decision.
3. `tests/test_engine.py` — every transition proven with a FakeLLM.
4. `app/runner.py` — sandboxed execution.
5. `app/main.py` — the thin HTTP layer tying it together.
6. `static/index.html` — the whole frontend in one readable file.

## Docker (optional)

```bash
docker build -t interview-coach .
docker run -p 8000:8000 --env-file .env interview-coach
```
