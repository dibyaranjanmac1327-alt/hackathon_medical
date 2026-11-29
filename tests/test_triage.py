"""Unit tests for the acute-only emergency triage matcher."""

import unittest

from odisha_emergency.triage import evaluate_emergency, list_rules


class TestTriage(unittest.TestCase):
    def test_rules_cover_core_acute_emergencies(self) -> None:
        codes = {r.code for r in list_rules()}
        self.assertIn("road_accident", codes)
        self.assertIn("asthma_breathing", codes)
        self.assertIn("cardiac_chest_pain", codes)
        self.assertIn("snakebite_poisoning", codes)

    def test_asthma_symptom_matches_respiratory_rule(self) -> None:
        decision = evaluate_emergency(query="severe asthma attack and wheezing")
        self.assertTrue(decision.is_acute)
        self.assertIsNotNone(decision.matched_rule)
        self.assertEqual(decision.matched_rule.code, "asthma_breathing")
        self.assertIn("respiratory_oxygen", decision.matched_rule.required_capabilities)

    def test_accident_code_matches_trauma_rule(self) -> None:
        decision = evaluate_emergency(code="road_accident")
        self.assertTrue(decision.is_acute)
        self.assertIsNotNone(decision.matched_rule)
        self.assertIn("trauma", decision.matched_rule.required_capabilities)

    def test_chronic_routine_query_is_flagged_non_acute(self) -> None:
        decision = evaluate_emergency(query="routine diabetes checkup and blood sugar test")
        self.assertFalse(decision.is_acute)
        self.assertIsNone(decision.matched_rule)

    def test_unknown_symptom_falls_back_to_acute_general_er(self) -> None:
        decision = evaluate_emergency(query="sudden fainting near bus stand")
        self.assertTrue(decision.is_acute)
        self.assertIsNone(decision.matched_rule)


if __name__ == "__main__":
    unittest.main()
