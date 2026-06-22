from __future__ import annotations

import unittest

from click.testing import CliRunner

from asimon.cli import main


class CliSmokeTests(unittest.TestCase):
    def test_formal_cli_exposes_server_and_dispatcher_only(self) -> None:
        runner = CliRunner()

        result = runner.invoke(main, ["--help"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("serve", result.output)
        self.assertIn("dispatch", result.output)
        for command in ("ctf" + "-smoke", "ctf" + "-scenarios", "ctf" + "-target"):
            self.assertNotIn(command, result.output)

    def test_early_runner_commands_are_not_formal_delivery_api(self) -> None:
        runner = CliRunner()

        result = runner.invoke(main, ["ctf" + "-smoke"])

        self.assertNotEqual(result.exit_code, 0, result.output)
        self.assertIn("No such command", result.output)


if __name__ == "__main__":
    unittest.main()
