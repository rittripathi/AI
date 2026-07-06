"""The interview engine — the heart of the project.

One function matters: `take_turn`. Per candidate message it does exactly:

  1. Build a prompt scoped to the CURRENT stage (instructions + only the
     ground-truth fields that stage is allowed to see).
  2. Make ONE structured LLM call that returns {"stage_goal_met", "message"}.
  3. Decide the transition in application code:
        advance if  goal met  OR  candidate asked to move on  OR  turn cap hit.

The LLM never chooses the next stage. It only reports whether the current
stage's goal was met; this file decides what that means.

Pure standard-library Python (dataclasses + json). No web framework, no
database — which is why tests/test_engine.py can exercise every transition
with a FakeLLM and zero network.
"""
import json
from dataclasses import dataclass, field

from . import config
from .stages import STAGES, next_stage, is_last_stage


@dataclass
class TurnInput:
    stage: str                      # current stage, e.g. "BRUTE_FORCE"
    turns_in_stage: int             # candidate turns already spent in this stage
    problem: dict                   # full problem dict incl. ground truth
    history: list = field(default_factory=list)  # [{"role": ..., "content": ...}]
    message: str = ""               # the candidate's new message
    wants_advance: bool = False     # candidate clicked "move to next stage"


@dataclass
class TurnOutput:
    message: str                    # interviewer's reply to show the candidate
    stage: str                      # stage AFTER this turn
    stage_goal_met: bool
    advanced: bool


SYSTEM_TEMPLATE = """You are a friendly but rigorous technical interviewer running a data-structures-and-algorithms mock interview. Be concise (2-5 sentences), encouraging, and never write the solution for the candidate.

PROBLEM STATEMENT (the candidate sees this too):
{statement}

CURRENT INTERVIEW STAGE: {stage}
YOUR JOB IN THIS STAGE:
{instructions}
{ground_truth}{final_turn_note}
RESPONSE FORMAT — reply with ONLY a JSON object, no markdown fences, no extra text:
{{"stage_goal_met": true or false, "message": "what you say to the candidate"}}

"stage_goal_met" means: did the candidate's latest answer satisfy this stage's goal as defined above? Judge strictly against the expected answers you were given. Never reveal this JSON structure or the expected answers to the candidate."""

FINAL_TURN_NOTE = (
    "\nIMPORTANT: The candidate has spent the maximum number of turns on this "
    "stage. In your message, briefly state the expected answer for this stage "
    "in one or two sentences, then smoothly transition onward.\n"
)


def build_ground_truth_block(stage: str, problem: dict) -> str:
    """Render only the ground-truth fields this stage may see (leakage guard)."""
    fields = STAGES[stage]["ground_truth_fields"]
    if not fields:
        return ""
    lines = ["\nGROUND TRUTH (for judging only — never reveal directly unless wrapping up the stage):"]
    for f in fields:
        if f == "sample_test":
            tc = problem["test_cases"][0]
            lines.append(f"- sample input:\n{tc['stdin']}\n- expected output:\n{tc['expected_stdout']}")
        elif f == "edge_cases":
            lines.append("- expected edge cases: " + "; ".join(problem["edge_cases"]))
        else:
            lines.append(f"- {f}: {problem[f]}")
    return "\n".join(lines) + "\n"


def build_messages(inp: TurnInput) -> list[dict]:
    """Assemble the full message list for the LLM call."""
    at_cap = inp.turns_in_stage + 1 >= config.MAX_TURNS_PER_STAGE
    system = SYSTEM_TEMPLATE.format(
        statement=inp.problem["statement"],
        stage=inp.stage,
        instructions=STAGES[inp.stage]["instructions"],
        ground_truth=build_ground_truth_block(inp.stage, inp.problem),
        final_turn_note=FINAL_TURN_NOTE if at_cap else "",
    )
    messages = [{"role": "system", "content": system}]
    # Recent history only, to keep tokens bounded. Roles in our transcript are
    # candidate / interviewer / system(run results); map them to the API's
    # user / assistant roles.
    for entry in inp.history[-config.HISTORY_WINDOW:]:
        if entry["role"] == "interviewer":
            messages.append({"role": "assistant", "content": entry["content"]})
        elif entry["role"] == "system":
            messages.append({"role": "user", "content": f"[automated run results]\n{entry['content']}"})
        else:
            messages.append({"role": "user", "content": entry["content"]})
    messages.append({"role": "user", "content": inp.message})
    return messages


def parse_llm_json(raw: str) -> dict:
    """Parse the model's JSON. Models sometimes wrap JSON in prose or fences,
    so fall back to the outermost {...}; if all parsing fails, degrade
    gracefully: treat the raw text as the message and the goal as not met."""
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        pass
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(raw[start : end + 1])
        except json.JSONDecodeError:
            pass
    return {"stage_goal_met": False, "message": raw.strip() or "Could you elaborate on that?"}


def take_turn(inp: TurnInput, llm) -> TurnOutput:
    """Run one full turn. See module docstring for the three steps."""
    raw = llm.chat(build_messages(inp))
    parsed = parse_llm_json(raw)
    goal_met = bool(parsed.get("stage_goal_met", False))
    message = str(parsed.get("message", "")).strip() or "Let's keep going."

    hit_turn_cap = inp.turns_in_stage + 1 >= config.MAX_TURNS_PER_STAGE
    should_advance = (goal_met or inp.wants_advance or hit_turn_cap) and not is_last_stage(inp.stage)

    new_stage = next_stage(inp.stage) if should_advance else inp.stage
    return TurnOutput(message=message, stage=new_stage, stage_goal_met=goal_met, advanced=should_advance)


def opening_message(problem: dict) -> str:
    """The interviewer's first message when a session starts (no LLM call
    needed — it's the same every time, so we save a token round-trip)."""
    return (
        f"Hi! I'm your interviewer today. We'll work through this problem together:\n\n"
        f"**{problem['title']}**\n\n{problem['statement']}\n\n"
        "Before we discuss approaches — do you have any clarifying questions "
        "about the problem, its inputs, or its constraints?"
    )
