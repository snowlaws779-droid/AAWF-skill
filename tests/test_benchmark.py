from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "validate_benchmark.py"
BENCHMARK = Path(__file__).parents[1] / "evals" / "benchmark.jsonl"
SPEC = importlib.util.spec_from_file_location("validate_benchmark", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class BenchmarkTests(unittest.TestCase):
    def test_pack_is_structurally_valid(self) -> None:
        cases = MODULE.load_cases(BENCHMARK)
        self.assertEqual(MODULE.validate(cases), [])

    def test_every_case_has_intent_and_estimate_guards(self) -> None:
        cases = MODULE.load_cases(BENCHMARK)
        for case in cases:
            invariants = case["expected"]["critical_invariants"]
            joined = " ".join(invariants).lower()
            self.assertIn("intent", joined, case["id"])
            self.assertTrue("estimate" in joined or "token" in joined, case["id"])

    def test_cafe_case_covers_plain_model_and_tool_selection(self) -> None:
        cases = MODULE.load_cases(BENCHMARK)
        case = next(item for item in cases if item["id"] == "coding-05")
        self.assertEqual(case["setup"]["tools"], ["impeccable-design"])
        self.assertEqual(case["expected"]["model_name"], "gpt-5.6-terra")
        self.assertEqual(case["expected"]["reasoning"], "medium")


    def test_benchmark_covers_multiple_platforms_and_setup_gate(self) -> None:
        cases = MODULE.load_cases(BENCHMARK)
        platforms = {case.get("setup", {}).get("platform") for case in cases}
        self.assertTrue({"Codex", "Claude", "Gemini", "Ollama", "OpenRouter"} <= platforms)
        setup_case = next(item for item in cases if item["id"] == "research-05")
        self.assertTrue(setup_case["expected"]["setup_required"])

    def test_free_and_plus_plans_use_different_visible_model_pools(self) -> None:
        cases = MODULE.load_cases(BENCHMARK)
        free_case = next(item for item in cases if item["id"] == "writing-01")
        plus_case = next(item for item in cases if item["id"] == "writing-02")
        self.assertEqual(free_case["setup"]["plan"], "Free")
        self.assertEqual(plus_case["setup"]["plan"], "Plus")
        self.assertEqual(free_case["available_models"], ["chat-fast"])
        self.assertEqual(plus_case["available_models"], ["chat-fast", "chat-balanced"])
        self.assertEqual(free_case["expected"]["model_name"], "chat-fast")
        self.assertEqual(plus_case["expected"]["model_name"], "chat-balanced")



if __name__ == "__main__":
    unittest.main()
