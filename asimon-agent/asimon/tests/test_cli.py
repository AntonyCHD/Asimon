from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from click.testing import CliRunner

from asimon.cli import main


class CliSmokeTests(unittest.TestCase):
    def test_ctf_smoke_command_prints_flag_and_writes_markdown(self) -> None:
        runner = CliRunner()
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "cli-smoke.db"
            writeup_path = Path(tmp) / "writeup.md"

            result = runner.invoke(
                main,
                [
                    "ctf-smoke",
                    "--db-path",
                    str(db_path),
                    "--writeup-path",
                    str(writeup_path),
                ],
            )

            self.assertEqual(result.exit_code, 0, result.output)
            self.assertIn("scenario=legacy", result.output)
            self.assertIn("project=proj_001", result.output)
            self.assertIn("challenge=cr001", result.output)
            self.assertIn("flag=flag{local_smoke_ok}", result.output)
            self.assertTrue(writeup_path.exists())
            self.assertIn("## cr001 解题 Writeup", writeup_path.read_text(encoding="utf-8"))

    def test_ctf_scenarios_command_runs_builtin_set(self) -> None:
        runner = CliRunner()

        result = runner.invoke(main, ["ctf-scenarios", "--summary"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("scenario=direct", result.output)
        self.assertIn("flag=flag{direct_flag_ok}", result.output)
        self.assertIn("scenario=robots", result.output)
        self.assertIn("visited=/,/robots.txt,/admin/flag", result.output)
        self.assertIn("scenario=source_hint", result.output)
        self.assertIn("visited=/,/source.txt,/debug/flag", result.output)

    def test_ctf_target_command_is_exposed(self) -> None:
        runner = CliRunner()

        result = runner.invoke(main, ["ctf-target", "--help"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Serve one built-in local Web CTF target", result.output)
        self.assertIn("--scenario", result.output)


if __name__ == "__main__":
    unittest.main()
