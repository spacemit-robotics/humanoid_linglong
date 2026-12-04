"""Validate shipped profiles against the same catalogs selected by the operator."""

import hashlib
import json
from pathlib import Path
import wave
import unicodedata
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"


def read(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class BoothProfiles(unittest.TestCase):
    def check_steps(self, profile, catalog):
        steps = profile["steps"]
        self.assertTrue(profile["title"] and steps)
        self.assertEqual(len(steps), len({s["id"] for s in steps}))
        aliases = set()
        for step in steps:
            self.assertRegex(step["id"], r"^[a-z0-9_-]{1,64}$")
            self.assertIn(step["action"], catalog["action_names"])
            self.assertIn(step["action"], catalog["actions"])
            self.assertTrue(step["label"] and step["aliases"])
            for text in step["aliases"]:
                norm = "".join(unicodedata.normalize("NFKC", text).lower().split()).rstrip("。.!！?？")
                self.assertTrue(norm)
                self.assertNotIn(norm, aliases, f"Ambiguous booth alias: {text}")
                aliases.add(norm)
        return steps

    def test_default_and_template(self):
        robot = read(CONFIG / "linglong_static.yaml")
        active = robot["operator_service"]["booth_profile"]
        t = robot["behavior_manager"]["trajectory"]
        cat = read(CONFIG / t["catalog_file"])[t["catalog"]]
        default = self.check_steps(read(CONFIG / active), cat)
        template = self.check_steps(read(CONFIG / "booths/template.yaml"), cat)
        self.assertNotEqual([s["id"] for s in default], [s["id"] for s in template])

    def test_k3_original_program(self):
        program = read(CONFIG / "booths/k3_conference.yaml")
        source = read(CONFIG / "booths/k3_actions.yaml")
        steps = self.check_steps(program, source["k3_actions"])
        self.assertEqual(
            [s["action"] for s in steps],
            ["wave_under_head", "chest_open_close", "point_left", "point_right", "point_both_tables"],
        )
        for step in steps[1:]:
            path = (
                CONFIG
                / "booths"
                / source["robot_base"]["robot_dir"]
                / source["k3_actions"]["actions"][step["action"]]["file"]
            )
            self.assertTrue(path.is_file(), path)

    def test_forum_program_and_neutral_reference(self):
        import numpy as np

        robot = read(CONFIG / "linglong.yaml")
        policy = robot["rl_policy"]["onnx_infer"]["policies"]["supermimic"]
        adapter = policy["policy_adapter"]
        catalog = robot[adapter["catalog"]]
        program = json.loads((ROOT / "resources/forum/program.json").read_text())
        self.assertEqual(program["policy"], "supermimic")
        self.assertEqual(catalog["action_names"], ["standby", *(step["action"] for step in program["steps"])])
        for step in program["steps"]:
            wav = ROOT / "resources/forum" / step["file"]
            self.assertEqual(hashlib.sha256(wav.read_bytes()).hexdigest(), step["sha256"])
            with wave.open(str(wav)) as handle:
                self.assertGreater(handle.getnframes(), 0)
        for name in catalog["action_names"]:
            entry = catalog["actions"][name]
            with np.load(ROOT / entry["file"], allow_pickle=False) as a:
                joints = a["joint_pos"]
                self.assertEqual(joints.shape[1], 28)
                self.assertEqual(joints.shape, a["joint_vel"].shape)
                for key in a.files:
                    self.assertTrue(np.isfinite(a[key]).all())
                if name == catalog["default_action"]:
                    self.assertTrue(entry["loop"])
                    np.testing.assert_allclose(joints, np.tile(policy["rl_default_pos"], (len(joints), 1)), atol=1e-6)
                    np.testing.assert_equal(a["joint_vel"], 0)
                else:
                    self.assertFalse(entry["loop"])
                    self.assertTrue(np.any(np.ptp(joints, axis=0) > 0.01))


if __name__ == "__main__":
    unittest.main()
