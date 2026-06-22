from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from asimon.ctf.smoke import run_all_demo_scenarios, run_local_smoke


class LocalSmokeHarnessTests(unittest.TestCase):
    def test_local_smoke_flow_returns_flag_and_writeup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = run_local_smoke(Path(tmp) / "smoke.db")

        self.assertEqual(result.project_id, "proj_001")
        self.assertEqual(result.challenge_id, "cr001")
        self.assertRegex(result.target_url, r"^http://127\.0\.0\.1:\d+/$")
        self.assertEqual(result.flag, "flag{local_smoke_ok}")
        self.assertIn("## cr001 解题 Writeup", result.writeup)
        self.assertIn("使用 `fetch_page` 访问 `/flag`", result.writeup)
        self.assertIn("`flag{local_smoke_ok}`", result.writeup)

    def test_demo_scenario_set_covers_three_web_ctf_patterns(self) -> None:
        results = run_all_demo_scenarios()

        self.assertEqual([item.scenario_id for item in results], ["direct", "robots", "source_hint"])
        self.assertEqual([item.flag for item in results], [
            "flag{direct_flag_ok}",
            "flag{robots_disclosure_ok}",
            "flag{source_hint_ok}",
        ])
        self.assertEqual(results[1].visited_targets, ("/", "/robots.txt", "/admin/flag"))
        self.assertEqual(results[2].visited_targets, ("/", "/source.txt", "/debug/flag"))


if __name__ == "__main__":
    unittest.main()
