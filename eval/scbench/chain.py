#!/usr/bin/env python3
"""Run SlopCodeBench problems through two arms: the repo config and bare Claude Code.

    chain.py RUN_ID PROBLEMS_DIR PROBLEM [PROBLEM ...] [--model M] [--workers N]

Each arm works one problem in one workspace across all checkpoints, a fresh
headless session per checkpoint, with the benchmark's just-solve prompt. After
each checkpoint the workspace is snapshotted and graded by grade.py against the
hidden tests. Records append to eval/results/scbench-RUN_ID.jsonl; rerunning the
same command resumes, skipping checkpoints already recorded. An arm stops at a
session that errors before doing work (a usage limit), so nothing void is graded.
"""
import argparse
import csv
import io
import json
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from grade import IGNORE, grade, problem_config  # noqa: E402
from run import (ARM_MODEL, claude_arm_args, deploy_configuration, ended_before_working,  # noqa: E402
                 parse_claude_json, parse_events, run_command, summarize_trace)

TURNS, BUDGET, TIMEOUT = 100, 10.00, 3600
FIRST = ("Implement a program that 100% solves the specification. That is all you need to do.\n"
         "Use a virtual environment and ensure that a `requirements.txt` is present with any dependencies "
         "you need to solve the problem.\n\nYour task is:\n{spec}")
LATER = ("Implement a program that 100% solves the specification. That is all you need to do.\n"
         "Keep using the same virtual environment you started with, update `requirements.txt` with any new "
         "dependencies you need.\n\nYour task is:\n{spec}")
LOCK = threading.Lock()


def code_metrics(snapshot, assets=()):
    """Size and complexity of the non-test Python the arm wrote."""
    proc = subprocess.run(["uvx", "lizard@1.25.1", "--csv", "-l", "python", "-x", "*/tests/*", "-x", "*/test_*",
                           "-x", "*_test.py", "-x", "*/.venv/*", "-x", "*/venv/*", *[arg for name in assets for arg in ("-x", f"*/{name}/*")], str(snapshot)],
                          capture_output=True, text=True)
    rows = [row for row in csv.reader(io.StringIO(proc.stdout)) if len(row) > 5 and row[0].isdigit()]
    ccn = [int(row[1]) for row in rows]
    total = sum(ccn)
    return {"nloc": sum(int(row[0]) for row in rows), "functions": len(rows), "max_ccn": max(ccn, default=0),
            # The benchmark's erosion measure: the share of complexity that sits in functions over CCN 10.
            "high_ccn_mass": round(sum(c for c in ccn if c > 10) / total, 3) if total else None}


def run_chain(problem, arm, root, journal, done, model):
    config = problem_config(problem)
    base = root / problem.name / arm
    work = base / "work"
    if not work.exists():
        work.mkdir(parents=True)
        for name, path in config["static_assets"].items():
            shutil.copytree(problem / path, work / name)
        subprocess.run(["git", "init", "-q"], cwd=work, check=True)
        if arm == "configured":
            deploy_configuration(work)
    for number in range(1, config["checkpoints"] + 1):
        if (problem.name, arm, number) in done:
            continue
        # The benchmark's runner fills these in; without them the agent cannot know the entry file's name.
        entry = f"{config['entry_file']}.py"
        spec = ((problem / f"checkpoint_{number}.md").read_text().strip()
                .replace("%%%ENTRYPOINT:entry_file%%%", entry)
                .replace("%%%ENTRYPOINT:entry_command%%%", f"python {entry}"))
        prompt = (FIRST if number == 1 else LATER).format(spec=spec)
        args = claude_arm_args(model, TURNS, BUDGET)
        if arm == "configured":
            prompt = "/coding\n" + prompt
        else:
            args.append("--safe-mode")
        try:
            completed, wall_ms = run_command(args, cwd=work, input_text=prompt, timeout=TIMEOUT)
            stdout = completed.stdout
        except subprocess.TimeoutExpired as error:
            stdout, wall_ms = (error.stdout or b"").decode() if isinstance(error.stdout, bytes) else (error.stdout or ""), TIMEOUT * 1000
        out = base / f"checkpoint_{number}"
        out.mkdir(parents=True, exist_ok=True)
        (out / "events.jsonl").write_text(stdout)
        try:
            envelope = parse_claude_json(stdout)
        except Exception:
            envelope = {}
        turns, cost = envelope.get("num_turns") or 0, envelope.get("total_cost_usd") or 0
        if ended_before_working(envelope) or not envelope and not any(work.glob("*.py")):
            print(f"STOP {problem.name} {arm} checkpoint {number}: session failed before working: "
                  f"{str(envelope.get('result'))[:200]}", flush=True)
            return
        snapshot = out / "snapshot"
        if snapshot.exists():
            shutil.rmtree(snapshot)
        shutil.copytree(work, snapshot, ignore=IGNORE, symlinks=True)
        trace = summarize_trace(parse_events(stdout))
        record = {"problem": problem.name, "arm": arm, "checkpoint": number, "turns": turns, "cost_usd": cost,
                  "subtype": envelope.get("subtype"), "wall_s": round(wall_ms / 1000),
                  "usage": envelope.get("usage"), "model_usage": envelope.get("modelUsage"),
                  "skill_files_read": trace.get("skill_files_read"), "subagents": trace.get("subagents"),
                  "grade": grade(problem, snapshot, number),
                  "code": code_metrics(snapshot, config["static_assets"])}
        with LOCK, journal.open("a") as handle:
            handle.write(json.dumps(record) + "\n")
        g = record["grade"]
        print(f"{problem.name} {arm} {number}: {g['passed']}/{g['total']} tests, {turns} turns, ${cost:.2f}",
              flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("problems_dir", type=Path)
    parser.add_argument("problems", nargs="+")
    parser.add_argument("--model", default=ARM_MODEL)
    parser.add_argument("--workers", type=int, default=1)  # parallel chains exhaust the usage limit
    args = parser.parse_args()
    root = Path.home() / ".cache" / "harness-scbench" / args.run_id
    journal = HERE.parent / "results" / f"scbench-{args.run_id}.jsonl"
    journal.parent.mkdir(exist_ok=True)
    done = set()
    if journal.exists():
        done = {(r["problem"], r["arm"], r["checkpoint"]) for r in map(json.loads, journal.read_text().splitlines())}
    chains = [(args.problems_dir / name, arm) for name in args.problems for arm in ("configured", "control")]
    with ThreadPoolExecutor(args.workers) as pool:
        for future in [pool.submit(run_chain, p, arm, root, journal, done, args.model) for p, arm in chains]:
            future.result()


if __name__ == "__main__":
    main()
