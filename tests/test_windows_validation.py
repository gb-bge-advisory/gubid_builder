from contextlib import redirect_stderr
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts.run_tests import affected_modules, run_suite, shard
from scripts.windows_validation import run
from scripts.windows_step_validation import main as step_main, prepare_snapshot


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")


class ValidationHarnessTests(unittest.TestCase):
    def setUp(self):
        # Simulated launcher messages must not look like failures of a real validation run.
        silence = patch("sys.stdout", io.StringIO())
        silence.start()
        self.addCleanup(silence.stop)

    def test_step_launcher_writes_complete_autopilot_result(self):
        for returncode, status in ((0, "passed"), (1, "failed")):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                snapshot = root / "s"
                snapshot.mkdir()

                def child(*args, **kwargs):
                    kwargs["stdout"].write("Validation console output\n")
                    output = snapshot / "w"
                    output.mkdir()
                    (output / "report.json").write_text(json.dumps({"status": status}), encoding="utf-8")
                    (output / "test-output.txt").write_text("test details\n", encoding="utf-8")
                    return subprocess.CompletedProcess(args[0], returncode)

                with patch("scripts.windows_step_validation.ROOT", root), \
                     patch("scripts.windows_step_validation.prepare_snapshot", return_value=(snapshot, "abc")), \
                     patch("scripts.windows_step_validation.subprocess.run", side_effect=child):
                    self.assertEqual(step_main(["--step-script", "validate.ps1", "--autopilot-message"]), returncode)
                inbox = root / "autopilot_piloting"
                messages = list(inbox.glob("windows-validation-*.txt"))
                self.assertEqual(len(messages), 1)
                message = messages[0].read_text(encoding="utf-8")
                for value in ("Snapshot: abc", f"Exit code: {returncode}", f'"status": "{status}"',
                              "test details", "Validation console output", str(snapshot / "w")):
                    self.assertIn(value, message)
                self.assertEqual(list((inbox / ".pending-validation").iterdir()), [])

    def test_step_launcher_reports_preparation_failure_to_autopilot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            missing = root / "missing"
            with patch("scripts.windows_step_validation.ROOT", root), \
                 patch.dict(os.environ, {"GUBID_TOOLCHAIN_BIN": str(missing)}), \
                 redirect_stderr(io.StringIO()):
                self.assertEqual(step_main(["--step-script", "validate.ps1", "--autopilot-message"]), 2)
            messages = list((root / "autopilot_piloting").glob("windows-validation-*.txt"))
            self.assertEqual(len(messages), 1)
            message = messages[0].read_text(encoding="utf-8")
            self.assertIn("Snapshot: not prepared", message)
            self.assertIn(str(missing), message)

    def test_autopilot_message_keeps_console_output_without_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot = root / "s"
            snapshot.mkdir()

            def child(*args, **kwargs):
                kwargs["stdout"].write("Harness could not start\n")
                return subprocess.CompletedProcess(args[0], 2)

            with patch("scripts.windows_step_validation.ROOT", root), \
                 patch("scripts.windows_step_validation.prepare_snapshot", return_value=(snapshot, "abc")), \
                 patch("scripts.windows_step_validation.subprocess.run", side_effect=child):
                self.assertEqual(step_main(["--step-script", "validate.ps1", "--autopilot-message"]), 2)
            message, = (root / "autopilot_piloting").glob("windows-validation-*.txt")
            self.assertIn("Harness could not start", message.read_text(encoding="utf-8"))
            self.assertIn("Unavailable:", message.read_text(encoding="utf-8"))

    def test_autopilot_message_with_real_validation_child(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot = root / "s"
            (snapshot / "scripts").mkdir(parents=True)
            (snapshot / "tests").mkdir()
            for name in ("windows_validation.py", "run_tests.py"):
                shutil.copyfile(ROOT / "scripts" / name, snapshot / "scripts" / name)
            with patch("scripts.windows_step_validation.ROOT", root), \
                 patch("scripts.windows_step_validation.prepare_snapshot", return_value=(snapshot, "abc")), \
                 patch.dict(os.environ, {"GUBID_TOOLCHAIN_BIN": ""}):
                self.assertEqual(step_main(["--step-script", "validate.ps1", "--autopilot-message"]), 1)
            message, = (root / "autopilot_piloting").glob("windows-validation-*.txt")
            content = message.read_text(encoding="utf-8")
            self.assertIn("Validation failed:", content)
            self.assertIn('"native_windows": ' + ("true" if os.name == "nt" else "false"), content)
            self.assertIn('"status": "failed"', content)

    def test_autopilot_write_failure_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "autopilot_piloting").write_text("not a directory", encoding="utf-8")
            with patch("scripts.windows_step_validation.ROOT", root), \
                 patch.dict(os.environ, {"GUBID_TOOLCHAIN_BIN": str(root / "missing")}), \
                 redirect_stderr(io.StringIO()) as output:
                self.assertEqual(step_main(["--step-script", "validate.ps1", "--autopilot-message"]), 2)
            self.assertIn("Cannot write autopilot message", output.getvalue())

    def test_step_launcher_uses_short_snapshot_work_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            snapshot = Path(directory) / "s"
            snapshot.mkdir()
            with patch("scripts.windows_step_validation.prepare_snapshot", return_value=(snapshot, "abc")), \
                 patch("scripts.windows_step_validation.subprocess.run") as child:
                child.return_value.returncode = 0
                self.assertEqual(step_main(["--step-script", "validate.ps1"]), 0)
            args, kwargs = child.call_args
            self.assertEqual(args[0][-2:], ["--output", str(snapshot / "w")])
            self.assertEqual(kwargs["cwd"], snapshot)
            for name in ("TEMP", "TMP", "TMPDIR"):
                self.assertEqual(kwargs["env"][name], str(snapshot / "t"))

    def test_step_launcher_adds_explicit_toolchain_to_child_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot, toolchain = root / "s", root / "bin"
            snapshot.mkdir()
            toolchain.mkdir()
            with patch("scripts.windows_step_validation.prepare_snapshot", return_value=(snapshot, "abc")), \
                 patch("scripts.windows_step_validation.subprocess.run") as child, \
                 patch.dict(os.environ, {"PATH": "original", "GUBID_TOOLCHAIN_BIN": str(root / "bad")}):
                child.return_value.returncode = 0
                self.assertEqual(step_main(["--step-script", "validate.ps1",
                                            "--toolchain-bin", str(toolchain)]), 0)
            self.assertEqual(child.call_args.kwargs["env"]["PATH"], str(toolchain) + os.pathsep + "original")

    def test_step_launcher_rejects_missing_toolchain_before_snapshot(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch("scripts.windows_step_validation.prepare_snapshot") as prepare, \
             patch.dict(os.environ, {"GUBID_TOOLCHAIN_BIN": str(Path(directory) / "missing")}), \
             redirect_stderr(io.StringIO()) as output:
            self.assertEqual(step_main(["--step-script", "validate.ps1"]), 2)
            prepare.assert_not_called()
            self.assertIn("GUBID_TOOLCHAIN_BIN", output.getvalue())
            self.assertIn(str(Path(directory) / "missing"), output.getvalue())

    def test_step_launcher_identifies_missing_explicit_toolchain(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch("scripts.windows_step_validation.prepare_snapshot") as prepare, \
             redirect_stderr(io.StringIO()) as output:
            missing = str(Path(directory) / "missing")
            self.assertEqual(step_main(["--step-script", "validate.ps1", "--toolchain-bin", missing]), 2)
            prepare.assert_not_called()
            self.assertIn("--toolchain-bin", output.getvalue())
            self.assertIn(missing, output.getvalue())

    def test_step_launcher_accepts_toolchain_from_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot = root / "s"
            snapshot.mkdir()
            with patch("scripts.windows_step_validation.prepare_snapshot", return_value=(snapshot, "abc")), \
                 patch("scripts.windows_step_validation.subprocess.run") as child, \
                 patch.dict(os.environ, {"PATH": "original", "GUBID_TOOLCHAIN_BIN": str(root)}):
                child.return_value.returncode = 0
                self.assertEqual(step_main(["--step-script", "validate.ps1"]), 0)
            self.assertEqual(child.call_args.kwargs["env"]["PATH"], str(root) + os.pathsep + "original")

    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_step_snapshot_pins_launcher_commit_and_excludes_later_edits(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.run(["git", "-C", str(root), *args], check=True,
                                      capture_output=True, text=True).stdout.strip()

            git("init")
            git("config", "core.autocrlf", "true")
            git("config", "commit.gpgsign", "false")
            launcher = root / "Windows-Validation" / "step-one" / "validate.ps1"
            launcher.parent.mkdir(parents=True)
            launcher.write_bytes(b"first\nsecond\n")
            for folder in ("bootstrap", "gubid", "scripts", "tests", "knowledge", "Human-AI"):
                (root / folder).mkdir()
            for path in ("bootstrap/sources.txt", "scripts/windows_validation.py", "tests/test_sample.py",
                         "Human-AI/needed.md", "Human-AI/AuthoringGuide.md", "pyproject.toml"):
                (root / path).write_text("required", encoding="utf-8")
            (root / "knowledge/language-graph.json").write_text(json.dumps({
                "nodes": [{"source": "Human-AI/needed.md#section"},
                          {"source": "gubid/tracked.txt"}]}), encoding="utf-8")
            for path in ("AGENTS.md", "gubid/AGENTS.md", "unrelated.txt"):
                (root / path).write_text("excluded", encoding="utf-8")
            tracked = root / "gubid" / "tracked.txt"
            tracked.write_text("original", encoding="utf-8")
            git("add", ".")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "step")
            expected = git("rev-parse", "HEAD")
            tracked.write_text("later", encoding="utf-8")
            git("add", "gubid/tracked.txt")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "later")
            launcher.write_bytes(b"first\r\nsecond\r\n")
            snapshot, revision = prepare_snapshot(root, launcher)
            self.assertEqual(revision, expected)
            self.assertEqual((snapshot / "gubid/tracked.txt").read_text(encoding="utf-8"), "original")
            for path in ("scripts/windows_validation.py", "tests/test_sample.py",
                         "Human-AI/needed.md", "Human-AI/AuthoringGuide.md", "pyproject.toml"):
                self.assertEqual((snapshot / path).read_text(encoding="utf-8"), "required")
            for path in ("AGENTS.md", "gubid/AGENTS.md", "unrelated.txt"):
                self.assertFalse((snapshot / path).exists())
            self.assertEqual(json.loads((snapshot.parent / "step.json").read_text())["revision"], expected)
            launcher.write_bytes(b"modified\n")
            with self.assertRaisesRegex(ValueError, "differs"):
                prepare_snapshot(root, launcher)
            with self.assertRaisesRegex(ValueError, "inside"):
                prepare_snapshot(root, root.parent / "outside" / "validate.ps1")
            (root / "knowledge/language-graph.json").write_text(
                json.dumps({"nodes": [{"source": "AGENTS.md"}]}), encoding="utf-8")
            git("add", "knowledge/language-graph.json", "Windows-Validation/step-one/validate.ps1")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "bad source")
            with self.assertRaisesRegex(ValueError, "Invalid knowledge graph source"):
                prepare_snapshot(root, launcher)

    def test_missing_tools_write_a_failed_report(self):
        with tempfile.TemporaryDirectory(prefix=".validation-test-", dir=ROOT) as directory:
            output = Path(directory) / "missing"
            with patch("scripts.windows_validation.shutil.which", return_value=None):
                result = run(output, allow_non_windows=True)
            self.assertEqual(result["status"], "failed")
            self.assertIsNone(result["tests"])
            self.assertFalse(json.loads((output / "report.json").read_text())["tools_available"]["compiler"])
            self.assertIn("compiler", (output / "test-output.txt").read_text())

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_cli_writes_report_without_overwriting(self):
        with tempfile.TemporaryDirectory(prefix=".validation-test-", dir=ROOT) as directory:
            output = Path(directory) / "report"
            command = [sys.executable, str(ROOT / "scripts/windows_validation.py"),
                       "--allow-non-windows", "--pattern", "test_helper.py", "--output", str(output)]
            subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)
            report = json.loads((output / "report.json").read_text())
            self.assertEqual(report["status"], "passed")
            self.assertGreater(report["tests"]["run"], 0)
            self.assertEqual(report["tests"]["errors"], 0)
            original = (output / "report.json").read_bytes()
            second = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual((output / "report.json").read_bytes(), original)

    def test_parallel_runner_matches_serial_counts(self):
        with tempfile.TemporaryDirectory(prefix=".validation-test-", dir=ROOT) as directory:
            directory = Path(directory)
            (directory / "test_parallel_sample.py").write_text(
                "import os, unittest\n"
                "class Shared(unittest.TestCase):\n"
                "    @classmethod\n"
                "    def setUpClass(cls): cls.value = 1\n"
                "    def test_pass(self): self.assertEqual(self.value, 1)\n"
                "    def test_fail(self): self.assertEqual(self.value, 2)\n"
                "    def test_skip(self): self.skipTest('not here')\n"
                "class Broken(unittest.TestCase):\n"
                "    @classmethod\n"
                "    def setUpClass(cls): raise RuntimeError('fixture')\n"
                "    def test_never(self): pass\n"
                "    def test_never_either(self): pass\n"
                "class Crash(unittest.TestCase):\n"
                "    def test_dies(self): os._exit(3)\n", encoding="utf-8")
            sys.path.insert(0, str(directory))
            try:
                suite = unittest.defaultTestLoader.loadTestsFromName("test_parallel_sample")
                log = io.StringIO()
                result = run_suite(suite, 3, log, directory / "work", [str(ROOT), str(directory)])
            finally:
                sys.path.remove(str(directory))
                sys.modules.pop("test_parallel_sample", None)
            self.assertFalse(result["successful"])
            self.assertEqual((result["run"], result["failures"], result["errors"], result["skipped"]),
                             (4, 1, 2, 1), log.getvalue())
            self.assertIn("exit code 3", log.getvalue())
            self.assertEqual(result["skips"][0]["reason"], "not here")

    def test_shards_run_every_test_once_and_balance_durations(self):
        tests = [unittest.FunctionTestCase(lambda: None, description=str(n)) for n in range(5)]
        for n, test in enumerate(tests):
            test.id = lambda n=n: f"test{n}"
        hints = {"tests": {"test0": 100, "test1": 60, "test2": 50}}
        parts = [list(shard(unittest.TestSuite(tests), k, 2, hints)) for k in (1, 2)]
        self.assertEqual([[test.id() for test in part] for part in parts],
                         [["test0", "test3", "test4"], ["test1", "test2"]])

    def test_affected_selection_follows_libraries_and_imports(self):
        sources = {"test_a": "", "test_b": "from test_a import X\n", "test_c": "", "test_new": ""}
        libraries = {"test_a": [9], "test_b": [], "test_c": [63]}
        self.assertEqual(affected_modules(["gubid/data/stdlib/int64-bits.json"],
                                          libraries, sources), ["test_c", "test_new"])
        self.assertEqual(affected_modules(["tests/test_a.py", "Human-AI/Progress.md"],
                                          libraries, sources), ["test_a", "test_b"])
        self.assertIsNone(affected_modules(["gubid/compiler.py"], libraries, sources))

    def test_external_output_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "inside the repository"):
            run(ROOT.parent, allow_non_windows=True)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_temporary_files_and_child_processes_stay_inside_work_directory(self):
        with tempfile.TemporaryDirectory(prefix=".validation-test-", dir=ROOT) as directory:
            output = Path(directory) / "report"
            work = output / "work"
            tempfile.gettempdir()
            previous_tempdir = tempfile.tempdir
            previous_environment = {name: os.environ.get(name) for name in ("TMPDIR", "TEMP", "TMP")}

            def probe():
                self.assertEqual(Path(tempfile.gettempdir()), work)
                with tempfile.TemporaryDirectory() as temporary:
                    self.assertEqual(Path(temporary).parent, work)
                code = ("import json, os, tempfile; "
                        "print(json.dumps([tempfile.gettempdir(), os.environ['TMPDIR'], "
                        "os.environ['TEMP'], os.environ['TMP']]))")
                child = subprocess.run([sys.executable, "-c", code], capture_output=True,
                                       text=True, check=True)
                self.assertEqual([Path(value) for value in json.loads(child.stdout)], [work] * 4)

            suite = unittest.TestSuite([unittest.FunctionTestCase(probe)])
            with patch("scripts.windows_validation.unittest.defaultTestLoader.discover", return_value=suite):
                result = run(output, allow_non_windows=True)
            self.assertEqual(result["status"], "passed", (output / "test-output.txt").read_text())
            self.assertEqual(tempfile.tempdir, previous_tempdir)
            self.assertEqual({name: os.environ.get(name) for name in previous_environment},
                             previous_environment)


if __name__ == "__main__":
    unittest.main()
