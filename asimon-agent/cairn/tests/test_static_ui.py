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

    def test_exposes_defense_demo_seed_flow(self) -> None:
        html = Path("cairn/src/cairn/server/static/index.html").read_text(encoding="utf-8")

        self.assertIn("Demo Seed", html)
        self.assertIn("Create Demo Workspace", html)
        self.assertIn("seedDemoWorkspace", html)
        self.assertIn("Defense Demo - Web CTF Agent", html)
        self.assertIn("flag{ui_demo_ready}", html)
        self.assertIn("/tool-calls", html)
        self.assertIn("/flag-results", html)

    def test_supports_ctf_deep_link_for_screenshots(self) -> None:
        html = Path("cairn/src/cairn/server/static/index.html").read_text(encoding="utf-8")

        self.assertIn("detail|timeline|hints|ctf", html)
        self.assertIn("options.tab", html)
        self.assertIn("#/projects/${id}/${options.tab}", html)


if __name__ == "__main__":
    unittest.main()
