"""The problem bank.

Kept as plain Python data (not a database table) so the ground truth is easy
to read, review and extend. Adding a problem = adding one dict here.

Fields:
  statement        — what the candidate sees (includes I/O format, since the
                     runner feeds stdin and compares stdout).
  brute_force_approach, optimal_approach, brute_complexity,
  optimal_complexity, edge_cases
                   — ground truth injected into stage prompts so the LLM
                     judges answers accurately instead of guessing.
  test_cases       — list of {stdin, expected_stdout} used by the code runner.

The API layer must NEVER send the ground-truth fields to the client:
see `public_view()` at the bottom.
"""

PROBLEMS = [
    {
        "id": "two-sum",
        "title": "Two Sum",
        "difficulty": "easy",
        "topic_tags": ["array", "hash-map"],
        "statement": (
            "Given an array of integers nums and an integer target, return the indices "
            "of the two numbers that add up to target. Exactly one solution exists, and "
            "you may not use the same element twice.\n\n"
            "Input (stdin): line 1 is the space-separated array, line 2 is the target.\n"
            "Output (stdout): the two indices in increasing order, space-separated.\n"
            "Example: input '2 7 11 15' and '9' -> output '0 1'."
        ),
        "brute_force_approach": (
            "Two nested loops: for every pair (i, j) with i < j, check whether "
            "nums[i] + nums[j] == target and return the pair when found."
        ),
        "optimal_approach": (
            "Single pass with a hash map from value to index. For each number x at "
            "index i, check if (target - x) is already in the map; if yes return "
            "(map[target - x], i), otherwise store x -> i and continue."
        ),
        "brute_complexity": "Time O(n^2), space O(1).",
        "optimal_complexity": "Time O(n), space O(n) for the hash map.",
        "edge_cases": [
            "duplicate values that together form the target (e.g. [3, 3], target 6)",
            "negative numbers",
            "the pair being the first and last elements",
            "array of exactly two elements",
        ],
        "test_cases": [
            {"stdin": "2 7 11 15\n9\n", "expected_stdout": "0 1"},
            {"stdin": "3 2 4\n6\n", "expected_stdout": "1 2"},
            {"stdin": "3 3\n6\n", "expected_stdout": "0 1"},
            {"stdin": "-1 -2 -3 -4 -5\n-8\n", "expected_stdout": "2 4"},
        ],
    },
    {
        "id": "valid-parentheses",
        "title": "Valid Parentheses",
        "difficulty": "easy",
        "topic_tags": ["stack", "string"],
        "statement": (
            "Given a string containing only the characters '(', ')', '{', '}', '[' and ']', "
            "determine whether the input string is valid: every opening bracket must be "
            "closed by the same type of bracket, in the correct order.\n\n"
            "Input (stdin): one line containing the string.\n"
            "Output (stdout): 'true' or 'false'."
        ),
        "brute_force_approach": (
            "Repeatedly remove adjacent matching pairs '()', '[]', '{}' from the string "
            "until no more can be removed; the string is valid if it becomes empty."
        ),
        "optimal_approach": (
            "Single pass with a stack: push opening brackets; on a closing bracket, "
            "check the top of the stack is the matching opener and pop it, otherwise "
            "return false. Valid if the stack is empty at the end."
        ),
        "brute_complexity": "Time O(n^2) because each removal pass rescans the string, space O(n).",
        "optimal_complexity": "Time O(n), space O(n) for the stack.",
        "edge_cases": [
            "empty string (valid)",
            "single bracket like '(' or ']'",
            "closing bracket first, e.g. ')('",
            "correct types but wrong order, e.g. '([)]'",
            "stack not empty at the end, e.g. '((('",
        ],
        "test_cases": [
            {"stdin": "()[]{}\n", "expected_stdout": "true"},
            {"stdin": "([)]\n", "expected_stdout": "false"},
            {"stdin": "{[]}\n", "expected_stdout": "true"},
            {"stdin": "(\n", "expected_stdout": "false"},
        ],
    },
    {
        "id": "contains-duplicate",
        "title": "Contains Duplicate",
        "difficulty": "easy",
        "topic_tags": ["array", "hash-set", "sorting"],
        "statement": (
            "Given an integer array nums, return true if any value appears at least "
            "twice, and false if every element is distinct.\n\n"
            "Input (stdin): one line with the space-separated array.\n"
            "Output (stdout): 'true' or 'false'."
        ),
        "brute_force_approach": (
            "Two nested loops comparing every pair of elements; return true if any "
            "pair is equal."
        ),
        "optimal_approach": (
            "Single pass with a hash set: for each element, return true if it is "
            "already in the set, otherwise add it. (Sorting first and checking "
            "neighbours is an acceptable O(n log n)/O(1) alternative.)"
        ),
        "brute_complexity": "Time O(n^2), space O(1).",
        "optimal_complexity": "Time O(n), space O(n) for the hash set.",
        "edge_cases": [
            "single-element array (false)",
            "duplicates that are far apart",
            "negative numbers and zero",
            "all elements identical",
        ],
        "test_cases": [
            {"stdin": "1 2 3 1\n", "expected_stdout": "true"},
            {"stdin": "1 2 3 4\n", "expected_stdout": "false"},
            {"stdin": "7\n", "expected_stdout": "false"},
            {"stdin": "0 -1 0\n", "expected_stdout": "true"},
        ],
    },
    {
        "id": "best-time-to-buy-sell-stock",
        "title": "Best Time to Buy and Sell Stock",
        "difficulty": "easy",
        "topic_tags": ["array", "greedy"],
        "statement": (
            "Given an array prices where prices[i] is the price of a stock on day i, "
            "choose one day to buy and a later day to sell to maximize profit. Return "
            "the maximum profit, or 0 if no profit is possible.\n\n"
            "Input (stdin): one line with the space-separated prices.\n"
            "Output (stdout): the maximum profit as an integer."
        ),
        "brute_force_approach": (
            "Two nested loops over every (buy day i, sell day j > i) pair, tracking "
            "the maximum of prices[j] - prices[i]."
        ),
        "optimal_approach": (
            "Single pass tracking the minimum price seen so far; at each day, update "
            "the best profit with (today's price - minimum so far), then update the "
            "minimum."
        ),
        "brute_complexity": "Time O(n^2), space O(1).",
        "optimal_complexity": "Time O(n), space O(1).",
        "edge_cases": [
            "strictly decreasing prices (answer 0)",
            "single day (answer 0)",
            "minimum price on the last day",
            "best profit at the very start or very end",
        ],
        "test_cases": [
            {"stdin": "7 1 5 3 6 4\n", "expected_stdout": "5"},
            {"stdin": "7 6 4 3 1\n", "expected_stdout": "0"},
            {"stdin": "5\n", "expected_stdout": "0"},
            {"stdin": "2 4 1\n", "expected_stdout": "2"},
        ],
    },
    {
        "id": "maximum-subarray",
        "title": "Maximum Subarray",
        "difficulty": "medium",
        "topic_tags": ["array", "dynamic-programming"],
        "statement": (
            "Given an integer array nums, find the contiguous subarray with the "
            "largest sum and return that sum. The subarray must contain at least one "
            "element.\n\n"
            "Input (stdin): one line with the space-separated array.\n"
            "Output (stdout): the maximum subarray sum as an integer."
        ),
        "brute_force_approach": (
            "Two nested loops over every (start, end) pair, computing each subarray's "
            "sum with a running total and tracking the maximum."
        ),
        "optimal_approach": (
            "Kadane's algorithm: single pass keeping current_sum = max(x, "
            "current_sum + x) for each element x, and tracking the best current_sum "
            "seen. Intuition: extend the previous subarray only if it helps."
        ),
        "brute_complexity": "Time O(n^2) with a running sum (O(n^3) if each sum is recomputed), space O(1).",
        "optimal_complexity": "Time O(n), space O(1).",
        "edge_cases": [
            "all negative numbers (answer is the largest single element)",
            "single element",
            "maximum subarray is the whole array",
            "zeros mixed with negatives",
        ],
        "test_cases": [
            {"stdin": "-2 1 -3 4 -1 2 1 -5 4\n", "expected_stdout": "6"},
            {"stdin": "-3 -1 -2\n", "expected_stdout": "-1"},
            {"stdin": "5\n", "expected_stdout": "5"},
            {"stdin": "1 2 3 4\n", "expected_stdout": "10"},
        ],
    },
    {
        "id": "first-unique-char",
        "title": "First Unique Character in a String",
        "difficulty": "easy",
        "topic_tags": ["string", "hash-map", "counting"],
        "statement": (
            "Given a string s of lowercase letters, return the index of the first "
            "character that does not repeat anywhere in the string. If none exists, "
            "return -1.\n\n"
            "Input (stdin): one line containing the string.\n"
            "Output (stdout): the index as an integer, or -1."
        ),
        "brute_force_approach": (
            "For each character, scan the whole string to count its occurrences; "
            "return the index of the first character whose count is 1."
        ),
        "optimal_approach": (
            "Two passes with a frequency map (or 26-slot array): first pass counts "
            "every character, second pass returns the index of the first character "
            "with count 1."
        ),
        "brute_complexity": "Time O(n^2), space O(1).",
        "optimal_complexity": "Time O(n), space O(1) — the map holds at most 26 keys.",
        "edge_cases": [
            "every character repeats (answer -1)",
            "single-character string (answer 0)",
            "unique character at the very end",
            "all characters identical",
        ],
        "test_cases": [
            {"stdin": "leetcode\n", "expected_stdout": "0"},
            {"stdin": "loveleetcode\n", "expected_stdout": "2"},
            {"stdin": "aabb\n", "expected_stdout": "-1"},
            {"stdin": "z\n", "expected_stdout": "0"},
        ],
    },
]

PROBLEMS_BY_ID = {p["id"]: p for p in PROBLEMS}

PUBLIC_FIELDS = ["id", "title", "difficulty", "topic_tags", "statement"]


def public_view(problem: dict) -> dict:
    """Strip ground truth before anything is sent to the client. If the
    frontend could see optimal_approach, the interview would be pointless."""
    return {k: problem[k] for k in PUBLIC_FIELDS}
