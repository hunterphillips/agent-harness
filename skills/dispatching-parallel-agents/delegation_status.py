#!/usr/bin/env python3
"""Print what an orchestrating session needs before it hands work off: how much
of the Claude and Codex subscriptions is used, and the current model for each
tier on both. It reports and never recommends; the policy that says what to do
with a reading is delegation.md, beside this file.

    delegation_status.py            print the block, reading whatever is stale
    delegation_status.py --refresh  ignore the cache
    delegation_status.py --quiet    read what is due and print nothing
    delegation_status.py --hook     SessionStart hook: print the cached block and
                                    refresh in the background; never waits, exits 0

Sources, all official and local to the logged-in CLIs:
  Claude limits            claude -p "/usage" (the usage_report on its stream-json reply)
  Codex limits and models  one codex app-server connection: account/rateLimits/read, model/list
Claude models need no lookup: the aliases move with each CLI release.

Runs on the system Python 3.9; standard library only.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import select
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

CACHE = Path(os.environ.get("DELEGATION_STATUS_CACHE", str(Path.home() / ".cache/harness/delegation-status.json")))
TTL = 600  # seconds a reading is reused; Claude's usage endpoint is rate limited
RETRY = 120  # seconds before a failed read is tried again
# Set on every delegated run, and on this script's own claude child: a worker does
# the task it was given and does not need the status block or start a probe.
DELEGATED_ENV = "HARNESS_DELEGATED"
LOW_FLOOR, LOW_LONG, LOW_SHORT = 97, 80, 90  # percent used
DAY = 1440  # minutes; a window at least this long is a "long" one
CLAUDE_MODELS = {"frontier": "fable", "standard": "opus", "light": "sonnet"}
CODEX_FAMILIES = {"frontier": "astra", "standard": "sol", "light": "luna"}  # the one place a renamed family is edited
TIERS = ("frontier", "standard", "light")
POLICY = Path(__file__).resolve().parent / "delegation.md"


# --- parsing (pure) ---------------------------------------------------------

def _epoch(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def parse_claude(report):
    """usage_report -> windows. Rows are classified on `kind`, never on a label."""
    windows = []
    for row in (report.get("rate_limits") or {}).get("limits") or []:
        kind, percent = row.get("kind"), row.get("percent")
        if percent is None:
            continue
        scope = (row.get("scope") or {}).get("model") or {}
        long_window = row.get("group") == "weekly" or str(kind).startswith("weekly")
        if kind == "session":
            name = "5-hour"
        elif kind == "weekly_all":
            name = "Week"
        elif scope.get("display_name"):
            name = "Week " + scope["display_name"]
        else:
            name = str(kind)
        windows.append({
            "name": name,
            "minutes": 10080 if long_window else 300,
            "percent": float(percent),
            "resets_at": _epoch(row.get("resets_at")),
            "scoped": bool(row.get("scope")),
        })
    return windows


def parse_codex(result):
    """account/rateLimits/read result -> reading. `rateLimits` is the single-bucket
    view kept for older clients; the `codex` bucket is read by id when present. A
    window is named by its length: an account may have only a weekly one."""
    limits = (result.get("rateLimitsByLimitId") or {}).get("codex") or result.get("rateLimits") or {}
    windows = []
    for key in ("primary", "secondary"):
        row = limits.get(key)
        if not row or row.get("usedPercent") is None or not row.get("windowDurationMins"):
            continue
        minutes = row["windowDurationMins"]
        name = {300: "5-hour", 10080: "Week"}.get(minutes) or ("%g-hour" % (minutes / 60) if minutes < DAY else "%g-day" % (minutes / DAY))
        windows.append({
            "name": name,
            "minutes": minutes,
            "percent": float(row["usedPercent"]),
            "resets_at": _epoch(row.get("resetsAt")),
            "scoped": False,
        })
    # The backend's own verdict, apart from any window's percentage.
    reached = bool(limits.get("rateLimitReachedType")) or result.get("ordinaryUsageAllowed") is False
    return {"windows": windows, "reached": reached}


def pick_codex_models(models):
    """model/list entries -> the model for each tier: the highest-numbered visible
    model of the tier's family that Codex is not steering people away from."""
    best = {}
    for model in models:
        match = re.fullmatch(r"gpt-(\d+(?:\.\d+)*)-([a-z]+)", str(model.get("model", "")))
        if not match or model.get("hidden") or model.get("upgrade"):
            continue
        version = tuple(int(part) for part in match.group(1).split("."))
        family = match.group(2)
        if family not in best or version > best[family][0]:
            best[family] = (version, model["model"])
    return {tier: best[family][1] if family in best else None for tier, family in CODEX_FAMILIES.items()}


def live(windows, now):
    """Windows whose reading still holds. One whose reset has passed says nothing
    about the new window, so it is dropped rather than counted as empty."""
    return [w for w in windows if w.get("resets_at") is None or w["resets_at"] > now]


def window_state(window, now):
    """out: the allowance is spent. low: nearly spent, or past the threshold with
    more of the window left than of the allowance, so the rest has to be made to
    last. Past the threshold with the reset close is ok: carry on."""
    percent = window["percent"]
    if percent >= 100:
        return "out"
    if percent >= LOW_FLOOR:
        return "low"
    if percent >= (LOW_LONG if window["minutes"] >= DAY else LOW_SHORT):
        reset = window.get("resets_at")
        if reset is None:
            return "low"
        time_left = (reset - now) / (window["minutes"] * 60)
        return "low" if time_left > (100 - percent) / 100 else "ok"
    return "ok"


def provider_state(entry, now):
    """ok, low, out, or unknown, from the provider-wide windows. A limit scoped
    to one model is reported beside it and does not change the provider's state.
    "Limit reached" is the provider's word at the time of the reading: it stands
    while the reading is fresh or a window it was read with has not reset."""
    reading = (entry or {}).get("value")
    if not reading:
        return "unknown"
    wide = [w for w in live(reading["windows"], now) if not w["scoped"]]
    if reading.get("reached") and (wide or now - entry["at"] < TTL):
        return "out"
    states = [window_state(w, now) for w in wide]
    if not states:
        return "unknown"
    return "out" if "out" in states else "low" if "low" in states else "ok"


# --- reading ----------------------------------------------------------------

def run(args, timeout, cwd=None, env=None):
    done = subprocess.run(args, capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env, stdin=subprocess.DEVNULL)
    return done.stdout


def read_claude(timeout, run=run):
    # An empty directory with project settings only keeps the user's hooks, plugins
    # and CLAUDE.md out of the child; nothing is saved and no model is called.
    empty = CACHE.parent / "empty"
    empty.mkdir(parents=True, exist_ok=True)
    out = run(
        ["claude", "-p", "/usage", "--output-format", "stream-json", "--verbose",
         "--setting-sources", "project", "--no-session-persistence"],
        timeout, cwd=str(empty), env=dict(os.environ, **{DELEGATED_ENV: "1"}),
    )
    for line in out.splitlines():
        if '"usage_report"' in line:
            return {"claude": {"windows": parse_claude(json.loads(line)["usage_report"])}}
    raise ValueError("no usage_report in the /usage reply")


class Replies:
    """JSON-RPC replies from a pipe, one JSON object per line. Reads the raw
    descriptor and splits lines itself: a buffered reader can hold a second line
    that select() cannot see, and blocks on a line that never ends."""

    def __init__(self, fd, deadline):
        self.fd, self.deadline, self.buffer = fd, deadline, b""

    def reply(self, request_id):
        """The result for request_id, skipping notifications; None on a timeout,
        a closed pipe, or an error reply."""
        while True:
            while b"\n" in self.buffer:
                line, self.buffer = self.buffer.split(b"\n", 1)
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if isinstance(message, dict) and message.get("id") == request_id:
                    return message.get("result")
            remaining = self.deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.fd], [], [], remaining)[0]:
                return None
            chunk = os.read(self.fd, 65536)
            if not chunk:
                return None
            self.buffer += chunk


def codex_rpc(requests, timeout):
    """Send JSON-RPC requests over one app-server stdio connection and return a
    result per request, None where that request failed."""
    proc = subprocess.Popen(["codex", "-s", "read-only", "-a", "never", "app-server"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    replies = Replies(proc.stdout.fileno(), time.monotonic() + timeout)

    def send(message):
        proc.stdin.write(json.dumps(message).encode() + b"\n")
        proc.stdin.flush()

    try:
        send({"id": 0, "method": "initialize", "params": {"clientInfo": {"name": "delegation-status", "title": "delegation-status", "version": "1"}}})
        if replies.reply(0) is None:
            raise TimeoutError("codex app-server did not answer")
        send({"method": "initialized"})
        results = []
        for number, (method, params) in enumerate(requests, start=1):
            send({"id": number, "method": method, "params": params})
            results.append(replies.reply(number))
        return results
    finally:
        proc.kill()
        proc.wait()


def read_codex(timeout, rpc=codex_rpc):
    """Limits and models fail independently: a source that did not answer is left
    out. model/list with no limit returns the whole visible catalog."""
    limits, models = rpc([("account/rateLimits/read", None), ("model/list", {})], timeout)
    found = {}
    if limits:
        found["codex"] = parse_codex(limits)
    if models and models.get("data"):
        found["models"] = pick_codex_models(models["data"])
    return found


# Each reader returns the sources it read; a source it leaves out failed.
READERS = {"claude": (read_claude, ("claude",)), "codex": (read_codex, ("codex", "models"))}
SOURCES = ("claude", "codex", "models")


def load_cache():
    try:
        return json.loads(CACHE.read_text())
    except (OSError, ValueError):
        return {}


def save_cache(cache):
    temp = CACHE.with_name(CACHE.name + ".%d.tmp" % os.getpid())
    temp.write_text(json.dumps(cache))
    os.replace(temp, CACHE)


def due(entry, now, refresh):
    entry = entry or {}
    if now - entry.get("failed", 0) < RETRY:
        return False
    return refresh or now - entry.get("at", 0) >= TTL


def gather(now, refresh=False, timeout=8, readers=READERS):
    """Refresh what is due and return the cache. Each source keeps the time of its
    last good reading, which a failed read never moves; the block prints a
    reading's age once it is older than TTL. One process refreshes at a time: a
    second one waits for the lock, finds the cache fresh, and reads nothing."""
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(str(CACHE) + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        cache = load_cache()
        stale = [name for name, (_, sources) in readers.items() if any(due(cache.get(s), now, refresh) for s in sources)]
        if not stale:
            return cache

        def attempt(name):
            try:
                return name, readers[name][0](timeout)
            except Exception:
                return name, {}
        with ThreadPoolExecutor(len(stale)) as pool:
            for name, found in pool.map(attempt, stale):
                for source in readers[name][1]:
                    if source in found:
                        cache[source] = {"at": now, "value": found[source]}
                    else:
                        cache[source] = dict(cache.get(source) or {}, failed=now)
        save_cache(cache)
        return cache


# --- rendering --------------------------------------------------------------

def _when(epoch, now):
    then, today = datetime.fromtimestamp(epoch), datetime.fromtimestamp(now)
    return then.strftime("%H:%M") if then.date() == today.date() else then.strftime("%a %H:%M")


def _age(seconds):
    return "%dm" % (seconds // 60) if seconds < 5400 else "%dh" % round(seconds / 3600)


def provider_line(label, entry, now):
    reading = (entry or {}).get("value")
    state = provider_state(entry, now)
    if not reading:
        return "%s: unknown, no reading." % label
    age = now - entry["at"]
    parts = []
    for window in live(reading["windows"], now):
        text = "%s %d%%" % (window["name"], round(window["percent"]))
        if window["scoped"]:
            scoped_state = window_state(window, now)
            text += "" if scoped_state == "ok" else " (%s)" % scoped_state
        elif window.get("resets_at"):
            text += ", resets %s" % _when(window["resets_at"], now)
            if window["minutes"] >= DAY:
                text += " (%.1f days left)" % ((window["resets_at"] - now) / 86400)
        parts.append(text)
    head = "%s: %s%s." % (label, state, ", read %s ago" % _age(age) if age >= TTL else "")
    return (head + " " + ". ".join(parts) + ".") if parts else head


def render(cache, now):
    entry = cache.get("models") or {}
    models = entry.get("value") or {}
    codex = " / ".join(models.get(tier) or "unknown" for tier in TIERS)
    if models and now - entry["at"] >= TTL:
        codex += ", read %s ago" % _age(now - entry["at"])
    return "\n".join([
        "Delegation status (%s)" % datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M"),
        provider_line("Claude", cache.get("claude"), now),
        provider_line("Codex", cache.get("codex"), now),
        "Models (%s): Claude %s, aliases. Codex %s." % (
            " / ".join(TIERS), " / ".join(CLAUDE_MODELS[tier] for tier in TIERS), codex),
        "Policy: %s" % POLICY,
    ])


def hook(now):
    """Never waits: print what is cached, and start a refresh for the next reader
    when something is due. A delegated worker gets nothing."""
    if DELEGATED_ENV in os.environ:
        return
    cache = load_cache()
    if any(due(cache.get(source), now, False) for source in SOURCES):
        # Not --refresh: the child rechecks what is due once it holds the lock, so
        # several sessions starting together still make one probe.
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--quiet"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    if any((cache.get(source) or {}).get("value") for source in SOURCES):
        print(render(cache, now))


def main(argv):
    now = time.time()
    if "--hook" in argv:
        try:
            hook(now)
        except Exception:
            pass
        return 0
    try:
        cache = gather(now, refresh="--refresh" in argv)
        if "--quiet" not in argv:
            print(render(cache, now))
    except Exception as error:
        print("delegation status failed: %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
