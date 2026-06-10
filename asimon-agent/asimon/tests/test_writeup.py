from __future__ import annotations

import unittest

from asimon.ctf import generate_challenge_writeup


class WriteupTests(unittest.TestCase):
    def test_generate_challenge_writeup_includes_success_path_and_flag(self) -> None:
        markdown = generate_challenge_writeup(
            {
                "id": "cr001",
                "project_id": "proj_001",
                "target_url": "http://127.0.0.1:8080/",
                "status": "completed",
                "allowed_hosts": ["127.0.0.1:8080"],
                "flag_pattern": r"flag\{[^}\s]{1,256}\}",
                "goal": "Find flag",
            },
            [
                {
                    "phase": "act",
                    "tool_name": "fetch_page",
                    "target": "/flag",
                    "allowed": True,
                    "status": "success",
                    "summary": "Flag page exposed the token",
                },
            ],
            [
                {
                    "accepted": True,
                    "flag": "flag{writeup_ok}",
                    "source": "/flag",
                    "evidence_excerpt": "prefix flag{writeup_ok} suffix",
                },
            ],
        )

        self.assertIn("## cr001 解题 Writeup", markdown)
        self.assertIn("`127.0.0.1:8080`", markdown)
        self.assertIn("使用 `fetch_page` 访问 `/flag`", markdown)
        self.assertIn("`flag{writeup_ok}`", markdown)


if __name__ == "__main__":
    unittest.main()
