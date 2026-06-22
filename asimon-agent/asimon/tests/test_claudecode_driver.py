from __future__ import annotations

import json
import unittest

from asimon.dispatcher.config import WorkerConfig
from asimon.dispatcher.workers.adapters.claudecode import ClaudeCodeDriver


class ClaudeCodeDriverTests(unittest.TestCase):
    def test_execute_uses_stream_json_output_and_guarded_permissions(self) -> None:
        driver = ClaudeCodeDriver()
        worker = WorkerConfig(
            name="claude",
            type="claudecode",
            task_types=["bootstrap"],
            max_running=1,
            priority=1,
            env={
                "ANTHROPIC_MODEL": "deepseek-v4-pro",
                "ANTHROPIC_BASE_URL": "https://example.test",
                "ANTHROPIC_AUTH_TOKEN": "token",
            },
        )

        result = driver.build_execute(worker, "prompt", "session-1")

        self.assertIn("--output-format", result.argv)
        self.assertIn("stream-json", result.argv)
        self.assertIn("--verbose", result.argv)
        self.assertNotIn("--dangerously-skip-permissions", result.argv)
        self.assertIn("--permission-mode", result.argv)
        self.assertIn("auto", result.argv)
        self.assertIn("--tools", result.argv)
        self.assertIn("Bash,Read,Grep,Glob", result.argv)
        self.assertIn("--allowedTools", result.argv)
        self.assertIn("Bash(curl *)", result.argv)
        self.assertIn("Read", result.argv)

    def test_execute_allows_explicit_permission_policy_override(self) -> None:
        driver = ClaudeCodeDriver()
        worker = WorkerConfig(
            name="claude",
            type="claudecode",
            task_types=["bootstrap"],
            max_running=1,
            priority=1,
            env={
                "ANTHROPIC_MODEL": "deepseek-v4-pro",
                "ANTHROPIC_BASE_URL": "https://example.test",
                "ANTHROPIC_AUTH_TOKEN": "token",
                "CLAUDE_PERMISSION_MODE": "plan",
                "CLAUDE_TOOLS": "Read,Grep",
                "CLAUDE_ALLOWED_TOOLS": "Read,Grep",
            },
        )

        result = driver.build_execute(worker, "prompt", "session-1")

        self.assertIn("plan", result.argv)
        self.assertIn("Read,Grep", result.argv)
        self.assertIn("--allowedTools", result.argv)
        self.assertIn("Grep", result.argv)

    def test_extracts_response_text_and_tool_events_from_stream_json(self) -> None:
        stdout = "\n".join(
            [
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "content": [
                                {
                                    "type": "tool_use",
                                    "id": "toolu_1",
                                    "name": "Bash",
                                    "input": {"command": "curl -i http://target/token"},
                                }
                            ]
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "result",
                        "result": '{"accepted": true, "data": {"description": "flag{ok}"}}',
                    }
                ),
            ]
        )
        driver = ClaudeCodeDriver()

        self.assertEqual(
            driver.extract_response_text(stdout, ""),
            '{"accepted": true, "data": {"description": "flag{ok}"}}',
        )
        self.assertEqual(
            driver.extract_tool_events(stdout, ""),
            [
                {
                    "tool_name": "Bash",
                    "tool_id": "toolu_1",
                    "input": {"command": "curl -i http://target/token"},
                }
            ],
        )


if __name__ == "__main__":
    unittest.main()
