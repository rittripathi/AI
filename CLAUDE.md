# Project context for AI assistants

Single-backend rebuild of the AI Interview Coach spec, deliberately sized for
an SDE-1 portfolio: FastAPI + SQLite + vanilla-JS frontend. Core rule of the
codebase: everything except app/main.py is pure Python (no framework, no DB,
no network) so the state machine is fully testable with the FakeLLM.

Locked decisions:
- ONE backend (Python/FastAPI). The earlier dual Python+Node plan was dropped.
- SQLite via SQLAlchemy (Postgres = change DATABASE_URL only). No Redis in v1.
- Problems live in app/problems.py with ground-truth fields; public_view()
  strips ground truth before anything reaches the client.
- POST /interview/turn takes ONLY {session_id, message, wants_advance}.
  Stage + history are server-owned. Never accept stage/history from clients.
- One structured LLM call per turn: {"stage_goal_met", "message"}; the app
  decides transitions (goal met OR wants_advance OR turn cap of 6).
- Runner: subprocess -I + timeout by default; RUNNER=docker for isolation.
- Candidate language: Python only. Hints: none in v1.

When editing: keep engine/stages/runner/scorecard/auth framework-free, keep
tests green (python -m tests.test_engine works with zero packages installed),
and never inject ground-truth fields into a stage not listed in stages.py.
