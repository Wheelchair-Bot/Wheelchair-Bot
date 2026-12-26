"""Offline checks for the recorded-only experiment, using the experiment venv."""

import csv
import hashlib
import io
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
import replay
import score
from indoor_models import band, depth_stats, direction, normalized


class ReplayTests(unittest.TestCase):
    def test_distance_thresholds(self):
        self.assertEqual(
            [band(v) for v in (0.99, 1, 1.99, 2)], ["under1", "under2", "under2", "no_cue"]
        )
        for v in (np.nan, np.inf, 0, -1, 21):
            with self.assertRaises(ValueError):
                band(v)

    def test_center_excludes_boundary_and_rejects_invalid_output(self):
        depth = np.full((1, 100, 120), 5.0)
        depth[0, 40:65, 40:80] = 2.5
        self.assertAlmostEqual(depth_stats(depth), 2.5)
        depth[0, 1, 1] = np.nan
        with self.assertRaises(ValueError):
            depth_stats(depth)

    def test_observation_order(self):
        frames = np.zeros((6, 64, 85, 3), np.uint8)
        frames[-1, :, :, 0] = 255
        obs = normalized(frames)
        self.assertEqual(obs.shape, (1, 18, 64, 85))
        self.assertEqual(obs.dtype, np.float32)
        self.assertEqual(obs[0, 0, 0, 0], obs[0, 12, 0, 0])
        self.assertGreater(obs[0, 15, 0, 0], obs[0, 0, 0, 0])

    def test_odometry_turn_sign_and_refusal(self):
        data = np.array([[0, 0, 1], [0.25, 30, 1], [0.5, 60, 1]])
        self.assertAlmostEqual(score.odometry(data), 30)
        data[:, 1] *= -1
        self.assertAlmostEqual(score.odometry(data), -30)
        for velocity in (0, -0.5, np.nan):
            data[:, 2] = velocity
            self.assertIsNone(score.odometry(data))

    def test_direction_and_suppression(self):
        self.assertEqual(
            [direction(a) for a in (-16, -15, 15, 16)], ["right", "straight", "straight", "left"]
        )
        self.assertEqual(replay.choose(3, 16, "right"), "uncertain")
        self.assertEqual(replay.choose(3, 16, "unscored"), "uncertain")
        self.assertEqual(replay.choose(3, 16, "left"), "left")
        self.assertEqual(replay.choose(0.5, -16, "right"), "under1")

    def test_only_offroad_speaker(self):
        for device in ("tizi", "mici"):
            params = Mock()
            params.get_bool.side_effect = [True, False]
            with (
                patch.object(Path, "read_text", return_value="comma " + device + "\0"),
                patch.dict(
                    sys.modules, {"openpilot.common.params": SimpleNamespace(Params=lambda: params)}
                ),
            ):
                check = replay.device_guard()
                with self.assertRaisesRegex(RuntimeError, "offroad"):
                    replay.speak("intro", check, None)
        with (
            patch.object(Path, "read_text", return_value="unknown"),
            self.assertRaises(RuntimeError),
        ):
            replay.device_guard()

    def test_mock_speaker_receives_complete_pcm(self):
        audio = Mock()
        with patch.dict(sys.modules, {"sounddevice": audio}):
            for key in replay.WORDS:
                replay.speak(key, Mock(), None)
                args = audio.play.call_args
                self.assertTrue(args.kwargs["blocking"])
                self.assertEqual(args.args[1], 48000)
                self.assertGreater(len(args.args[0]), 48000)

    def test_published_measurements(self):
        folder = replay.ROOT / "results"
        summary = json.loads((folder / "summary.json").read_text())
        with (folder / "bearings.csv").open() as f:
            self.assertEqual(score.summarize(list(csv.DictReader(f))), summary["vint"])
        for source, name in (("edge", "depth"), ("medium", "medium")):
            self.assertEqual(score.depths(folder, source)[1], summary[name])

    def test_corrupt_package(self):
        manifest = {"edge.onnx": hashlib.sha256(b"expected").hexdigest()}
        with (
            patch.object(Path, "read_text", return_value=json.dumps(manifest)),
            patch.object(Path, "open", return_value=io.BytesIO(b"wrong")),
            self.assertRaises(ValueError),
        ):
            replay.verify()


if __name__ == "__main__":
    unittest.main()
