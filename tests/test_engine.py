"""Tests for the interview engine — the best interview story in this project:
the entire orchestration is tested with ZERO network, ZERO tokens and ZERO
framework, because the engine is pure Python and the LLM is behind an adapter.

Run with either:
    pytest tests/                     (nicer output)
    python -m tests.test_engine       (no dependencies at all)
"""
from app import config
from app.engine import TurnInput, opening_message, parse_llm_json, take_turn
from app.llm import FakeLLM
from app.problems import PROBLEMS_BY_ID, public_view
from app.stages import STAGE_ORDER, is_last_stage, next_stage

PROBLEM = PROBLEMS_BY_ID["two-sum"]


def make_input(**overrides) -> TurnInput:
    base = dict(stage="CLARIFY", turns_in_stage=0, problem=PROBLEM,
                history=[], message="hello", wants_advance=False)
    base.update(overrides)
    return TurnInput(**base)


# ---------- stage ordering ----------

def test_stage_order_has_nine_stages():
    assert len(STAGE_ORDER) == 9
    assert STAGE_ORDER[0] == "CLARIFY" and STAGE_ORDER[-1] == "WRAP_UP"


def test_next_stage_walks_the_chain():
    assert next_stage("CLARIFY") == "BRUTE_FORCE"
    assert next_stage("DRY_RUN") == "WRAP_UP"
    assert next_stage("WRAP_UP") == "WRAP_UP"  # terminal stage never advances
    assert is_last_stage("WRAP_UP") and not is_last_stage("CODE")


# ---------- transition decisions (app code, not the LLM) ----------

def test_stays_in_stage_when_goal_not_met():
    llm = FakeLLM(['{"stage_goal_met": false, "message": "Tell me more."}'])
    out = take_turn(make_input(), llm)
    assert out.stage == "CLARIFY" and not out.advanced and not out.stage_goal_met


def test_advances_when_goal_met():
    llm = FakeLLM(['{"stage_goal_met": true, "message": "Great, moving on."}'])
    out = take_turn(make_input(), llm)
    assert out.stage == "BRUTE_FORCE" and out.advanced and out.stage_goal_met


def test_candidate_can_force_advance_even_if_goal_not_met():
    llm = FakeLLM(['{"stage_goal_met": false, "message": "Hmm, alright."}'])
    out = take_turn(make_input(wants_advance=True), llm)
    assert out.stage == "BRUTE_FORCE" and out.advanced and not out.stage_goal_met


def test_turn_cap_forces_advance():
    llm = FakeLLM(['{"stage_goal_met": false, "message": "Time to move on."}'])
    out = take_turn(make_input(turns_in_stage=config.MAX_TURNS_PER_STAGE - 1), llm)
    assert out.advanced and out.stage == "BRUTE_FORCE"
    # and the prompt told the model this was the last turn for the stage
    assert "maximum number of turns" in llm.calls[0][0]["content"]


def test_wrap_up_never_advances():
    llm = FakeLLM(['{"stage_goal_met": true, "message": "Thanks for interviewing!"}'])
    out = take_turn(make_input(stage="WRAP_UP", wants_advance=True), llm)
    assert out.stage == "WRAP_UP" and not out.advanced


def test_full_interview_walks_all_nine_stages():
    """Simulate a perfect candidate: goal met every turn -> exactly one turn
    per stage, visiting all nine in order."""
    llm = FakeLLM(['{"stage_goal_met": true, "message": "ok"}'])
    stage, visited = "CLARIFY", []
    for _ in range(len(STAGE_ORDER)):
        visited.append(stage)
        out = take_turn(make_input(stage=stage), llm)
        if not out.advanced:
            break
        stage = out.stage
    assert visited == STAGE_ORDER


# ---------- answer-leakage guard ----------

def test_clarify_prompt_never_contains_the_answer():
    llm = FakeLLM(['{"stage_goal_met": false, "message": "ok"}'])
    take_turn(make_input(stage="CLARIFY"), llm)
    system_prompt = llm.calls[0][0]["content"]
    assert "hash map" not in system_prompt.lower()   # optimal approach hidden
    assert "nested loops" not in system_prompt.lower()  # brute force hidden too


def test_optimize_prompt_contains_only_the_optimal_ground_truth():
    llm = FakeLLM(['{"stage_goal_met": false, "message": "ok"}'])
    take_turn(make_input(stage="OPTIMIZE"), llm)
    system_prompt = llm.calls[0][0]["content"]
    assert "hash map" in system_prompt.lower()          # needs it to judge
    assert "O(n^2)" not in system_prompt                # complexities not yet


def test_public_view_strips_ground_truth():
    view = public_view(PROBLEM)
    assert "optimal_approach" not in view and "test_cases" not in view
    assert view["id"] == "two-sum" and "statement" in view


# ---------- robustness of JSON parsing ----------

def test_parse_handles_markdown_fences():
    raw = '```json\n{"stage_goal_met": true, "message": "hi"}\n```'
    assert parse_llm_json(raw)["stage_goal_met"] is True


def test_parse_degrades_gracefully_on_garbage():
    parsed = parse_llm_json("The model rambled with no JSON at all.")
    assert parsed["stage_goal_met"] is False
    assert "rambled" in parsed["message"]


def test_history_is_windowed():
    long_history = [{"role": "candidate", "content": f"msg {i}"} for i in range(50)]
    llm = FakeLLM(['{"stage_goal_met": false, "message": "ok"}'])
    take_turn(make_input(history=long_history), llm)
    # system + windowed history + new message
    assert len(llm.calls[0]) == 1 + config.HISTORY_WINDOW + 1


def test_opening_message_mentions_title_and_clarifying():
    msg = opening_message(PROBLEM)
    assert "Two Sum" in msg and "clarifying" in msg.lower()


if __name__ == "__main__":
    import sys
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except AssertionError as e:
                failures += 1
                print(f"FAIL {name}: {e}")
    sys.exit(1 if failures else 0)
