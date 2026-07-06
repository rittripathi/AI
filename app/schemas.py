"""Request/response schemas (Pydantic).

These define the API contract and give free validation: a request missing a
field or with the wrong type is rejected with a 422 before any of our code
runs. Note what's absent from TurnRequest: no `stage`, no `history` — the
server owns interview state, so the client can't tamper with the state
machine or forge past messages.
"""
from pydantic import BaseModel, EmailStr, Field


# --- auth ---
class AuthRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    token: str


# --- interview ---
class StartRequest(BaseModel):
    problem_id: str


class StartResponse(BaseModel):
    session_id: str
    stage: str
    message: str
    problem: dict


class TurnRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=8000)
    wants_advance: bool = False


class TurnResponse(BaseModel):
    message: str
    stage: str
    stage_goal_met: bool
    advanced: bool


class RunCodeRequest(BaseModel):
    session_id: str
    code: str = Field(min_length=1, max_length=50_000)


class EndRequest(BaseModel):
    session_id: str


class ScorecardResponse(BaseModel):
    problem_solving: int
    optimization: int
    communication: int
    code_quality: int
    feedback: str
