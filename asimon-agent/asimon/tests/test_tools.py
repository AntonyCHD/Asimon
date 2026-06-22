from __future__ import annotations

import unittest

from asimon.ctf.demo_target import DemoTarget
from asimon.ctf.models import ChallengeSpec
from asimon.ctf.tools import HttpSession, fetch_page


class ToolAdapterTests(unittest.TestCase):
    def test_fetch_page_reads_authorized_demo_target(self) -> None:
        with DemoTarget(flag="flag{tool_ok}") as target:
            spec = ChallengeSpec(
                title="demo",
                target_url=target.base_url,
                goal="find flag",
            )

            home = fetch_page(spec, "/")
            flag = fetch_page(spec, "/flag")

        self.assertTrue(home.allowed)
        self.assertEqual(home.status, "success")
        self.assertEqual(home.status_code, 200)
        self.assertIn("/flag", home.body)
        self.assertTrue(flag.allowed)
        self.assertEqual(flag.status, "success")
        self.assertIn("flag{tool_ok}", flag.body)

    def test_fetch_page_blocks_out_of_scope_target_before_request(self) -> None:
        spec = ChallengeSpec(
            title="demo",
            target_url="http://127.0.0.1:1/",
            goal="find flag",
        )

        result = fetch_page(spec, "http://example.com/flag")

        self.assertFalse(result.allowed)
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.status_code)
        self.assertEqual(result.body, "")

    def test_http_session_posts_form_and_keeps_cookie(self) -> None:
        with DemoTarget(flag="flag{tool_ok}") as target:
            spec = ChallengeSpec(title="demo", target_url=target.base_url, goal="find flag")
            session = HttpSession(spec)

            posted = session.post_form("/echo", {"name": "demo"})
            cookie_check = session.get("/cookie-check")

        self.assertEqual(posted.status, "success")
        self.assertIn("name=demo", posted.body)
        self.assertEqual(cookie_check.status, "success")
        self.assertIn("session=ok", cookie_check.body)


if __name__ == "__main__":
    unittest.main()
