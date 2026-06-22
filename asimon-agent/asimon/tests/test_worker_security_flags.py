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

    def test_delivery_configs_avoid_host_network_and_rw_docker_socket(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        dispatch_yaml = (repo_root / "dispatch.yaml").read_text(encoding="utf-8")
        dispatch_mock_yaml = (repo_root / "dispatch_mock.yaml").read_text(encoding="utf-8")
        compose_yaml = (repo_root / "docker-compose.yaml").read_text(encoding="utf-8")

        self.assertNotIn('network_mode: "host"', dispatch_yaml)
        self.assertNotIn('network_mode: "host"', dispatch_mock_yaml)
        self.assertIn('network_mode: "bridge"', dispatch_yaml)
        self.assertIn('network_mode: "bridge"', dispatch_mock_yaml)
        self.assertIn('/var/run/docker.sock:/var/run/docker.sock:ro', compose_yaml)
        self.assertNotIn('/var/run/docker.sock:/var/run/docker.sock\n', compose_yaml)


if __name__ == "__main__":
    unittest.main()
