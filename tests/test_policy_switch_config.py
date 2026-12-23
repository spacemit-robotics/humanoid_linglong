"""Validate the LingLong live RL policy-switch configuration."""

from pathlib import Path
import math
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "linglong.yaml"
HOT_SWITCH_POLICIES = ("sonic", "supermimic")


class PolicySwitchConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.robot = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
        cls.infer = cls.robot["rl_policy"]["onnx_infer"]
        cls.policies = cls.infer["policies"]

    def test_live_switch_policies_are_selectable(self):
        names = self.infer["policy_names"]
        for name in HOT_SWITCH_POLICIES:
            self.assertIn(name, names)
            self.assertIn(name, self.policies)
        self.assertIn(self.infer["default_policy"], names)
        self.assertIn(self.infer["default_policy"], self.policies)

    def test_policies_share_a_live_switch_group(self):
        groups = [self.policies[name].get("switch_group") for name in HOT_SWITCH_POLICIES]
        self.assertTrue(all(group and group.strip() == group for group in groups))
        self.assertEqual(groups[0], groups[1])

    def test_live_switch_transition_duration_is_valid(self):
        for name in HOT_SWITCH_POLICIES:
            switch = self.policies[name].get("policy_switch", {})
            duration = switch.get("transition_duration")
            self.assertNotIsInstance(duration, bool)
            self.assertIsInstance(duration, (int, float))
            self.assertTrue(math.isfinite(duration))
            self.assertGreaterEqual(duration, 0.0)


if __name__ == "__main__":
    unittest.main()
