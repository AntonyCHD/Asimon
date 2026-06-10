from __future__ import annotations

import unittest

from asimon.dispatcher.config import WorkerConfig
from asimon.dispatcher.workers.adapters.codex import CodexDriver


class CodexDriverTests(unittest.TestCase):
    def test_execute_uses_guarded_sandbox_defaults(self) -> None:
        driver = CodexDriver()
        worker = WorkerConfig(
            name="codex",
            type="codex",
            task_types=["bootstrap"],
            max_running=1,
            priority=1,
            env={
                "CODEX_MODEL": "gpt-5",
                "CODEX_BASE_URL": "https://example.test/v1",
                "OPENAI_API_KEY": "token",
            },
        )

        result = driver.build_execute(worker, "prompt", None)

        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", result.argv)
        self.assertIn('approval_policy="on-request"', result.argv)
        self.assertIn('sandbox_mode="workspace-write"', result.argv)

    def test_execute_allows_explicit_sandbox_policy_override(self) -> None:
        driver = CodexDriver()
        worker = WorkerConfig(
            name="codex",
            type="codex",
            task_types=["bootstrap"],
            max_running=1,
            priority=1,
            env={
                "CODEX_MODEL": "gpt-5",
                "CODEX_BASE_URL": "https://example.test/v1",
                "OPENAI_API_KEY": "token",
                "CODEX_APPROVAL_POLICY": "never",
                "CODEX_SANDBOX_MODE": "read-only",
            },
        )

        result = driver.build_execute(worker, "prompt", None)

        self.assertIn('approval_policy="never"', result.argv)
        self.assertIn('sandbox_mode="read-only"', result.argv)


if __name__ == "__main__":
    unittest.main()
