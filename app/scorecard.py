"""Final evaluation: turn a finished interview into a structured scorecard.

One LLM call over the transcript (with stage labels) plus the final code.
The model returns JSON; application code validates it — every score is
clamped to 1..5 and defaulted to 3 if missing — so a malformed model reply
can never corrupt the database. Same "LLM proposes, code disposes" pattern
as the engine.
"""
import json

DIMENSIONS = ["problem_solving", "optimization", "communication", "code_quality"]

EVAL_SYSTEM = """You are evaluating a completed mock technical interview. Score the CANDIDATE (not the interviewer) on four dimensions, each an integer from 1 (poor) to 5 (excellent):

- problem_solving: did they understand the problem and reach a correct approach?
- optimization: did they improve on the brute force and analyze complexity correctly?
- communication: were their explanations clear, structured and proactive?
- code_quality: was the code correct, readable and did it handle edge cases?

Also write 3-6 sentences of specific, actionable feedback: one genuine strength and the concrete areas to practice.

Reply with ONLY a JSON object, no markdown fences:
{"problem_solving": n, "optimization": n, "communication": n, "code_quality": n, "feedback": "..."}"""


def build_eval_prompt(problem: dict, transcript: list[dict], final_code: str | None) -> list[dict]:
    lines = [f"PROBLEM: {problem['title']}", f"OPTIMAL APPROACH (ground truth): {problem['optimal_approach']}", "", "TRANSCRIPT:"]
    for entry in transcript:
        lines.append(f"[{entry['stage']}] {entry['role']}: {entry['content']}")
    if final_code:
        lines.append("\nFINAL CODE:\n" + final_code)
    return [
        {"role": "system", "content": EVAL_SYSTEM},
        {"role": "user", "content": "\n".join(lines)},
    ]


def parse_scorecard(raw: str) -> dict:
    """Validate and clamp the model's JSON so bad output can't reach the DB."""
    start, end = raw.find("{"), raw.rfind("}")
    data = {}
    if start != -1 and end > start:
        try:
            data = json.loads(raw[start : end + 1])
        except json.JSONDecodeError:
            data = {}
    scorecard = {}
    for dim in DIMENSIONS:
        try:
            scorecard[dim] = max(1, min(5, int(data.get(dim, 3))))
        except (TypeError, ValueError):
            scorecard[dim] = 3
    scorecard["feedback"] = str(data.get("feedback", "Evaluation could not be parsed; please review the transcript manually.")).strip()
    return scorecard


def evaluate(problem: dict, transcript: list[dict], final_code: str | None, llm) -> dict:
    raw = llm.chat(build_eval_prompt(problem, transcript, final_code))
    return parse_scorecard(raw)
