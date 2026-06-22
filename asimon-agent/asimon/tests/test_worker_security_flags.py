from __future__ import annotations

from pathlib import Path
import unittest


FORBIDDEN_FLAGS = (
    "--dangerously-skip-permissions",
    "--dangerously-bypass-approvals-and-sandbox",
)


class WorkerSecurityFlagTests(unittest.TestCase):
    def test_worker_adapters_do_not_hardcode_dangerous_bypass_flags(self) -> None:
        adapters_dir = Path(__file__).resolve().parents[1] / "src" / "asimon" / "dispatcher" / "workers" / "adapters"
        offenders: list[str] = []
        for path in adapters_dir.glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for flag in FORBIDDEN_FLAGS:
                if flag in text:
                    offenders.append(f"{path.name}: {flag}")

        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
