
import uuid
from datetime import datetime, timezone

from sqlalchemy import (JSON, Column, DateTime, ForeignKey, Integer, String,
                        Text, create_engine)
from sqlalchemy.orm import declarative_base, sessionmaker

from . import config

connect_args = {"check_same_thread": False} if config.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(config.DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class InterviewSession(Base):
    __tablename__ = "sessions"
    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    problem_id = Column(String, nullable=False)
    current_stage = Column(String, nullable=False, default="CLARIFY")
    turns_in_stage = Column(Integer, nullable=False, default=0)
    status = Column(String, nullable=False, default="active") 
    created_at = Column(DateTime, default=utcnow)
    completed_at = Column(DateTime, nullable=True)


class TranscriptEntry(Base):
    __tablename__ = "transcript_entries"
    id = Column(Integer, primary_key=True)
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False, index=True)
    role = Column(String, nullable=False) 
    content = Column(Text, nullable=False)
    stage = Column(String, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class CodeSnapshot(Base):
    __tablename__ = "code_snapshots"
    id = Column(Integer, primary_key=True)
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False, index=True)
    code = Column(Text, nullable=False)
    run_results = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class Scorecard(Base):
    __tablename__ = "scorecards"
    id = Column(Integer, primary_key=True)
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False, unique=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    problem_solving = Column(Integer, nullable=False)
    optimization = Column(Integer, nullable=False)
    communication = Column(Integer, nullable=False)
    code_quality = Column(Integer, nullable=False)
    feedback = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)


def init_db():
    Base.metadata.create_all(engine)
