from __future__ import annotations

import os
import unittest

from asimon.dispatcher.config import expand_env_placeholders


class DispatchConfigTests(unittest.TestCase):
    def test_expands_environment_placeholders(self) -> None:
        previous = os.environ.get("ASIMON_TEST_ANTHROPIC_TOKEN")
        os.environ["ASIMON_TEST_ANTHROPIC_TOKEN"] = "test-token"
        try:
            value = expand_env_placeholders(
                {"env": {"ANTHROPIC_AUTH_TOKEN": "${ASIMON_TEST_ANTHROPIC_TOKEN}"}}
            )

            self.assertEqual(value["env"]["ANTHROPIC_AUTH_TOKEN"], "test-token")
        finally:
            if previous is None:
                os.environ.pop("ASIMON_TEST_ANTHROPIC_TOKEN", None)
            else:
                os.environ["ASIMON_TEST_ANTHROPIC_TOKEN"] = previous

    def test_fails_when_environment_placeholder_missing(self) -> None:
        os.environ.pop("ASIMON_TEST_MISSING_TOKEN", None)
        with self.assertRaisesRegex(ValueError, "ASIMON_TEST_MISSING_TOKEN"):
            expand_env_placeholders("${ASIMON_TEST_MISSING_TOKEN}")


if __name__ == "__main__":
    unittest.main()
