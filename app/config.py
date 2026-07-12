
import os
from pathlib import Path


def load_dotenv(path: str = ".env") -> None:
    env_file = Path(path)
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


load_dotenv()

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq")          
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"
TOKEN_TTL_HOURS = int(os.getenv("TOKEN_TTL_HOURS", "72"))
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./interview.db")
MAX_TURNS_PER_STAGE = int(os.getenv("MAX_TURNS_PER_STAGE", "6"))
HISTORY_WINDOW = int(os.getenv("HISTORY_WINDOW", "12")) 
RUNNER = os.getenv("RUNNER", "subprocess")               
RUN_TIMEOUT_SECONDS = int(os.getenv("RUN_TIMEOUT_SECONDS", "5"))
DOCKER_IMAGE = os.getenv("DOCKER_IMAGE", "python:3.12-slim")
