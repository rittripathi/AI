"""API layer (FastAPI).

This file is deliberately thin: it does HTTP, auth and persistence, and
delegates all interview logic to the pure modules (engine, runner,
scorecard). If you can explain this file plus engine.py, you can explain
the whole system.

The one flow worth memorising — POST /interview/turn:
  1. load the session from the DB (server-side state: client sends only
     session_id + message)
  2. save the candidate's message to the transcript
  3. engine.take_turn(...) -> ONE LLM call -> {message, stage_goal_met}
  4. the engine's transition decision updates current_stage/turns_in_stage
  5. save the interviewer's reply, commit, return
"""
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pathlib import Path

from . import auth, engine, runner, scorecard
from .database import (CodeSnapshot, InterviewSession, Scorecard,
                       SessionLocal, TranscriptEntry, User, init_db, utcnow)
from .llm import LLMError, get_llm
from .problems import PROBLEMS, PROBLEMS_BY_ID, public_view
from .schemas import (AuthRequest, EndRequest, RunCodeRequest, ScorecardResponse,
                      StartRequest, StartResponse, TokenResponse, TurnRequest,
                      TurnResponse)

app = FastAPI(title="AI Interview Coach")
init_db()

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


# ---------- dependencies ----------

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(authorization: str = Header(default=""), db=Depends(get_db)) -> User:
    """Reads 'Authorization: Bearer <jwt>' and returns the User or 401."""
    token = authorization.removeprefix("Bearer ").strip()
    user_id = auth.verify_token(token) if token else None
    user = db.get(User, user_id) if user_id else None
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    return user


def get_owned_session(session_id: str, user: User, db) -> InterviewSession:
    """Fetch a session and enforce ownership — users can't touch each other's
    interviews just by guessing an id."""
    session = db.get(InterviewSession, session_id)
    if not session or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


def load_history(db, session_id: str) -> list[dict]:
    entries = (
        db.query(TranscriptEntry)
        .filter(TranscriptEntry.session_id == session_id)
        .order_by(TranscriptEntry.id)
        .all()
    )
    return [{"role": e.role, "content": e.content, "stage": e.stage} for e in entries]


def add_entry(db, session: InterviewSession, role: str, content: str):
    db.add(TranscriptEntry(session_id=session.id, role=role, content=content, stage=session.current_stage))


# ---------- basic routes ----------

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/problems")
def list_problems():
    # public_view strips ground truth — never leak the answers to the client
    return [public_view(p) for p in PROBLEMS]


# ---------- auth ----------

@app.post("/auth/register", response_model=TokenResponse)
def register(body: AuthRequest, db=Depends(get_db)):
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(email=body.email, password_hash=auth.hash_password(body.password))
    db.add(user)
    db.commit()
    return TokenResponse(token=auth.create_token(user.id))


@app.post("/auth/login", response_model=TokenResponse)
def login(body: AuthRequest, db=Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if not user or not auth.verify_password(body.password, user.password_hash):
        # Same error either way, so attackers can't probe which emails exist.
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return TokenResponse(token=auth.create_token(user.id))


# ---------- interview ----------

@app.post("/interview/start", response_model=StartResponse)
def start_interview(body: StartRequest, user=Depends(get_current_user), db=Depends(get_db)):
    problem = PROBLEMS_BY_ID.get(body.problem_id)
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")

    session = InterviewSession(user_id=user.id, problem_id=problem["id"])
    db.add(session)
    db.flush()  # assigns session.id before we reference it below

    opening = engine.opening_message(problem)
    add_entry(db, session, "interviewer", opening)
    db.commit()
    return StartResponse(session_id=session.id, stage=session.current_stage,
                         message=opening, problem=public_view(problem))


@app.post("/interview/turn", response_model=TurnResponse)
def interview_turn(body: TurnRequest, user=Depends(get_current_user), db=Depends(get_db)):
    session = get_owned_session(body.session_id, user, db)
    if session.status != "active":
        raise HTTPException(status_code=409, detail="This interview is already completed")
    problem = PROBLEMS_BY_ID[session.problem_id]

    history = load_history(db, session.id)
    add_entry(db, session, "candidate", body.message)

    turn_input = engine.TurnInput(
        stage=session.current_stage,
        turns_in_stage=session.turns_in_stage,
        problem=problem,
        history=history,
        message=body.message,
        wants_advance=body.wants_advance,
    )
    try:
        result = engine.take_turn(turn_input, get_llm())
    except LLMError as e:
        # 503 = "try again shortly", the honest answer when a free tier
        # rate-limits us. The candidate's message was not committed, so
        # retrying is safe.
        db.rollback()
        raise HTTPException(status_code=503, detail=str(e))

    # Apply the engine's decision to server-side state.
    if result.advanced:
        session.current_stage = result.stage
        session.turns_in_stage = 0
    else:
        session.turns_in_stage += 1

    add_entry(db, session, "interviewer", result.message)
    db.commit()
    return TurnResponse(message=result.message, stage=result.stage,
                        stage_goal_met=result.stage_goal_met, advanced=result.advanced)


@app.post("/interview/run-code")
def run_code(body: RunCodeRequest, user=Depends(get_current_user), db=Depends(get_db)):
    session = get_owned_session(body.session_id, user, db)
    if session.status != "active":
        raise HTTPException(status_code=409, detail="This interview is already completed")
    problem = PROBLEMS_BY_ID[session.problem_id]

    report = runner.run_code(body.code, problem["test_cases"])

    db.add(CodeSnapshot(session_id=session.id, code=body.code, run_results=report))
    # Append a summary to the transcript so the interviewer "sees" this run
    # on the candidate's next turn — no extra LLM call needed now.
    add_entry(db, session, "system", runner.summarize_for_transcript(report))
    db.commit()
    return report


@app.post("/interview/end", response_model=ScorecardResponse)
def end_interview(body: EndRequest, user=Depends(get_current_user), db=Depends(get_db)):
    session = get_owned_session(body.session_id, user, db)
    problem = PROBLEMS_BY_ID[session.problem_id]

    existing = db.query(Scorecard).filter(Scorecard.session_id == session.id).first()
    if existing:  # idempotent: ending twice returns the same scorecard
        return _scorecard_response(existing)

    transcript = load_history(db, session.id)
    last_snapshot = (
        db.query(CodeSnapshot)
        .filter(CodeSnapshot.session_id == session.id)
        .order_by(CodeSnapshot.id.desc())
        .first()
    )
    try:
        evaluation = scorecard.evaluate(problem, transcript,
                                        last_snapshot.code if last_snapshot else None,
                                        get_llm())
    except LLMError as e:
        raise HTTPException(status_code=503, detail=str(e))

    card = Scorecard(session_id=session.id, user_id=user.id, **evaluation)
    session.status = "completed"
    session.completed_at = utcnow()
    db.add(card)
    db.commit()
    return _scorecard_response(card)


def _scorecard_response(card: Scorecard) -> ScorecardResponse:
    return ScorecardResponse(problem_solving=card.problem_solving,
                             optimization=card.optimization,
                             communication=card.communication,
                             code_quality=card.code_quality,
                             feedback=card.feedback)


# ---------- progress ----------

@app.get("/progress")
def progress(user=Depends(get_current_user), db=Depends(get_db)):
    """Averages across all of the user's scorecards + their weakest dimension.
    Computed on read — at portfolio scale a query over your own scorecards is
    instant, and it can't drift out of sync the way a cached aggregate can."""
    cards = db.query(Scorecard).filter(Scorecard.user_id == user.id).all()
    if not cards:
        return {"sessions_completed": 0, "averages": {}, "weakest_area": None}

    dims = ["problem_solving", "optimization", "communication", "code_quality"]
    averages = {d: round(sum(getattr(c, d) for c in cards) / len(cards), 2) for d in dims}
    return {
        "sessions_completed": len(cards),
        "averages": averages,
        "weakest_area": min(averages, key=averages.get),
    }
