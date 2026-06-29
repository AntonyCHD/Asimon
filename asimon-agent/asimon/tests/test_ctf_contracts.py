from __future__ import annotations

import re
import unittest

from asimon.ctf import ChallengeBudget, ChallengeSpec, validate_flag
from asimon.ctf.models import SolvePathScoreInput
from asimon.ctf.scoring import score_path


class FlagValidatorTests(unittest.TestCase):
    def test_default_pattern_accepts_first_flag_and_keeps_evidence(self) -> None:
        result = validate_flag("prefix\nflag{demo_123}\nsuffix", source="http://127.0.0.1:8080/")

        self.assertTrue(result.accepted)
        self.assertEqual(result.flag, "flag{demo_123}")
        self.assertIsNotNone(result.evidence)
        self.assertEqual(result.evidence.source, "http://127.0.0.1:8080/")
        self.assertIn("flag{demo_123}", result.evidence.excerpt)
        self.assertIn("\\n", result.evidence.excerpt)

    def test_default_pattern_accepts_uppercase_flag_prefix(self) -> None:
        result = validate_flag("private response contains FLAG{upper_ok}")

        self.assertTrue(result.accepted)
        self.assertEqual(result.flag, "FLAG{upper_ok}")

    def test_custom_pattern_supports_ctf_style_prefix(self) -> None:
        result = validate_flag("hit ASIMON{stage_one}", pattern=r"ASIMON\{[a-z_]+\}")

        self.assertTrue(result.accepted)
        self.assertEqual(result.flag, "ASIMON{stage_one}")

    def test_no_match_is_rejected_without_evidence(self) -> None:
        result = validate_flag("there is no token here")

        self.assertFalse(result.accepted)
        self.assertIsNone(result.flag)
        self.assertIsNone(result.evidence)

    def test_invalid_regex_is_not_silently_accepted(self) -> None:
        with self.assertRaises(re.error):
            validate_flag("flag{demo}", pattern="[")


class ChallengeSpecTests(unittest.TestCase):
    def test_default_allowlist_uses_target_netloc(self) -> None:
        spec = ChallengeSpec(
            title="demo",
            target_url="http://127.0.0.1:8080/start",
            goal="find flag",
        )

        self.assertTrue(spec.is_url_allowed("/admin"))
        self.assertTrue(spec.is_url_allowed("http://host.docker.internal:8080/flag"))
        self.assertFalse(spec.is_url_allowed("http://host.docker.internal:9090/flag"))
        self.assertFalse(spec.is_url_allowed("http://example.com/flag"))

    def test_explicit_allowlist_accepts_multiple_hosts_case_insensitively(self) -> None:
        spec = ChallengeSpec(
            title="demo",
            target_url="https://challenge.local/",
            goal="find flag",
            allowed_hosts=("Challenge.Local", "api.challenge.local:8443"),
        )

        self.assertTrue(spec.is_url_allowed("https://challenge.local/path"))
        self.assertTrue(spec.is_url_allowed("https://api.challenge.local:8443/status"))
        self.assertFalse(spec.is_url_allowed("https://api.challenge.local/status"))

    def test_invalid_challenge_fields_fail_fast(self) -> None:
        with self.assertRaises(ValueError):
            ChallengeSpec(title=" ", target_url="http://127.0.0.1", goal="flag")
        with self.assertRaises(ValueError):
            ChallengeSpec(title="demo", target_url="file:///tmp/x", goal="flag")
        with self.assertRaises(ValueError):
            ChallengeBudget(max_rounds=0)


class PathScoringTests(unittest.TestCase):
    def test_score_path_prefers_high_support_and_low_risk(self) -> None:
        strong = SolvePathScoreInput(
            clue_support=0.9,
            flag_proximity=0.8,
            history_success=0.7,
            estimated_cost=0.2,
            risk_level=0.1,
        )
        weak = SolvePathScoreInput(
            clue_support=0.2,
            flag_proximity=0.2,
            history_success=0.1,
            estimated_cost=0.8,
            risk_level=0.8,
        )

        self.assertGreater(score_path(strong), score_path(weak))

    def test_score_path_rejects_out_of_range_values(self) -> None:
        with self.assertRaises(ValueError):
            score_path(
                SolvePathScoreInput(
                    clue_support=1.1,
                    flag_proximity=0.0,
                    history_success=0.0,
                    estimated_cost=0.0,
                    risk_level=0.0,
                ),
            )


if __name__ == "__main__":
    unittest.main()
