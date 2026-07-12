
import subprocess
import sys
import tempfile
from pathlib import Path

from . import config


def _run_once_subprocess(code_path: Path, stdin_text: str) -> tuple[str, str, bool]:
    """Returns (stdout, stderr, timed_out)."""
    try:
        proc = subprocess.run(
            [sys.executable, "-I", str(code_path)],
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=config.RUN_TIMEOUT_SECONDS,
            cwd=code_path.parent,
        )
        return proc.stdout, proc.stderr, False
    except subprocess.TimeoutExpired:
        return "", "", True


def _run_once_docker(code_dir: Path, stdin_text: str) -> tuple[str, str, bool]:
    cmd = [
        "docker", "run", "--rm", "-i",
        "--network", "none",
        "--memory", "128m",
        "--cpus", "0.5",
        "--pids-limit", "64",
        "--read-only",
        "--user", "nobody",
        "-v", f"{code_dir}:/code:ro",
        config.DOCKER_IMAGE,
        "python", "/code/solution.py",
    ]
    try:
        proc = subprocess.run(
            cmd,
            input=stdin_text,
            capture_output=True,
            text=True,
            
            timeout=config.RUN_TIMEOUT_SECONDS + 10,
        )
        return proc.stdout, proc.stderr, False
    except subprocess.TimeoutExpired:
        return "", "", True


def run_code(code: str, test_cases: list[dict]) -> dict:
    """Run `code` against every test case and return a structured report.

    Output comparison is whitespace-tolerant: trailing whitespace is stripped
    from every line so `print("0 1")` and `print("0 1 ")` both pass.
    """
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        code_path = Path(tmp) / "solution.py"
        code_path.write_text(code)

        for i, tc in enumerate(test_cases):
            if config.RUNNER == "docker":
                stdout, stderr, timed_out = _run_once_docker(Path(tmp), tc["stdin"])
            else:
                stdout, stderr, timed_out = _run_once_subprocess(code_path, tc["stdin"])

            expected = _normalize(tc["expected_stdout"])
            actual = _normalize(stdout)
            passed = (not timed_out) and (actual == expected)
            results.append({
                "case": i + 1,
                "passed": passed,
                "timed_out": timed_out,
                "expected": expected,
                "actual": actual if not timed_out else "(timed out)",
                
                "stderr": stderr.strip()[:500],
            })

    passed_count = sum(r["passed"] for r in results)
    return {"passed": passed_count, "total": len(results), "results": results}


def summarize_for_transcript(report: dict) -> str:

    lines = [f"Code run: {report['passed']}/{report['total']} test cases passed."]
    for r in report["results"]:
        if r["passed"]:
            lines.append(f"  case {r['case']}: PASS")
        elif r["timed_out"]:
            lines.append(f"  case {r['case']}: TIMED OUT")
        else:
            lines.append(
                f"  case {r['case']}: FAIL (expected {r['expected']!r}, got {r['actual']!r})"
                + (f" stderr: {r['stderr'][:120]}" if r["stderr"] else "")
            )
    return "\n".join(lines)


def _normalize(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines())
