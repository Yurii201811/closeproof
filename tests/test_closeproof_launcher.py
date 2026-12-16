from __future__ import annotations

import argparse
import json
import os
import socket
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from scripts.run_closeproof_guarded import (
    LaunchError,
    _canonical_output_path,
    _exclusive_launch_locks,
    _print_launch_summary,
    _require_supported_python,
    _reserve_loopback_port,
    _run,
)
from accounting_agent.cli import main as cli_main
from accounting_agent.closeproof.advisory import prepared_advisory_envelope, write_live_advisory
from accounting_agent.closeproof.case import (
    OUTPUT_OWNER_FILENAME,
    build_closeproof_demo,
)
from accounting_agent.closeproof.decisions import CloseProofDecisionStore, DecisionError
from accounting_agent.closeproof.server import CloseProofService


def _saved_review(output: Path) -> CloseProofService:
    case = build_closeproof_demo(output_dir=output)
    events = output / "decision-events.jsonl"
    CloseProofDecisionStore(case, events).record(
        action="request_evidence",
        rationale="Check the service period in this synthetic invoice.",
        snapshot_sha256=case["snapshot_sha256"],
        review_context_sha256=case["review_context_sha256"],
        finding_id=case["finding_id"],
    )
    return CloseProofService(case_path=output / "case.json", events_path=events)


def _saved_bytes(output: Path) -> dict[str, bytes]:
    return {file.name: file.read_bytes() for file in output.iterdir()}


class CloseProofLauncherTests(unittest.TestCase):
    def test_restarting_the_launcher_keeps_the_same_decision_and_workpaper(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "demo"
            service = _saved_review(output)
            original = service.workpaper()
            before = _saved_bytes(output)
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
            args = argparse.Namespace(
                output=str(output),
                port=port,
                web_root="plugins/closeproof/assets/web",
                build_source=False,
            )
            # Run the actual CLI and stop immediately before handing off to the server.
            with patch("scripts.run_closeproof_guarded.os.execv") as serve:
                _run(args)
                serve.assert_called_once()
            self.assertEqual(before, _saved_bytes(output))
            self.assertEqual(original, service.workpaper())

    def test_first_run_outside_checkout_uses_bundled_inputs_unless_overridden(self) -> None:
        with tempfile.TemporaryDirectory() as directory, chdir(directory):
            args = ["closeproof-demo", "--resume"]
            error = StringIO()
            with redirect_stderr(error):
                self.assertEqual(1, cli_main([*args, "--fixture", "missing-demo"]))
            self.assertIn("missing-demo", error.getvalue())
            output = Path(".local/closeproof-demo")
            self.assertFalse(output.exists())

            with redirect_stdout(StringIO()):
                self.assertEqual(0, cli_main(args))
            manifest = json.loads((output / "manifest.json").read_text())
            self.assertEqual(3, len(manifest["inputs"]))
            for source in manifest["inputs"].values():
                self.assertTrue(Path(source).is_file(), source)
            self.assertEqual(0, manifest["external_calls"])
            self.assertEqual(0, manifest["erp_writes"])

    def test_resume_creates_a_new_case_then_reopens_it_without_reading_fixtures(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "demo"
            args = ["closeproof-demo", "--output", str(output), "--resume"]
            log = StringIO()
            with redirect_stdout(log):
                self.assertEqual(0, cli_main(args))
                before = _saved_bytes(output)
                self.assertEqual(0, cli_main([*args, "--fixture", str(output / "unused")]))
            self.assertIn("synthetic golden case built", log.getvalue())
            self.assertIn("saved review resumed", log.getvalue())
            self.assertIn("Decision: pending", log.getvalue())
            self.assertEqual(before, _saved_bytes(output))

    def test_resume_preserves_a_stale_decision_and_changed_advisory_context(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            service = _saved_review(output)
            write_live_advisory(output / "case.json", prepared_advisory_envelope(service.case))
            before = _saved_bytes(output)
            log = StringIO()
            with redirect_stdout(log):
                self.assertEqual(0, cli_main(["closeproof-demo", "--output", directory, "--resume"]))
            self.assertIn("Decision: stale", log.getvalue())
            self.assertIn("Advisory: running", log.getvalue())
            self.assertEqual(before, _saved_bytes(output))
            with self.assertRaisesRegex(DecisionError, "stale"):
                service.workpaper()

    def test_resume_does_not_replace_incomplete_or_inconsistent_state(self) -> None:
        for item in ("missing_pdf", "wrong_pdf", "context", "provider", "decision", "head", "manifest"):
            with self.subTest(item=item), tempfile.TemporaryDirectory() as directory:
                output = Path(directory)
                service = _saved_review(output)
                invoice = output / "invoice_INV-4821.pdf"
                if item == "missing_pdf":
                    invoice.unlink()
                elif item == "wrong_pdf":
                    invoice.write_bytes(b"changed synthetic invoice")
                elif item == "context":
                    case = {**service.case, "review_context_sha256": "0" * 64}
                    (output / "case.json").write_text(json.dumps(case), encoding="utf-8")
                elif item == "provider":
                    service.case["advisory"]["provider"] = []
                    (output / "case.json").write_text(json.dumps(service.case), encoding="utf-8")
                elif item == "decision":
                    (output / "decision-events.jsonl").write_text("incomplete", encoding="utf-8")
                elif item == "head":
                    (output / "decision-events.jsonl.head.json").unlink()
                else:
                    (output / "manifest.json").unlink()
                before = _saved_bytes(output)
                error = StringIO()
                with redirect_stderr(error):
                    self.assertEqual(1, cli_main(["closeproof-demo", "--output", directory, "--resume"]))
                self.assertIn("new --output directory", error.getvalue())
                self.assertEqual(before, _saved_bytes(output))

    def test_direct_script_entrypoint_can_import_the_repository_package(self) -> None:
        with tempfile.TemporaryDirectory() as output, socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = listener.getsockname()[1]
            result = subprocess.run(
                [
                    sys.executable,
                    "scripts/run_closeproof_guarded.py",
                    "--output",
                    str(Path(output) / "demo"),
                    "--port",
                    str(port),
                    "--web-root",
                    "plugins/closeproof/assets/web",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

        self.assertEqual(1, result.returncode)
        self.assertIn("already in use", result.stderr)
        self.assertNotIn("ModuleNotFoundError", result.stderr)

    def test_launch_lock_rejects_a_second_process(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            lock = Path(output) / "demo.run.lock"
            child = """
import sys
from pathlib import Path
from scripts.run_closeproof_guarded import LaunchError, _exclusive_launch_locks

try:
    with _exclusive_launch_locks([Path(sys.argv[1])]):
        raise SystemExit(0)
except LaunchError:
    raise SystemExit(73)
"""
            with _exclusive_launch_locks([lock]):
                result = subprocess.run(
                    [sys.executable, "-c", child, str(lock)],
                    check=False,
                )

            self.assertEqual(73, result.returncode)
            self.assertEqual(0o600, stat.S_IMODE(lock.stat().st_mode))

    def test_launch_lock_rejects_symlink_without_touching_target(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            sentinel = Path(output) / "sentinel"
            sentinel.write_text("do not touch", encoding="utf-8")
            sentinel.chmod(0o644)
            lock = Path(output) / "demo.run.lock"
            lock.symlink_to(sentinel)

            with self.assertRaisesRegex(LaunchError, "regular file"):
                with _exclusive_launch_locks([lock]):
                    self.fail("a symlinked lock must not be opened")

            self.assertEqual("do not touch", sentinel.read_text(encoding="utf-8"))
            self.assertEqual(0o644, stat.S_IMODE(sentinel.stat().st_mode))

    def test_launch_lock_rejects_hardlink_without_touching_target(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            sentinel = Path(output) / "sentinel"
            sentinel.write_text("do not touch", encoding="utf-8")
            sentinel.chmod(0o644)
            lock = Path(output) / "demo.run.lock"
            os.link(sentinel, lock)

            with self.assertRaisesRegex(LaunchError, "regular file"):
                with _exclusive_launch_locks([lock]):
                    self.fail("a multiply linked lock must not be opened")

            self.assertEqual("do not touch", sentinel.read_text(encoding="utf-8"))
            self.assertEqual(0o644, stat.S_IMODE(sentinel.stat().st_mode))

    def test_port_check_rejects_an_existing_listener(self) -> None:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = listener.getsockname()[1]

            with self.assertRaisesRegex(LaunchError, "already in use"):
                with _reserve_loopback_port(port):
                    self.fail("an occupied port must not be reserved")

    def test_output_aliases_share_one_canonical_lock_target(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            real_output = Path(output) / "real-output"
            real_output.mkdir()
            alias_output = Path(output) / "alias-output"
            alias_output.symlink_to(real_output, target_is_directory=True)

            self.assertEqual(
                _canonical_output_path(str(real_output)),
                _canonical_output_path(str(alias_output)),
            )

    def test_nonempty_unowned_output_is_rejected_without_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            output_path = Path(output) / "unrelated"
            output_path.mkdir()
            names = (
                "case.json",
                "manifest.json",
                "invoice_INV-4821.pdf",
                "decision-events.jsonl",
                "decision-events.jsonl.head.json",
            )
            for name in names:
                (output_path / name).write_text(f"sentinel:{name}", encoding="utf-8")

            with self.assertRaisesRegex(LaunchError, "owned BalanceDocket"):
                _canonical_output_path(str(output_path))

            for name in names:
                self.assertEqual(
                    f"sentinel:{name}",
                    (output_path / name).read_text(encoding="utf-8"),
                )

    def test_managed_output_rejects_symlinked_children(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            output_path = Path(output) / "demo"
            build_closeproof_demo(output_dir=output_path)
            sentinel = Path(output) / "sentinel.json"
            sentinel.write_text("do not overwrite", encoding="utf-8")
            case_path = output_path / "case.json"
            case_path.unlink()
            case_path.symlink_to(sentinel)

            with self.assertRaisesRegex(LaunchError, "regular file"):
                _canonical_output_path(str(output_path))

            self.assertEqual("do not overwrite", sentinel.read_text(encoding="utf-8"))

    def test_managed_output_rejects_hardlinked_children(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            output_path = Path(output) / "demo"
            build_closeproof_demo(output_dir=output_path)
            sentinel = Path(output) / "sentinel.lock"
            sentinel.write_text("do not touch", encoding="utf-8")
            sentinel.chmod(0o644)
            managed_lock = output_path / "decision-events.jsonl.lock"
            managed_lock.unlink()
            os.link(sentinel, managed_lock)

            with self.assertRaisesRegex(LaunchError, "regular file"):
                _canonical_output_path(str(output_path))

            self.assertEqual("do not touch", sentinel.read_text(encoding="utf-8"))
            self.assertEqual(0o644, stat.S_IMODE(sentinel.stat().st_mode))

    def test_owner_marker_does_not_authorize_unrelated_case_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            output_path = Path(output) / "demo"
            build_closeproof_demo(output_dir=output_path)
            case_path = output_path / "case.json"
            case_path.write_text('{"sentinel":"do not overwrite"}\n', encoding="utf-8")

            with self.assertRaisesRegex(LaunchError, "owned BalanceDocket"):
                _canonical_output_path(str(output_path))

            self.assertEqual(
                '{"sentinel":"do not overwrite"}\n',
                case_path.read_text(encoding="utf-8"),
            )

    def test_demo_output_directory_is_private_even_with_permissive_umask(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            output_path = Path(output) / "demo"
            previous_umask = os.umask(0)
            try:
                build_closeproof_demo(output_dir=output_path)
            finally:
                os.umask(previous_umask)

            self.assertEqual(0o700, stat.S_IMODE(output_path.stat().st_mode))

    def test_legacy_managed_output_is_adopted_and_marked(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            output_path = Path(output) / "demo"
            build_closeproof_demo(output_dir=output_path)
            (output_path / OUTPUT_OWNER_FILENAME).unlink()

            _canonical_output_path(str(output_path))
            build_closeproof_demo(output_dir=output_path)

            self.assertTrue((output_path / OUTPUT_OWNER_FILENAME).is_file())

    def test_python_version_is_rejected_before_launch_work(self) -> None:
        with self.assertRaisesRegex(LaunchError, "Python 3.11 or newer"):
            _require_supported_python((3, 10, 14))
        _require_supported_python((3, 11, 0))

    def test_launch_summary_reports_resolved_state_and_advisory_paths(self) -> None:
        output = Path("/tmp/closeproof-demo-4187")

        with patch("builtins.print") as print_mock:
            _print_launch_summary(output=output, port=4187, build_source=False)

        print_mock.assert_any_call(
            "BalanceDocket is starting at http://127.0.0.1:4187",
            flush=True,
        )
        print_mock.assert_any_call(
            "BalanceDocket state directory: /tmp/closeproof-demo-4187",
            flush=True,
        )
        print_mock.assert_any_call(
            "BalanceDocket advisory case: /tmp/closeproof-demo-4187/case.json",
            flush=True,
        )

    def test_source_build_failure_preserves_existing_decision_state(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            output_path = Path(output) / "demo"
            build_closeproof_demo(output_dir=output_path)
            events = output_path / "decision-events.jsonl"
            events.write_text("sentinel decision event\n", encoding="utf-8")
            args = argparse.Namespace(
                output=str(output_path),
                port=4198,
                web_root=str(Path(output) / "dist"),
                build_source=True,
            )

            with (
                patch(
                    "scripts.run_closeproof_guarded.shutil.which",
                    return_value="/fake/npm",
                ),
                patch(
                    "scripts.run_closeproof_guarded.subprocess.run",
                    side_effect=subprocess.CalledProcessError(1, ["npm", "ci"]),
                ),
                self.assertRaises(subprocess.CalledProcessError),
            ):
                _run(args)

            self.assertEqual(
                "sentinel decision event\n",
                events.read_text(encoding="utf-8"),
            )


if __name__ == "__main__":
    unittest.main()
