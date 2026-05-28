from __future__ import annotations

import unittest
from pathlib import Path


class StaticUiTests(unittest.TestCase):
    def test_exposes_ctf_challenge_panel(self) -> None:
        html = Path("cairn/src/cairn/server/static/index.html").read_text(encoding="utf-8")

        self.assertIn("sideTab === 'ctf'", html)
        self.assertIn("Create Challenge", html)
        self.assertIn("/projects/${this.selectedProjectId}/challenges", html)
        self.assertIn("/run", html)
        self.assertIn("ctfRunStrategy", html)
        self.assertIn("xbow-005", html)
        self.assertIn("/writeup", html)
        self.assertIn("flag{...}", html)


if __name__ == "__main__":
    unittest.main()
