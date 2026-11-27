import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from PIL import Image
from backend import DecisionError, JevBackend, Ledger, WarmupBackend, make_backend, make_payload
from clef_local import ClefLocalBackend
from controller import choose_action

HERE = Path(__file__).resolve().parent
FAKE_WORKER = str(HERE / 'fake_worker.py')


class Reply:
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit):
        return json.dumps({'model': 'jev-1.14.0', 'answers': {k: {'type': 'noul', 'noul': .2} for k in ('enemy', 'obstacle', 'gap')},
                           'usage': {'input_tokens': 1500, 'output_tokens': 54}}).encode()


def crops():
    out = io.BytesIO()
    Image.new('RGB', (320, 400)).save(out, format='PNG')
    return {name: {'png': out.getvalue()} for name in ('enemy', 'obstacle', 'gap')}


class BackendTests(unittest.TestCase):
    def test_each_asset_is_referenced_once(self):
        payload = make_payload(crops())
        questions = json.dumps(payload['questions'])
        self.assertEqual(len(payload['assets']), 3)
        self.assertEqual(payload['model'], 'jev-1.14.0')
        for reference in payload['assets']:
            self.assertEqual(questions.count(reference), 1)

    def test_strict_threshold(self):
        self.assertEqual(choose_action({'enemy': .5, 'gap': .1}), 'run')
        self.assertEqual(choose_action({'enemy': .5001, 'gap': .1}), 'jump')

    def test_retry_counts_and_no_secret_in_ledger(self):
        with tempfile.TemporaryDirectory() as folder:
            ledger = Ledger(Path(folder)/'ledger.jsonl')
            error = HTTPError('https://api.typesafe.ai/v1/systemone', 429, 'rate limit', {'Retry-After': '1'}, None)
            with patch('backend.read_api_key', return_value='test-only-not-a-real-credential'), patch('backend.time.sleep') as sleep, patch('backend.urllib.request.build_opener') as opener:
                opener.return_value.open.side_effect = [error, Reply()]
                result = JevBackend(ledger).decide(crops(), tag='offline-test')
                self.assertEqual(result['attempts'], 2)
                sleep.assert_called_once_with(1)
                request = opener.return_value.open.call_args.args[0]
                self.assertEqual(request.get_header('Typesafe-danger-zone-images'), 'true')
            self.assertEqual(ledger.stats()['attempts'], 2)
            self.assertEqual(ledger.stats()['input_tokens'], 1500)
            self.assertNotIn('test-only-not-a-real-credential', ledger.path.read_text())

    def test_warmup_uses_the_same_attempt_budget(self):
        with tempfile.TemporaryDirectory() as folder:
            ledger = Ledger(Path(folder)/'ledger.jsonl')
            with patch('backend.Ledger', return_value=ledger), patch('backend.read_api_key', return_value='test-only'), patch('backend.urllib.request.build_opener') as opener:
                opener.return_value.open.return_value = Reply()
                result = WarmupBackend().decide(crops()['enemy']['png'], {'enemy': {'type': 'noul', 'instructions': 'Is a shape present?'}})
            self.assertEqual(ledger.stats()['attempts'], 1)
            self.assertEqual(result['answers']['enemy']['noul'], .2)
            self.assertAlmostEqual(result['estimated_input_cost_usd'], 1500*.042/1_000_000)

    def test_limit_refuses_before_network(self):
        with tempfile.TemporaryDirectory() as folder:
            ledger = Ledger(Path(folder)/'ledger.jsonl')
            ledger.path.write_text(''.join(json.dumps({'event': 'attempt', 'id': i})+'\n' for i in range(400)))
            with patch('backend.read_api_key', return_value='test-only'), patch('backend.urllib.request.build_opener') as opener:
                with self.assertRaises(DecisionError): JevBackend(ledger).decide(crops())
                opener.assert_not_called()
            self.assertEqual(ledger.stats()['attempts'], 400)


class PolicySelectionTests(unittest.TestCase):
    """The policy axis picks the backend; the local path is exercised for real."""

    def fake_worker_env(self, **extra):
        env = {'APXINF_DECIDE_CMD': f'{sys.executable} {FAKE_WORKER}',
               'MARIO_CLEF_PROTOCOL': 'separate'}
        env.update(extra)
        return patch.dict(os.environ, env)

    def test_clef_policy_decides_through_the_local_worker(self):
        with self.fake_worker_env():
            backend = make_backend('clef')
        self.addCleanup(backend.close)
        self.assertIsInstance(backend, ClefLocalBackend)
        result = backend.decide(crops())
        self.assertEqual(result['attempts'], 3)  # separate: one image per request
        for value in result['probabilities'].values():
            self.assertAlmostEqual(value, .11)  # fake worker, one image -> 0.11
        self.assertEqual(result['cost_usd'], .0)
        self.assertEqual(result['usage'], {'input_tokens': 0, 'output_tokens': 0})

    def test_jev_policy_still_selects_the_cloud_backend(self):
        with patch.dict(os.environ, {k: v for k, v in os.environ.items() if k != 'DECISION_BACKEND'}, clear=True):
            backend = make_backend('jev')
        self.assertIsInstance(backend, JevBackend)

    def test_clef_policy_wins_over_a_jev_environment(self):
        with self.fake_worker_env(DECISION_BACKEND='jev'):
            self.assertIsInstance(make_backend('clef'), ClefLocalBackend)

    def test_decision_backend_env_keeps_the_task5_startup(self):
        # DECISION_BACKEND=clef with policy=jev is the task-5 command line.
        with self.fake_worker_env(DECISION_BACKEND='clef'):
            self.assertIsInstance(make_backend('jev'), ClefLocalBackend)

    def test_non_model_policies_need_no_backend(self):
        for policy in ('run', 'random', 'truth'):
            with self.assertRaises(DecisionError):
                make_backend(policy)

    def test_unknown_decision_backend_is_rejected(self):
        with patch.dict(os.environ, {'DECISION_BACKEND': 'bogus'}):
            with self.assertRaises(DecisionError):
                make_backend('jev')


if __name__ == '__main__':
    unittest.main()

