"""Offline unit tests for the local ApxInf Clef backend (fake worker, no model)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from clef_local import (  # noqa: E402
    ClefLocalBackend, ClefLocalWorker, DecisionError, JOINT, SEPARATE, SINGLE,
)

FAKE = str(HERE / 'fake_worker.py')
QUESTIONS = {
    'enemy': ('Close-up ahead of Mario:', 'Is there an enemy?'),
    'obstacle': ('Close-up at body height:', 'Is there a solid obstacle?'),
    'gap': ('Close-up of the ground:', 'Is the floor interrupted by a gap?'),
}


def crops():
    return {name: {'png': b'\x89PNG-' + name.encode()} for name in QUESTIONS}


def worker(mode='', timeout=5.0):
    return ClefLocalWorker([sys.executable, FAKE], timeout=timeout,
                           env={'FAKE_MODE': mode} if mode else None)


class JointTests(unittest.TestCase):
    def test_joint_is_one_request_with_three_images(self):
        backend = ClefLocalBackend(worker=worker(), protocol=JOINT, questions=QUESTIONS)
        try:
            result = backend.decide(crops())
        finally:
            backend.close()
        self.assertEqual(set(result['probabilities']), set(QUESTIONS))
        # fake: 0.01*n + 0.1*n + 0.01*index, n = 3 images
        self.assertAlmostEqual(result['probabilities']['enemy'], 0.33)
        self.assertAlmostEqual(result['probabilities']['gap'], 0.35)
        self.assertEqual(result['attempts'], 1)
        self.assertEqual(result['cost_usd'], 0.0)
        self.assertEqual(result['usage'], {'input_tokens': 0, 'output_tokens': 0})


class SeparateTests(unittest.TestCase):
    def test_separate_is_three_requests_with_one_image(self):
        backend = ClefLocalBackend(worker=worker(), protocol=SEPARATE, questions=QUESTIONS)
        try:
            result = backend.decide(crops())
        finally:
            backend.close()
        self.assertEqual(set(result['probabilities']), set(QUESTIONS))
        for value in result['probabilities'].values():
            self.assertAlmostEqual(value, 0.11)  # one image, one question per request
        self.assertEqual(result['attempts'], 3)


class SingleTests(unittest.TestCase):
    def _sample(self):
        sample = crops()
        sample['all'] = {'png': b'\x89PNG-all'}
        return sample

    def test_single_is_one_request_with_the_merged_crop(self):
        backend = ClefLocalBackend(worker=worker(), protocol=SINGLE, questions=QUESTIONS)
        try:
            result = backend.decide(self._sample())
        finally:
            backend.close()
        self.assertEqual(set(result['probabilities']), set(QUESTIONS))
        # one image -> 0.11 + 0.01*index (fake worker)
        self.assertAlmostEqual(result['probabilities']['enemy'], 0.11)
        self.assertAlmostEqual(result['probabilities']['obstacle'], 0.12)
        self.assertAlmostEqual(result['probabilities']['gap'], 0.13)
        self.assertEqual(result['attempts'], 1)

    def test_single_without_the_union_crop_is_rejected(self):
        backend = ClefLocalBackend(worker=worker(), protocol=SINGLE, questions=QUESTIONS)
        try:
            with self.assertRaises(DecisionError):
                backend.decide(crops())
        finally:
            backend.close()

    def test_single_protocol_from_env(self):
        with patch.dict(os.environ, {'MARIO_CLEF_PROTOCOL': 'single'}):
            backend = ClefLocalBackend(worker=worker(), questions=QUESTIONS)
        try:
            self.assertEqual(backend.protocol, 'single')
        finally:
            backend.close()


class FailureTests(unittest.TestCase):
    def test_missing_command_is_rejected(self):
        saved = os.environ.pop('APXINF_DECIDE_CMD', None)
        try:
            with self.assertRaises(DecisionError):
                ClefLocalWorker()
        finally:
            if saved is not None:
                os.environ['APXINF_DECIDE_CMD'] = saved

    def test_invalid_protocol_is_rejected(self):
        with self.assertRaises(DecisionError):
            ClefLocalBackend(worker=worker(), protocol='bogus', questions=QUESTIONS)

    def test_missing_question_text_is_rejected(self):
        backend = ClefLocalBackend(worker=worker(), protocol=JOINT, questions={})
        try:
            with self.assertRaises(DecisionError):
                backend.decide(crops())
        finally:
            backend.close()

    def test_worker_crash_is_reported(self):
        backend = ClefLocalBackend(worker=worker('crash'), protocol=JOINT, questions=QUESTIONS)
        try:
            with self.assertRaises(DecisionError):
                backend.decide(crops())
        finally:
            backend.close()

    def test_worker_timeout_is_reported(self):
        backend = ClefLocalBackend(worker=worker('slow', timeout=0.5), protocol=JOINT,
                                   questions=QUESTIONS)
        try:
            with self.assertRaises(DecisionError):
                backend.decide(crops())
        finally:
            backend.close()

    def test_garbage_response_is_reported(self):
        backend = ClefLocalBackend(worker=worker('garbage'), protocol=JOINT, questions=QUESTIONS)
        try:
            with self.assertRaises(DecisionError):
                backend.decide(crops())
        finally:
            backend.close()


class WarmStartTests(unittest.TestCase):
    """MARIO_CLEF_WARM_START and the spawn/ready timing side channel."""

    def test_warm_start_spawns_the_worker_at_construction(self):
        with patch.dict(os.environ, {'MARIO_CLEF_WARM_START': '1'}):
            backend = ClefLocalBackend(worker=worker(), protocol=SEPARATE,
                                       questions=QUESTIONS)
        try:
            # Before any decide(): the resident process must already be up.
            self.assertIsNotNone(backend.worker.proc)
            self.assertIsNone(backend.worker.proc.poll())
        finally:
            backend.close()

    def test_timing_file_is_written_on_close(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'timing.json'
            with patch.dict(os.environ, {
                    'MARIO_CLEF_WARM_START': '1',
                    'APXINF_DECIDE_TIMING_FILE': str(path)}):
                backend = ClefLocalBackend(worker=worker(), protocol=SEPARATE,
                                           questions=QUESTIONS)
                backend.decide(crops())
                backend.close()
            data = json.loads(path.read_text())
        self.assertEqual(data['schema'], 'mario-clef-timing/1')
        for key in ('spawn_ms', 'ready_ms', 'first_response_ms'):
            self.assertIsInstance(data[key], (int, float), key)
            self.assertGreater(data[key], 0, key)
        self.assertGreater(data['first_response_ms'], data['ready_ms'])
        self.assertEqual(data['ready']['type'], 'ready')
        self.assertEqual(data['ready']['model'], 'fake-clef')


if __name__ == '__main__':
    unittest.main()
