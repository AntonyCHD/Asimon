from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def generate_challenge_writeup(
    challenge: Mapping[str, Any],
    tool_calls: Sequence[Mapping[str, Any]],
    flag_results: Sequence[Mapping[str, Any]],
) -> str:
    """Generate a compact, reproducible Markdown writeup for one challenge run."""

    accepted_flags = [item for item in flag_results if item.get("accepted")]
    rejected_count = len(flag_results) - len(accepted_flags)
    lines = [
        f"## {challenge['id']} 解题 Writeup",
        "",
        "### 1. Challenge 概况",
        "",
        f"- 项目：`{challenge['project_id']}`",
        f"- 目标：`{challenge['target_url']}`",
        f"- 状态：`{challenge['status']}`",
        f"- 授权范围：{_format_list(challenge.get('allowed_hosts', []))}",
        f"- Flag 规则：`{challenge['flag_pattern']}`",
        f"- 目标描述：{challenge['goal']}",
        "",
        "### 2. Agent / 工具调用轨迹",
        "",
    ]

    if tool_calls:
        for index, call in enumerate(tool_calls, start=1):
            lines.extend(
                [
                    f"{index}. `{call['phase']}` / `{call['tool_name']}` -> `{call['target']}`",
                    f"   - 授权：`{str(call['allowed']).lower()}`",
                    f"   - 状态：`{call['status']}`",
                    f"   - 摘要：{call['summary']}",
                ],
            )
    else:
        lines.append("- 暂无工具调用记录。")

    lines.extend(["", "### 3. Flag 验证", ""])
    if flag_results:
        for index, result in enumerate(flag_results, start=1):
            lines.append(
                f"{index}. accepted=`{str(result['accepted']).lower()}` source=`{result.get('source') or 'unknown'}`",
            )
            if result.get("flag"):
                lines.append(f"   - flag：`{result['flag']}`")
            if result.get("evidence_excerpt"):
                lines.append(f"   - 证据：`{result['evidence_excerpt']}`")
    else:
        lines.append("- 暂无 flag 验证记录。")

    lines.extend(
        [
            "",
            "### 4. 复现步骤",
            "",
            *_reproduce_steps(tool_calls),
            "",
            "### 5. 结论",
            "",
        ],
    )
    if accepted_flags:
        lines.append(f"- 成功获取 flag：`{accepted_flags[0]['flag']}`")
    else:
        lines.append("- 尚未获取有效 flag。")
    if rejected_count:
        lines.append(f"- 共有 {rejected_count} 次未命中 flag 的验证尝试。")
    return "\n".join(lines).rstrip() + "\n"


def _format_list(values: Sequence[str]) -> str:
    if not values:
        return "无"
    return "、".join(f"`{item}`" for item in values)


def _reproduce_steps(tool_calls: Sequence[Mapping[str, Any]]) -> list[str]:
    successful_calls = [call for call in tool_calls if call.get("allowed") and call.get("status") == "success"]
    if not successful_calls:
        return ["- 当前没有可复现的成功工具调用。"]
    return [
        f"{index}. 使用 `{call['tool_name']}` 访问 `{call['target']}`，确认：{call['summary']}"
        for index, call in enumerate(successful_calls, start=1)
    ]
