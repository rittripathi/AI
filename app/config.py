"""App configuration.

Reads settings from environment variables, with a tiny hand-rolled .env loader
so we don't need the python-dotenv package. Every setting has a sane default
so the app boots even with an empty environment (using the fake LLM).
"""
import os
from pathlib import Path


def load_dotenv(path: str = ".env") -> None:
    """Minimal .env parser: KEY=VALUE lines, '#' comments, no quoting rules."""
    env_file = Path(path)
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        # Real environment variables win over .env values.
        os.environ.setdefault(key.strip(), value.strip())


load_dotenv()

# --- LLM ---
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq")          # "groq" or "fake"
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# --- Auth ---
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"
TOKEN_TTL_HOURS = int(os.getenv("TOKEN_TTL_HOURS", "72"))

# --- Database ---
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./interview.db")

# --- Interview engine ---
MAX_TURNS_PER_STAGE = int(os.getenv("MAX_TURNS_PER_STAGE", "6"))
HISTORY_WINDOW = int(os.getenv("HISTORY_WINDOW", "12"))   # messages sent to the LLM

# --- Code runner ---
RUNNER = os.getenv("RUNNER", "subprocess")                # "subprocess" or "docker"
RUN_TIMEOUT_SECONDS = int(os.getenv("RUN_TIMEOUT_SECONDS", "5"))
DOCKER_IMAGE = os.getenv("DOCKER_IMAGE", "python:3.12-slim")
