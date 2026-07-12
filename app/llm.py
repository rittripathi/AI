
from . import config


class LLMError(Exception):
    """Raised when the LLM provider fails after retries."""


class GroqLLM:
    def __init__(self):
        from openai import OpenAI

        if not config.GROQ_API_KEY:
            raise LLMError("GROQ_API_KEY is not set. Add it to your .env file.")
        self.client = OpenAI(api_key=config.GROQ_API_KEY, base_url=config.GROQ_BASE_URL)
        self.model = config.GROQ_MODEL

    def chat(self, messages: list[dict]) -> str:
        """Send messages, return the assistant's text. Retries once on failure
        because free-tier APIs rate-limit aggressively."""
        import time

        last_error = None
        for attempt in range(2):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=0.4,
                    max_tokens=700,
                )
                return response.choices[0].message.content or ""
            except Exception as e: 
                last_error = e
                time.sleep(1.5 * (attempt + 1))
        raise LLMError(f"LLM request failed after retries: {last_error}")


class FakeLLM:

    def __init__(self, scripted_responses: list[str]):
        self.scripted = list(scripted_responses)
        self.calls: list[list[dict]] = []  # every prompt we were sent, for assertions

    def chat(self, messages: list[dict]) -> str:
        self.calls.append(messages)
        if len(self.scripted) > 1:
            return self.scripted.pop(0)
        return self.scripted[0]


def get_llm():
    if config.LLM_PROVIDER == "fake":
        return FakeLLM(['{"stage_goal_met": true, "message": "(fake interviewer) Understood, let\'s continue."}'])
    return GroqLLM()
