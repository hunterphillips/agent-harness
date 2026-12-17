"""Tests for skills/dispatching-parallel-agents/delegation_status.py: parsing,
model selection, the state rule, and how many reads a run makes. No network.

    python3 eval/test_delegation_status.py
"""
import importlib.util
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "skills/dispatching-parallel-agents/delegation_status.py"
spec = importlib.util.spec_from_file_location("delegation_status", SCRIPT)
ds = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ds)

NOW = 1_800_000_000.0
WEEK = 10080


def window(percent, days_left=3.0, minutes=WEEK, scoped=False, name="Week"):
    resets_at = None if days_left is None else NOW + days_left * 86400
    return {"name": name, "minutes": minutes, "percent": percent, "resets_at": resets_at, "scoped": scoped}


class Models(unittest.TestCase):
    def test_highest_visible_model_per_family(self):
        models = [
            {"model": "gpt-6.9-astra", "hidden": False, "upgrade": None},
            {"model": "gpt-6.10-astra", "hidden": False, "upgrade": None},
            {"model": "gpt-7-astra", "hidden": True, "upgrade": None},
            {"model": "gpt-6.2-sol", "hidden": False, "upgrade": None},
            {"model": "gpt-6.3-sol", "hidden": False, "upgrade": "gpt-6.2-sol"},
            {"model": "gpt-6.1-terra", "hidden": False, "upgrade": None},
            {"model": "codex-auto-review", "hidden": False, "upgrade": None},
        ]
        self.assertEqual(
            ds.pick_codex_models(models),
            {"frontier": "gpt-6.10-astra", "standard": "gpt-6.2-sol", "light": None},
        )


class Parsing(unittest.TestCase):
    def test_claude_rows_are_classified_by_kind(self):
        report = {"rate_limits": {"limits": [
            {"kind": "session", "group": "session", "percent": 16, "resets_at": "2027-01-15T10:30:00+00:00", "scope": None},
            {"kind": "weekly_all", "group": "weekly", "percent": 19, "resets_at": "2027-01-20T05:00:00Z", "scope": None},
            {"kind": "weekly_scoped", "group": "weekly", "percent": 13, "resets_at": None,
             "scope": {"model": {"display_name": "Fable"}, "surface": None}},
        ]}}
        windows = ds.parse_claude(report)
        self.assertEqual([(w["name"], w["minutes"], w["percent"], w["scoped"]) for w in windows],
                         [("5-hour", 300, 16.0, False), ("Week", WEEK, 19.0, False), ("Week Fable", WEEK, 13.0, True)])
        self.assertIsInstance(windows[1]["resets_at"], float)

    def test_codex_bucket_is_read_by_id_and_may_hold_only_a_weekly_window(self):
        weekly = {"usedPercent": 54, "windowDurationMins": WEEK, "resetsAt": NOW + 86400}
        result = {
            "rateLimits": {"primary": {"usedPercent": 1, "windowDurationMins": 300, "resetsAt": NOW}},
            "rateLimitsByLimitId": {"codex": {"primary": weekly, "secondary": None, "rateLimitReachedType": None}},
        }
        reading = ds.parse_codex(result)
        self.assertEqual([(w["name"], w["percent"]) for w in reading["windows"]], [("Week", 54.0)])
        self.assertFalse(reading["reached"])

    def test_an_empty_codex_reply_is_unknown(self):
        reading = ds.parse_codex({"rateLimits": {"primary": None, "secondary": None}})
        self.assertEqual(ds.provider_state({"at": NOW, "value": reading}, NOW), "unknown")

    def test_the_backend_refusing_ordinary_usage_counts_as_a_limit_reached(self):
        weekly = {"usedPercent": 30, "windowDurationMins": WEEK, "resetsAt": NOW + 86400}
        reading = ds.parse_codex({"ordinaryUsageAllowed": False, "rateLimits": {"primary": weekly}})
        self.assertEqual(ds.provider_state({"at": NOW, "value": reading}, NOW), "out")


class State(unittest.TestCase):
    def state(self, *windows, reached=False, age=0):
        return ds.provider_state({"at": NOW - age, "value": {"windows": list(windows), "reached": reached}}, NOW)

    def test_past_the_threshold_is_low_only_while_more_time_than_allowance_is_left(self):
        self.assertEqual(self.state(window(79, days_left=6)), "ok")
        self.assertEqual(self.state(window(85, days_left=4)), "low")   # 57% of the week left, 15% of the allowance
        self.assertEqual(self.state(window(85, days_left=0.1)), "ok")  # resets in about two hours
        self.assertEqual(self.state(window(92, days_left=3 / 24, minutes=300)), "low")
        self.assertEqual(self.state(window(85, days_left=3 / 24, minutes=300)), "ok")

    def test_nearly_spent_is_low_and_spent_is_out_whatever_the_time_left(self):
        self.assertEqual(self.state(window(98, days_left=0.01)), "low")
        self.assertEqual(self.state(window(100, days_left=0.01)), "out")
        self.assertEqual(self.state(window(10), reached=True), "out")

    def test_a_window_past_its_reset_is_dropped_not_counted_as_empty(self):
        self.assertEqual(self.state(window(99, days_left=-0.01)), "unknown")
        self.assertEqual(self.state(window(99, days_left=-0.01, minutes=300), window(30)), "ok")

    def test_a_scoped_limit_does_not_change_the_provider(self):
        self.assertEqual(self.state(window(20), window(100, scoped=True, name="Week Fable")), "ok")

    def test_a_limit_reached_does_not_outlive_the_window_it_was_read_with(self):
        self.assertEqual(self.state(window(100, days_left=1), reached=True, age=3600), "out")
        self.assertEqual(self.state(window(100, days_left=-0.01), reached=True, age=3600), "unknown")
        self.assertEqual(self.state(reached=True, age=1), "out")  # no window, fresh reading

    def test_no_reading_is_unknown(self):
        self.assertEqual(ds.provider_state(None, NOW), "unknown")


class Reads(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        patch = mock.patch.object(ds, "CACHE", Path(self.dir.name) / "status.json")
        patch.start()
        self.addCleanup(patch.stop)
        self.calls = []

    def readers(self, fail=(), models=True):
        def claude(timeout):
            self.calls.append("claude")
            if "claude" in fail:
                raise RuntimeError("rate limited")
            return {"claude": {"windows": [window(50)]}}

        def codex(timeout):
            self.calls.append("codex")
            if "codex" in fail:
                raise RuntimeError("not installed")
            found = {"codex": {"windows": [window(50)], "reached": False}}
            if models:
                found["models"] = {"frontier": "gpt-6.3-astra", "standard": "gpt-6.2-sol", "light": "gpt-6-luna"}
            return found
        return {"claude": (claude, ("claude",)), "codex": (codex, ("codex", "models"))}

    def test_one_read_per_provider_when_due_and_none_while_fresh(self):
        ds.gather(NOW, readers=self.readers())
        self.assertEqual(sorted(self.calls), ["claude", "codex"])
        ds.gather(NOW + ds.TTL - 1, readers=self.readers())
        self.assertEqual(len(self.calls), 2)
        ds.gather(NOW + ds.TTL, readers=self.readers())
        self.assertEqual(len(self.calls), 4)

    def test_a_failed_read_keeps_the_last_reading_with_its_age_and_backs_off(self):
        ds.gather(NOW, readers=self.readers())
        later = NOW + 2 * 3600
        cache = ds.gather(later, readers=self.readers(fail=("claude",)))
        text = ds.render(cache, later)
        self.assertIn("Claude: ok, read 2h ago.", text)
        self.assertIn("Codex: ok.", text)
        self.calls.clear()
        ds.gather(later + ds.RETRY - 1, readers=self.readers(fail=("claude",)))
        self.assertEqual(self.calls, [])
        ds.gather(later + ds.RETRY, readers=self.readers())
        self.assertEqual(self.calls, ["claude"])

    def test_nothing_readable_still_renders(self):
        cache = ds.gather(NOW, readers=self.readers(fail=("claude", "codex")))
        text = ds.render(cache, NOW)
        self.assertIn("Claude: unknown, no reading.", text)
        self.assertIn("Codex unknown / unknown / unknown", text)

    def test_model_names_from_an_old_reading_show_their_age(self):
        ds.gather(NOW, readers=self.readers())
        later = NOW + 2 * 3600
        cache = ds.gather(later, readers=self.readers(models=False))
        self.assertIn("Codex gpt-6.3-astra / gpt-6.2-sol / gpt-6-luna, read 2h ago.", ds.render(cache, later))

    def test_limits_without_models_keeps_the_limits(self):
        cache = ds.gather(NOW, readers=self.readers(models=False))
        self.assertIn("Codex: ok.", ds.render(cache, NOW))
        self.assertIn("Codex unknown / unknown / unknown", ds.render(cache, NOW))

    def test_a_second_process_waits_for_the_first_and_then_reads_nothing(self):
        ds.CACHE.parent.mkdir(parents=True, exist_ok=True)
        with open(str(ds.CACHE) + ".lock", "w") as held:
            ds.fcntl.flock(held, ds.fcntl.LOCK_EX)
            waiter = threading.Thread(target=ds.gather, args=(NOW,), kwargs={"readers": self.readers()})
            waiter.start()
            waiter.join(0.2)
            self.assertTrue(waiter.is_alive())
            self.assertEqual(self.calls, [])
            fresh = {"at": NOW, "value": {"windows": [window(50)], "reached": False}}
            ds.save_cache({"claude": fresh, "codex": fresh, "models": {"at": NOW, "value": {}}})
        waiter.join(5)
        self.assertFalse(waiter.is_alive())
        self.assertEqual(self.calls, [])


class Hook(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        for patch in (mock.patch.object(ds, "CACHE", Path(self.dir.name) / "status.json"),
                      mock.patch.object(ds.subprocess, "Popen")):
            patch.start()
            self.addCleanup(patch.stop)

    def test_prints_the_cache_and_starts_a_refresh_only_when_one_is_due(self):
        entry = {"at": NOW, "value": {"windows": [window(50)], "reached": False}}
        ds.save_cache({"claude": entry, "codex": entry, "models": {"at": NOW, "value": {}}})
        with mock.patch("builtins.print") as printed:
            ds.hook(NOW + 1)
            self.assertEqual(ds.subprocess.Popen.call_count, 0)
            ds.hook(NOW + ds.TTL)
            self.assertEqual(ds.subprocess.Popen.call_count, 1)
        self.assertEqual(printed.call_count, 2)

    def test_the_refresh_it_starts_is_not_forced(self):
        ds.hook(NOW)
        self.assertNotIn("--refresh", ds.subprocess.Popen.call_args[0][0])

    def test_prints_nothing_without_a_cache_and_nothing_at_all_in_a_delegated_run(self):
        with mock.patch("builtins.print") as printed:
            ds.hook(NOW)
            self.assertEqual(ds.subprocess.Popen.call_count, 1)
            with mock.patch.dict(os.environ, {ds.DELEGATED_ENV: ""}):  # set, even to nothing
                ds.hook(NOW)
            self.assertEqual(ds.subprocess.Popen.call_count, 1)
        printed.assert_not_called()

    def test_main_exits_zero_whatever_the_hook_does(self):
        with mock.patch.object(ds, "hook", side_effect=RuntimeError("boom")):
            self.assertEqual(ds.main(["--hook"]), 0)


class Framing(unittest.TestCase):
    def pipe(self):
        read, write = os.pipe()
        self.addCleanup(os.close, read)
        self.addCleanup(os.close, write)
        return read, write

    def test_a_reply_written_together_with_a_notification_is_found(self):
        read, write = self.pipe()
        os.write(write, b'{"method":"note"}\n{"id":1,"result":{"a":1}}\n{"id":2,"result":{"b":2}}\n')
        replies = ds.Replies(read, time.monotonic() + 2)
        self.assertEqual(replies.reply(1), {"a": 1})
        self.assertEqual(replies.reply(2), {"b": 2})

    def test_a_line_that_never_ends_gives_up_at_the_deadline(self):
        read, write = self.pipe()
        os.write(write, b'{"id":1,"resu')
        started = time.monotonic()
        self.assertIsNone(ds.Replies(read, started + 0.3).reply(1))
        self.assertLess(time.monotonic() - started, 1)


if __name__ == "__main__":
    unittest.main()
