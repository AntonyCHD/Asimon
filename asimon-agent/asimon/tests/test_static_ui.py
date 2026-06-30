from __future__ import annotations

import unittest
from pathlib import Path


STATIC_UI_PATH = Path(__file__).resolve().parents[1] / "src" / "asimon" / "server" / "static" / "index.html"


def read_static_ui() -> str:
    return STATIC_UI_PATH.read_text(encoding="utf-8")


class StaticUiTests(unittest.TestCase):
    def test_exposes_rebranded_asimon_ctf_workspace(self) -> None:
        html = read_static_ui()

        self.assertIn('<title>Asimon</title>', html)
        self.assertIn('/static/asimon-logo.png', html)
        self.assertIn('Asimon', html)
        self.assertIn("newProject: '新建题目'", html)
        self.assertIn("newProject: 'New Challenge'", html)
        self.assertIn("writeupPanel: 'Writeup 与证据'", html)
        self.assertIn("writeupPanel: 'Writeup & Evidence'", html)
        self.assertIn('writeup-prose', html)
        self.assertIn('showNewProjectAdvanced', html)
        self.assertIn('allowed_hosts: [{ value:', html)
        self.assertIn('addAllowedHost()', html)
        self.assertIn('control_token', html)
        self.assertIn('ASIMON_CONTROL_TOKEN', html)
        self.assertIn('opts.headers.Authorization', html)
        self.assertIn('fetchModelList()', html)
        self.assertIn('selectedIntentToolCalls()', html)
        self.assertIn('selectedToolCall', html)
        self.assertIn('completedCycleClass', html)
        self.assertIn("challengeRun: '题目'", html)
        self.assertIn("challengeRun: 'Challenge'", html)
        self.assertNotIn('Demo Seed', html)
        self.assertNotIn('Create Demo Workspace', html)
        self.assertNotIn('seedDemoWorkspace', html)
        self.assertNotIn('XBEN-005-24 Simple IDOR POST', html)
        self.assertNotIn("target_url: 'http://host.docker.internal:32494/'", html)
        self.assertNotIn('flagPatternPlaceholder', html)
        self.assertNotIn('flag_pattern: this.ctfForm.flag_pattern', html)

    def test_supports_bilingual_static_ui(self) -> None:
        html = read_static_ui()

        self.assertIn("language: localStorage.getItem('asimon-language') || 'zh'", html)
        self.assertIn('translations', html)
        self.assertIn("setLanguage(language)", html)
        self.assertIn('中文', html)
        self.assertIn('English', html)
        self.assertIn("observe: '观察'", html)
        self.assertIn("decide: '决策'", html)
        self.assertIn("reflect: '反思'", html)
        self.assertIn('oodaLabel(item)', html)
        self.assertIn('entry.oodaPhase', html)
        self.assertIn('actorDisplayName()', html)
        self.assertIn('本地用户', html)
        self.assertIn('服务端租约设置', html)
        self.assertIn('Intent 租约超时（秒）', html)
        self.assertIn('Reason 租约超时（秒）', html)
        self.assertIn('点击节点或边', html)
        self.assertIn('Shift+点击可多选', html)
        self.assertIn("t('intent')", html)
        self.assertIn("t('release')", html)
        self.assertIn("t('claim')", html)

    def test_supports_ctf_deep_link_for_screenshots(self) -> None:
        html = read_static_ui()

        self.assertIn('detail|timeline|hints|ctf|tools', html)
        self.assertIn("#/projects/${id}/${options.tab}", html)


if __name__ == '__main__':
    unittest.main()
