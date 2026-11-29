#!/usr/bin/env python3
"""Grade a workspace snapshot against a SlopCodeBench problem's hidden tests.

    grade.py PROBLEM_DIR SNAPSHOT_DIR CHECKPOINT_NUMBER

Copies the snapshot to a temp directory, adds the problem's tests for checkpoints
1..N (earlier ones are the regression tests), and runs them as the benchmark's
runner does in its local environment: `uv run <entry_file>.py` as the entry point,
test dependencies through uvx. Prints JSON: passed/total per test file.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TEST_DEPENDENCIES = ["pytest", "pytest-json-report", "pytest-timeout", "jsonschema", "deepdiff", "pyyaml"]
IGNORE = shutil.ignore_patterns(".claude", ".venv", "venv", "__pycache__", ".git", "thoughts", ".pytest_cache")


def problem_config(problem):
    """The few config.yaml fields needed, read without a YAML dependency."""
    text = (problem / "config.yaml").read_text()
    entry = re.search(r"^entry_file:\s*(\S+)", text, re.M).group(1)
    deps = re.search(r"^test_dependencies:\n((?:\s+-\s*.+\n?)+)", text, re.M)
    deps = re.findall(r"-\s*(\S+)", deps.group(1)) if deps else []
    assets = re.search(r"^static_assets:\n((?:[ \t]+.+\n?)+)", text, re.M)
    assets = dict(re.findall(r"^\s{2}(\w+):\n\s+path:\s*(\S+)", assets.group(1), re.M)) if assets else {}
    checkpoints = len(list(problem.glob("checkpoint_*.md")))
    return {"entry_file": entry.strip("\"'"), "test_dependencies": deps, "static_assets": assets,
            "checkpoints": checkpoints}


def grade(problem, snapshot, number, timeout=1800):
    config = problem_config(problem)
    with tempfile.TemporaryDirectory(prefix="scb-grade-") as temp:
        work = Path(temp) / "work"
        shutil.copytree(snapshot, work, ignore=IGNORE, symlinks=True)
        tests = work / "tests"
        if tests.exists():
            shutil.rmtree(tests)  # the agent's own tests are not the grade
        shutil.copytree(problem / "tests", tests)
        for name, path in config["static_assets"].items():
            shutil.copytree(problem / path, tests / "assets" / name, dirs_exist_ok=True)
        for stray in ("pytest.ini", "conftest.py", "pyproject.toml", "uv.lock", "setup.cfg", "tox.ini"):
            (work / stray).unlink(missing_ok=True)
        (work / "pytest.ini").write_text(
            "[pytest]\ntestpaths = tests\nmarkers =\n    functionality: non-core\n    error: error handling\n"
            "    regression: prior checkpoints\n")
        subprocess.run(["uv", "init", "--no-workspace"], cwd=work, capture_output=True, text=True)
        if (work / "requirements.txt").exists():
            added = subprocess.run(["uv", "add", "-r", "requirements.txt"], cwd=work, capture_output=True, text=True)
            setup_error = added.stderr[-400:] if added.returncode else None
        else:
            setup_error = None
        files = [f"tests/test_checkpoint_{n}.py" for n in range(1, number + 1)]
        deps = TEST_DEPENDENCIES + config["test_dependencies"]
        command = ["uvx", *[f"--with={dep}" for dep in deps], "pytest", "--timeout=120",
                   f"--entrypoint=uv run {config['entry_file']}.py", f"--checkpoint=checkpoint_{number}",
                   "--confcutdir=tests", "--json-report", "--json-report-file=report.json",
                   "--json-report-omit=traceback", "--json-report-omit=streams", "--json-report-omit=log",
                   "--json-report-omit=collectors", "--json-report-omit=warnings", "-q", "-p", "no:cacheprovider",
                   *files]
        try:
            proc = subprocess.run(command, cwd=work, capture_output=True, text=True, timeout=timeout)
            tail = (proc.stdout + proc.stderr)[-600:]
        except subprocess.TimeoutExpired:
            tail = f"pytest timed out after {timeout} s"
        report = work / "report.json"
        by_file = {}
        if report.exists():
            for test in json.loads(report.read_text()).get("tests", []):
                name = test["nodeid"].split("::")[0].rsplit("/", 1)[-1]
                entry = by_file.setdefault(name, {"passed": 0, "total": 0})
                if test["outcome"] != "skipped":
                    entry["total"] += 1
                    entry["passed"] += test["outcome"] == "passed"
        current = by_file.get(f"test_checkpoint_{number}.py", {"passed": 0, "total": 0})
        prior = [v for k, v in by_file.items() if k != f"test_checkpoint_{number}.py"]
        result = {
            "checkpoint": number,
            "passed": sum(v["passed"] for v in by_file.values()), "total": sum(v["total"] for v in by_file.values()),
            "current_passed": current["passed"], "current_total": current["total"],
            "regression_passed": sum(v["passed"] for v in prior), "regression_total": sum(v["total"] for v in prior),
            "setup_error": setup_error,
        }
        if not result["total"]:
            result["error"] = tail
        return result


if __name__ == "__main__":
    print(json.dumps(grade(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))))
