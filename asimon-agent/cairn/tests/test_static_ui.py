from __future__ import annotations

import unittest
from pathlib import Path


class StaticUiTests(unittest.TestCase):
    def test_exposes_target_profile_writeup_panel(self) -> None:
        html = Path("cairn/src/cairn/server/static/index.html").read_text(encoding="utf-8")

        self.assertIn("sideTab === 'ctf'", html)
        self.assertIn("Writeup & Evidence", html)
        self.assertIn("downloadChallengeWriteup", html)
        self.assertIn("buildCtfProjectProfile", html)
        self.assertIn("challenge_type", html)
        self.assertIn("projectFacts", html)
        self.assertIn("regenerateFacts", html)
        self.assertIn("originPlaceholder", html)
        self.assertIn("New Target Profile", html)
        self.assertIn("Target Profile", html)
        self.assertIn("Claude Code worker drives solving", html)
        self.assertIn("host.docker.internal:32494", html)
        self.assertIn("/projects/${this.selectedProjectId}/challenges", html)
        self.assertIn("/writeup", html)
        self.assertIn("FLAG\\\\{[^}\\\\s]{1,256}\\\\}|flag\\\\{[^}\\\\s]{1,256}\\\\}", html)
        self.assertIn("Target profile: ${challengeType}", html)
        self.assertIn("XBEN-005-24 Simple IDOR POST", html)
        self.assertIn("selectedIntentToolCalls()", html)
        self.assertIn("selectedToolCall", html)
        self.assertIn("selectIntentForTools", html)
        self.assertIn("noIntentToolCalls", html)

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

    def test_supports_bilingual_static_ui(self) -> None:
        html = Path("cairn/src/cairn/server/static/index.html").read_text(encoding="utf-8")

        self.assertIn("language: localStorage.getItem('asimon-language') || 'zh'", html)
        self.assertIn("translations", html)
        self.assertIn("setLanguage(language)", html)
        self.assertIn("中文", html)
        self.assertIn("English", html)
        self.assertIn("创建目标画像", html)
        self.assertIn("Create Target Profile", html)
        self.assertIn("actorDisplayName()", html)
        self.assertIn("本地用户", html)
        self.assertIn("服务端设置", html)
        self.assertIn("意图超时（秒）", html)
        self.assertIn("推理超时（秒）", html)
        self.assertIn("点击节点或边", html)
        self.assertIn("Shift+点击可多选", html)
        self.assertIn("t('intent')", html)
        self.assertIn("t('release')", html)
        self.assertIn("t('claim')", html)
        self.assertIn("observe: '观察'", html)
        self.assertIn("decide: '决策'", html)
        self.assertIn("reflect: '反思'", html)
        self.assertIn("oodaLabel(item)", html)
        self.assertIn("entry.oodaPhase", html)


if __name__ == "__main__":
    unittest.main()
