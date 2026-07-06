"""Tests for the code runner, scorecard parsing and auth helpers.

Run with either:
    pytest tests/
    python -m tests.test_runner
"""
from app.auth import create_token, hash_password, verify_password, verify_token
from app.llm import FakeLLM
from app.problems import PROBLEMS_BY_ID
from app.runner import run_code, summarize_for_transcript
from app.scorecard import evaluate, parse_scorecard

TWO_SUM = PROBLEMS_BY_ID["two-sum"]

CORRECT_TWO_SUM = """
nums = list(map(int, input().split()))
target = int(input())
seen = {}
for i, x in enumerate(nums):
    if target - x in seen:
        print(seen[target - x], i)
        break
    seen[x] = i
"""

WRONG_TWO_SUM = """
input(); input()
print(0, 0)
"""

INFINITE_LOOP = """
while True:
    pass
"""

CRASHING = """
raise ValueError("boom")
"""


# ---------- runner ----------

def test_correct_solution_passes_all_cases():
    report = run_code(CORRECT_TWO_SUM, TWO_SUM["test_cases"])
    assert report["passed"] == report["total"] == 4


def test_wrong_solution_fails_most_cases():
    report = run_code(WRONG_TWO_SUM, TWO_SUM["test_cases"])
    assert report["passed"] < report["total"]


def test_infinite_loop_times_out_instead_of_hanging():
    report = run_code(INFINITE_LOOP, TWO_SUM["test_cases"][:1])
    assert report["passed"] == 0
    assert report["results"][0]["timed_out"] is True


def test_crash_is_reported_with_stderr():
    report = run_code(CRASHING, TWO_SUM["test_cases"][:1])
    assert report["passed"] == 0
    assert "ValueError" in report["results"][0]["stderr"]


def test_transcript_summary_is_short_and_informative():
    report = run_code(CORRECT_TWO_SUM, TWO_SUM["test_cases"])
    summary = summarize_for_transcript(report)
    assert "4/4" in summary and "PASS" in summary


# ---------- scorecard ----------

def test_scorecard_parses_and_clamps():
    parsed = parse_scorecard('{"problem_solving": 9, "optimization": 0, '
                             '"communication": 4, "code_quality": "3", "feedback": "solid"}')
    assert parsed["problem_solving"] == 5      # clamped down
    assert parsed["optimization"] == 1         # clamped up
    assert parsed["communication"] == 4 and parsed["code_quality"] == 3
    assert parsed["feedback"] == "solid"


def test_scorecard_survives_garbage_output():
    parsed = parse_scorecard("no json here at all")
    assert all(parsed[d] == 3 for d in
               ["problem_solving", "optimization", "communication", "code_quality"])


def test_evaluate_end_to_end_with_fake_llm():
    llm = FakeLLM(['{"problem_solving": 4, "optimization": 3, "communication": 5, '
                   '"code_quality": 4, "feedback": "Good session."}'])
    transcript = [{"role": "candidate", "content": "I would use a hash map", "stage": "OPTIMIZE"}]
    card = evaluate(TWO_SUM, transcript, CORRECT_TWO_SUM, llm)
    assert card["communication"] == 5
    # the transcript and code actually reached the prompt
    prompt_text = llm.calls[0][1]["content"]
    assert "hash map" in prompt_text and "seen = {}" in prompt_text


# ---------- auth ----------

def test_password_hash_roundtrip():
    stored = hash_password("hunter2secret")
    assert verify_password("hunter2secret", stored)
    assert not verify_password("wrong-password", stored)
    assert not verify_password("hunter2secret", "malformed-hash")


def test_jwt_roundtrip_and_rejection():
    token = create_token(42)
    assert verify_token(token) == 42
    assert verify_token(token + "tampered") is None
    assert verify_token("") is None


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
