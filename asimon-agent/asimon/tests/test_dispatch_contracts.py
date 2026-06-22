from __future__ import annotations

import unittest

from asimon.dispatcher.contracts import validate_bootstrap_execute_payload, validate_reason_payload
from asimon.dispatcher.config import validate_prompt_resources
from asimon.dispatcher.tasks.common import format_challenge_context
from asimon.server.models import ChallengeBudgetModel, ChallengeRun


WRITEUP = """## Writeup

### 题目信息
目标为测试 Web CTF。

### 关键利用步骤
通过授权范围内接口读取 flag{ok}。

### Flag
flag{ok}

### 复现步骤
重新访问目标接口即可复现。

### 修复建议
校验对象权限。
"""


class BootstrapContractTests(unittest.TestCase):
    def test_default_prompts_include_required_challenge_context(self) -> None:
        validate_prompt_resources("default")

    def test_challenge_context_preserves_task_category_metadata(self) -> None:
        context = format_challenge_context(
            ChallengeRun(
                id="cr001",
                project_id="p001",
                target_url="http://127.0.0.1:8080/",
                challenge_type="Crypto CTF",
                goal="Recover the flag from the provided ciphertext.",
                flag_pattern=r"flag\{[^}\s]{1,256}\}",
                allowed_hosts=["127.0.0.1:8080"],
                budget=ChallengeBudgetModel(max_rounds=4, max_tool_calls=12, max_seconds=90),
                status="active",
                created_at="2026-06-10T00:00:00Z",
            )
        )

        self.assertIn('"available": true', context)
        self.assertIn('"challenge_type": "Crypto CTF"', context)
        self.assertIn('"allowed_hosts"', context)
        self.assertIn('"max_tool_calls": 12', context)

    def test_bootstrap_accepts_fact_only_progress(self) -> None:
        kind, data = validate_bootstrap_execute_payload(
            {
                "accepted": True,
                "data": {
                    "fact": {
                        "description": "Confirmed the target is reachable and exposes a login form.",
                    },
                },
            }
        )

        self.assertEqual(kind, "fact")
        self.assertEqual(
            data,
            {
                "fact_description": "Confirmed the target is reachable and exposes a login form.",
                "ooda_phase": "reflect",
                "ooda_cycle": None,
            },
        )

    def test_bootstrap_accepts_structured_ooda_fact(self) -> None:
        kind, data = validate_bootstrap_execute_payload(
            {
                "accepted": True,
                "data": {
                    "fact": {
                        "description": "Observed login endpoint and confirmed default credential rejection.",
                        "ooda": {
                            "cycle": 1,
                            "phase": "reflect",
                            "observe": "GET /login returned a form.",
                            "act": "Submitted default credentials.",
                            "reflect": "Credentials are not default.",
                        },
                    },
                },
            }
        )

        self.assertEqual(kind, "fact")
        self.assertEqual(data["ooda_phase"], "reflect")
        self.assertEqual(data["ooda_cycle"], 1)

    def test_bootstrap_accepts_fact_and_complete(self) -> None:
        kind, data = validate_bootstrap_execute_payload(
            {
                "accepted": True,
                "data": {
                    "fact": {"description": "Captured flag{ok} from /flag."},
                    "complete": {"description": WRITEUP},
                },
            }
        )

        self.assertEqual(kind, "complete")
        self.assertEqual(
            data,
            {
                "fact_description": "Captured flag{ok} from /flag.",
                "complete_description": WRITEUP.strip(),
                "ooda_phase": "reflect",
                "ooda_cycle": None,
                "complete_ooda_phase": "reflect",
                "complete_ooda_cycle": None,
            },
        )

    def test_bootstrap_rejects_complete_without_writeup(self) -> None:
        with self.assertRaises(ValueError):
            validate_bootstrap_execute_payload(
                {
                    "accepted": True,
                    "data": {
                        "fact": {"description": "Captured flag{ok} from /flag."},
                        "complete": {"description": "The requested flag was captured."},
                    },
                }
            )

    def test_reason_complete_requires_writeup(self) -> None:
        kind, data = validate_reason_payload(
            {
                "accepted": True,
                "data": {
                    "complete": {
                        "from": ["f001"],
                        "description": WRITEUP,
                    },
                },
            },
            open_intents_empty=False,
            max_intents=3,
        )

        self.assertEqual(kind, "complete")
        self.assertEqual(data["description"], WRITEUP.strip())
        self.assertEqual(data["ooda_phase"], "reflect")

    def test_reason_intents_accept_structured_ooda_decision(self) -> None:
        kind, data = validate_reason_payload(
            {
                "accepted": True,
                "data": {
                    "intents": [
                        {
                            "from": ["f001"],
                            "description": "Test IDOR access on adjacent job identifiers.",
                            "ooda": {
                                "cycle": 2,
                                "phase": "decide",
                                "orient": "Authenticated endpoint accepts numeric job ids.",
                                "decide": "Try low-cost adjacent id access.",
                            },
                        }
                    ]
                },
            },
            open_intents_empty=True,
            max_intents=3,
        )

        self.assertEqual(kind, "intents")
        self.assertEqual(data[0]["ooda_phase"], "decide")
        self.assertEqual(data[0]["ooda_cycle"], 2)

    def test_reason_accepts_empty_noop_payload_when_intents_are_open(self) -> None:
        kind, data = validate_reason_payload(
            {},
            open_intents_empty=False,
            max_intents=3,
        )

        self.assertEqual(kind, "noop")
        self.assertIsNone(data)

    def test_reason_accepts_bare_data_wrapper(self) -> None:
        kind, data = validate_reason_payload(
            {"data": {}},
            open_intents_empty=False,
            max_intents=3,
        )

        self.assertEqual(kind, "noop")
        self.assertIsNone(data)

    def test_reason_rejects_flag_without_writeup(self) -> None:
        with self.assertRaises(ValueError):
            validate_reason_payload(
                {
                    "accepted": True,
                    "data": {
                        "complete": {
                            "from": ["f001"],
                            "description": "Found flag{ok}.",
                        },
                    },
                },
                open_intents_empty=False,
                max_intents=3,
            )


if __name__ == "__main__":
    unittest.main()
