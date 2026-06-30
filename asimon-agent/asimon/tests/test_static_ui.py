from __future__ import annotations

import unittest
from pathlib import Path


STATIC_UI_PATH = Path(__file__).resolve().parents[1] / "src" / "asimon" / "server" / "static" / "index.html"


def read_static_ui() -> str:
    return STATIC_UI_PATH.read_text(encoding="utf-8")


class StaticUiTests(unittest.TestCase):
    def test_react_spa_shell_is_present(self) -> None:
        """React SPA 壳存在且正确引用 Asimon 品牌资源。"""
        html = read_static_ui()

        self.assertIn('<title>Asimon</title>', html)
        self.assertIn('/static/asimon-logo.png', html)
        self.assertIn('Asimon', html)
        self.assertIn('<div id="root"></div>', html)
        self.assertIn('/static/assets/index-', html)

    def test_react_spa_excludes_legacy_inline_templates(self) -> None:
        """确认旧 Alpine.js 内联模板已完全移除。"""
        html = read_static_ui()

        # 旧 demo seed 相关
        self.assertNotIn('Demo Seed', html)
        self.assertNotIn('Create Demo Workspace', html)
        self.assertNotIn('seedDemoWorkspace', html)
        # 旧硬编码靶场
        self.assertNotIn('XBEN-005-24 Simple IDOR POST', html)
        self.assertNotIn("target_url: 'http://host.docker.internal:32494/'", html)
        # 旧 flag pattern 占位符
        self.assertNotIn('flagPatternPlaceholder', html)
        self.assertNotIn('flag_pattern: this.ctfForm.flag_pattern', html)

    def test_react_spa_loads_js_bundle(self) -> None:
        """React SPA 正确加载 JS bundle。"""
        html = read_static_ui()

        self.assertIn('<script type="module" crossorigin src="/static/assets/index-', html)
        self.assertIn('<link rel="stylesheet" crossorigin href="/static/assets/index-', html)

    def test_static_assets_exist(self) -> None:
        """关键静态资源文件存在。"""
        static_dir = STATIC_UI_PATH.parent
        assets_dir = static_dir / "assets"

        self.assertTrue((static_dir / "favicon.svg").exists(), "favicon.svg missing")
        self.assertTrue(assets_dir.is_dir(), "assets/ directory missing")
        js_files = list(assets_dir.glob("index-*.js"))
        css_files = list(assets_dir.glob("index-*.css"))
        self.assertTrue(len(js_files) >= 1, "JS bundle missing")
        self.assertTrue(len(css_files) >= 1, "CSS bundle missing")


if __name__ == '__main__':
    unittest.main()
