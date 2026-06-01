from __future__ import annotations

import unittest

from cairn.dispatcher.contracts import validate_bootstrap_execute_payload, validate_reason_payload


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
            {"fact_description": "Confirmed the target is reachable and exposes a login form."},
        )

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
