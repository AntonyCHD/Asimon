from __future__ import annotations

import json
from typing import Any

from asimon.dispatcher.config import WorkerConfig
from asimon.dispatcher.workers.adapters._curl import build_verbose_curl_healthcheck, expand_env, render_curl_command
from asimon.dispatcher.workers.base import DriverResult, SeedSessionDriver


ANTHROPIC_VERSION = "2023-06-01"
DEFAULT_PERMISSION_MODE = "auto"
DEFAULT_TOOLS = "Bash,Read,Grep,Glob"
DEFAULT_ALLOWED_TOOLS = (
    "Bash(curl *)",
    "Bash(python *)",
    "Bash(python3 *)",
    "Read",
    "Grep",
    "Glob",
)


class ClaudeCodeDriver(SeedSessionDriver):
    type_name = "claudecode"

    def build_healthcheck(self, worker: WorkerConfig) -> list[str]:
        env = worker.env
        return [
            "curl",
            "-sS",
            "--fail",
            "-o",
            "/dev/null",
            f"{env['ANTHROPIC_BASE_URL']}/v1/messages",
            "-H",
            f"Authorization: Bearer {env['ANTHROPIC_AUTH_TOKEN']}",
            "-H",
            f"anthropic-version: {ANTHROPIC_VERSION}",
            "-H",
            "content-type: application/json",
            "-d",
            (
                '{"model":"'
                + env["ANTHROPIC_MODEL"]
                + '","max_tokens":10,"messages":[{"role":"user","content":"ping"}]}'
            ),
        ]

    def build_startup_healthcheck(self, worker: WorkerConfig) -> list[str]:
        env = worker.env
        return build_verbose_curl_healthcheck(
            f"{env['ANTHROPIC_BASE_URL']}/v1/messages",
            headers=[
                "-H",
                f"Authorization: Bearer {env['ANTHROPIC_AUTH_TOKEN']}",
                "-H",
                f"anthropic-version: {ANTHROPIC_VERSION}",
                "-H",
                "content-type: application/json",
            ],
            payload=(
                '{"model":"'
                + env["ANTHROPIC_MODEL"]
                + '","max_tokens":10,"messages":[{"role":"user","content":"ping"}]}'
            ),
        )

    def describe_startup_healthcheck(self, worker: WorkerConfig) -> str:
        env = worker.env
        return render_curl_command(
            f"{env['ANTHROPIC_BASE_URL']}/v1/messages",
            headers=[
                "-H",
                expand_env("Authorization: Bearer $ANTHROPIC_AUTH_TOKEN"),
                "-H",
                f"anthropic-version: {ANTHROPIC_VERSION}",
                "-H",
                "content-type: application/json",
            ],
            payload=(
                '{"model":"'
                + env["ANTHROPIC_MODEL"]
                + '","max_tokens":10,"messages":[{"role":"user","content":"ping"}]}'
            ),
        )

    def build_execute(self, worker: WorkerConfig, prompt: str, session: str | None) -> DriverResult:
        assert session is not None
        return DriverResult(
            argv=[
                "claude",
                "--session-id",
                session,
                *_permission_args(worker),
                "--output-format",
                "stream-json",
                "--verbose",
                "-p",
                "--",
                prompt,
            ],
            session=session,
        )

    def build_conclude(self, worker: WorkerConfig, prompt: str, session: str) -> list[str]:
        return [
            "claude",
            "-r",
            session,
            *_permission_args(worker),
            "--output-format",
            "stream-json",
            "--verbose",
            "-p",
            "--",
            prompt,
        ]

    def extract_response_text(self, stdout: str, stderr: str) -> str:
        result_text = ""
        assistant_text: list[str] = []
        for event in _iter_jsonl(stdout):
            if event.get("type") == "result" and isinstance(event.get("result"), str):
                result_text = event["result"]
            message = event.get("message")
            if not isinstance(message, dict):
                continue
            for block in message.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                    assistant_text.append(block["text"])
        return result_text or "\n".join(assistant_text) or stdout

    def extract_tool_events(self, stdout: str, stderr: str) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        for event in _iter_jsonl(stdout):
            message = event.get("message")
            if not isinstance(message, dict):
                continue
            for block in message.get("content") or []:
                if not isinstance(block, dict) or block.get("type") != "tool_use":
                    continue
                name = block.get("name")
                if not isinstance(name, str) or not name.strip():
                    continue
                events.append(
                    {
                        "tool_name": name.strip(),
                        "tool_id": str(block.get("id") or ""),
                        "input": block.get("input") if isinstance(block.get("input"), dict) else {},
                    }
                )
        return events


def _iter_jsonl(text: str):
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            yield payload


def _permission_args(worker: WorkerConfig) -> list[str]:
    env = worker.env
    args = [
        "--permission-mode",
        env.get("CLAUDE_PERMISSION_MODE", DEFAULT_PERMISSION_MODE),
        "--tools",
        env.get("CLAUDE_TOOLS", DEFAULT_TOOLS),
    ]
    allowed_tools = _split_csv(env.get("CLAUDE_ALLOWED_TOOLS")) or list(DEFAULT_ALLOWED_TOOLS)
    if allowed_tools:
        args.append("--allowedTools")
        args.extend(allowed_tools)
    return args


def _split_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]
