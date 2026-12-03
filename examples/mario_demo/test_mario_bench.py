"""Offline tests for the tuned reproduction harness (no model, no ROM)."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bridge  # noqa: E402
import mario_bench  # noqa: E402


class ChooseTests(unittest.TestCase):
    def setUp(self):
        # mario_bench's defaults: the thresholds the tuned profiles were searched under
        self.config = {"thr_gap": 0.45, "thr_obstacle": 0.55, "thr_enemy": 0.45,
                       "wait_enabled": True, "wait_floor": 0.35}

    def test_each_threshold_branch(self):
        self.assertEqual(mario_bench.choose(
            {"enemy": 0.1, "obstacle": 0.2, "gap": 0.46}, self.config), "jump-short")
        self.assertEqual(mario_bench.choose(
            {"enemy": 0.1, "obstacle": 0.56, "gap": 0.1}, self.config), "jump")
        self.assertEqual(mario_bench.choose(
            {"enemy": 0.46, "obstacle": 0.2, "gap": 0.1}, self.config), "jump-short")

    def test_wait_and_run_fallbacks(self):
        self.assertEqual(mario_bench.choose(
            {"enemy": 0.40, "obstacle": 0.20, "gap": 0.20}, self.config), "wait")
        self.assertEqual(mario_bench.choose(
            {"enemy": 0.10, "obstacle": 0.20, "gap": 0.20}, self.config), "run")
        self.config["wait_enabled"] = False
        self.assertEqual(mario_bench.choose(
            {"enemy": 0.40, "obstacle": 0.20, "gap": 0.20}, self.config), "run")


class ApplyConfigTests(unittest.TestCase):
    def test_single_profile_installs_union_crop_and_tuned_moves(self):
        saved_specs, saved_moves = dict(bridge.CROP_SPECS), dict(bridge.MOVES)
        try:
            mario_bench.apply_config({"vision": "single", "run_frames": 4, "gap_width": 128,
                                      "wait_enabled": True, "wait_frames": 1})
            self.assertEqual(bridge.CROP_SPECS["all"], (16, 96, -48, 80))
            self.assertEqual(bridge.CROP_SPECS["gap"], (16, 128, -32, 64))
            self.assertEqual(bridge.CROP_SPECS["obstacle"], (16, 64, -48, 48))
            self.assertEqual(bridge.MOVES["run"], [0x82] * 4)
            self.assertIn("jump-short", bridge.MOVES)
            self.assertEqual(bridge.MOVES["wait"], [0x00])
        finally:
            bridge.CROP_SPECS, bridge.MOVES = saved_specs, saved_moves

    def test_profiles_ship_the_recorded_v035(self):
        import json
        data = json.loads((HERE / "profiles" / "v035.json").read_text())
        self.assertEqual(data["version"], "v035")
        self.assertEqual(data["config"]["vision"], "single")
        self.assertTrue(data["metrics"]["flag"])


if __name__ == "__main__":
    unittest.main()
