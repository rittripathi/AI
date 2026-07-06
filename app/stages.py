"""The interview state machine.

This file IS the core idea of the project: the interview is an ordered list of
stages, and application code (not the LLM) decides when to move forward.

Each stage defines:
  - instructions: a tightly scoped prompt telling the LLM what its ONLY job is
    right now.
  - ground_truth_fields: which fields from the problem's ground truth the LLM
    is allowed to see in this stage. This is the answer-leakage guard: during
    CLARIFY the model doesn't even know the optimal approach, so it cannot be
    tricked into revealing it.

Pure standard-library Python: no framework imports, fully unit-testable.
"""

STAGE_ORDER = [
    "CLARIFY",
    "BRUTE_FORCE",
    "BRUTE_COMPLEXITY",
    "OPTIMIZE",
    "OPTIMAL_COMPLEXITY",
    "CODE",
    "EDGE_CASES",
    "DRY_RUN",
    "WRAP_UP",
]

STAGES = {
    "CLARIFY": {
        "instructions": (
            "You just presented the problem. Your ONLY job right now is to answer the "
            "candidate's clarifying questions about the problem statement, inputs, "
            "outputs and constraints. Answer briefly and accurately. Do NOT discuss "
            "solution approaches yet. The goal is met when the candidate shows they "
            "understand the problem (asked reasonable questions or restated it "
            "correctly), or says they have no questions."
        ),
        "ground_truth_fields": [],
    },
    "BRUTE_FORCE": {
        "instructions": (
            "Your ONLY job is to ask the candidate for a brute-force approach and "
            "react to what they propose. Do not reveal the approach yourself unless "
            "forced to wrap up. Compare their idea against the expected brute force "
            "given below. The goal is met when they describe a correct brute-force "
            "approach in words. Do NOT ask about complexity yet and do NOT ask for code."
        ),
        "ground_truth_fields": ["brute_force_approach"],
    },
    "BRUTE_COMPLEXITY": {
        "instructions": (
            "Your ONLY job is to ask for the time and space complexity of the "
            "brute-force approach and judge the candidate's answer against the "
            "expected complexity given below. The goal is met when they state the "
            "correct time AND space complexity. Do not discuss optimization yet."
        ),
        "ground_truth_fields": ["brute_force_approach", "brute_complexity"],
    },
    "OPTIMIZE": {
        "instructions": (
            "Your ONLY job is to ask the candidate how they would optimize beyond the "
            "brute force, and guide them with small nudges (never the full answer). "
            "Judge their idea against the expected optimal approach given below. The "
            "goal is met when they describe a correct optimal approach in words."
        ),
        "ground_truth_fields": ["optimal_approach"],
    },
    "OPTIMAL_COMPLEXITY": {
        "instructions": (
            "Your ONLY job is to ask for the time and space complexity of their "
            "optimized approach and judge it against the expected complexity below. "
            "The goal is met when they state the correct time AND space complexity."
        ),
        "ground_truth_fields": ["optimal_approach", "optimal_complexity"],
    },
    "CODE": {
        "instructions": (
            "The candidate now writes code in their editor and can run it against "
            "test cases; run results appear in the conversation. Your ONLY job is to "
            "prompt them to implement the optimal approach and react to their "
            "questions and run results. Do not write the solution for them. The goal "
            "is met when their code passes the test cases (see run results), or they "
            "present code that clearly implements the optimal approach."
        ),
        "ground_truth_fields": ["optimal_approach"],
    },
    "EDGE_CASES": {
        "instructions": (
            "Your ONLY job is to ask the candidate what edge cases their solution "
            "must handle and judge their list against the expected edge cases below. "
            "The goal is met when they identify most of the important ones."
        ),
        "ground_truth_fields": ["optimal_approach", "edge_cases"],
    },
    "DRY_RUN": {
        "instructions": (
            "Your ONLY job is to ask the candidate to walk through their solution "
            "step by step on the sample input below (a dry run), and check their "
            "trace is consistent with the optimal approach. The goal is met when "
            "they walk through it correctly."
        ),
        "ground_truth_fields": ["optimal_approach", "sample_test"],
    },
    "WRAP_UP": {
        "instructions": (
            "The interview is over. Your ONLY job is to thank the candidate, give "
            "one or two sentences of encouraging, honest feedback on how the session "
            "went, and tell them their scorecard is being prepared. Set "
            "stage_goal_met to true. Do not ask further questions."
        ),
        "ground_truth_fields": [],
    },
}


def next_stage(stage: str) -> str:
    """Return the stage after `stage`, or the same stage if already at the end."""
    i = STAGE_ORDER.index(stage)
    if i + 1 < len(STAGE_ORDER):
        return STAGE_ORDER[i + 1]
    return stage


def is_last_stage(stage: str) -> bool:
    return stage == STAGE_ORDER[-1]
