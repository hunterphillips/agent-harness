"""Tests for scripts/codex-memory.py: which memory folder a Codex session gets,
and when it gets none. Uses a temporary repo and home; no network.

    python3 eval/test_codex_memory.py
"""
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/codex-memory.py"
spec = importlib.util.spec_from_file_location("codex_memory", SCRIPT)
cm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cm)


def git(cwd, *args):
    subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        check=True, capture_output=True,
    )


class Context(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(os.path.realpath(tmp.name))
        self.repo = base / "my.repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "init")
        self.home = base / "home"
        self.env = {"HOME": str(self.home)}
        self.memory = cm.memory_dir(str(self.repo), str(self.home / ".claude"))
        self.memory.mkdir(parents=True)
        (self.memory / "MEMORY.md").write_text("# Memory Index\n\n- [One](one.md) — a rule\n")

    def test_folder_name_matches_claude_code(self):
        self.assertEqual(
            cm.memory_dir("/Users/a.b/work_dir/app", "/h/.claude"),
            Path("/h/.claude/projects/-Users-a-b-work-dir-app/memory"),
        )

    def test_main_checkout_and_subfolder_get_the_index(self):
        sub = self.repo / "src"
        sub.mkdir()
        for cwd in (self.repo, sub):
            text = cm.context({"cwd": str(cwd)}, self.env)
            self.assertIn("- [One](one.md) — a rule", text)
            self.assertIn(f"Folder: {self.memory}", text)

    def test_linked_worktree_shares_the_main_checkout_memory(self):
        worktree = self.repo.parent / "wt"
        git(self.repo, "worktree", "add", "-q", str(worktree), "-b", "task")
        self.assertIn(f"Folder: {self.memory}", cm.context({"cwd": str(worktree)}, self.env))

    def test_nothing_for_a_delegated_worker(self):
        env = dict(self.env, HARNESS_DELEGATED="1")
        self.assertEqual(cm.context({"cwd": str(self.repo)}, env), "")

    def test_nothing_for_a_codex_exec_run(self):
        log = self.repo.parent / "rollout.jsonl"
        log.write_text(json.dumps({"type": "session_meta", "payload": {"source": "exec"}}) + "\n")
        event = {"cwd": str(self.repo), "transcript_path": str(log)}
        self.assertEqual(cm.context(event, self.env), "")
        log.write_text(json.dumps({"type": "session_meta", "payload": {"source": "vscode"}}) + "\n")
        self.assertIn("one.md", cm.context(event, self.env))

    def test_project_without_memories_gets_the_saving_rule_and_folder(self):
        (self.memory / "MEMORY.md").unlink()
        text = cm.context({"cwd": str(self.repo)}, self.env)
        self.assertIn(f"Folder: {self.memory}", text)
        self.assertIn(cm.NO_INDEX, text)
        self.assertIn("ask before saving", text)

    def test_long_index_is_cut_at_the_line_limit(self):
        lines = [f"- [M{i}](m{i}.md) — rule {i}" for i in range(cm.MAX_LINES + 30)]
        (self.memory / "MEMORY.md").write_text("\n".join(lines) + "\n")
        text = cm.context({"cwd": str(self.repo)}, self.env)
        self.assertIn(lines[cm.MAX_LINES - 1], text)
        self.assertNotIn(lines[cm.MAX_LINES], text)
        self.assertIn("30 more lines in", text)


if __name__ == "__main__":
    unittest.main()
