"""Deterministic fake worker for clef_local unit tests.

Prints one ready line, then answers every request with probabilities derived
from the number of images so tests can assert which protocol was used.
FAKE_MODE=crash exits without answering; FAKE_MODE=garbage prints non-JSON;
FAKE_MODE=slow sleeps longer than the test timeout.
"""
import json
import os
import sys
import time

MODE = os.environ.get('FAKE_MODE', '')
# Optional constant probability (0..1) so a smoke run can exercise both
# sides of the demo's 0.5 jump threshold; unset keeps the test values.
NOUL = os.environ.get('FAKE_NOUL', '')
print(json.dumps({'type': 'ready', 'model': 'fake-clef', 'variant': 'auto'}), flush=True)

for line in sys.stdin:
    request = json.loads(line)
    if MODE == 'crash':
        sys.exit(3)
    if MODE == 'garbage':
        print('this is not json', flush=True)
        continue
    if MODE == 'slow':
        time.sleep(30)
    images = request.get('images') or []
    questions = request.get('questions') or {}
    answers = {}
    for index, name in enumerate(questions):
        # One image -> 0.31.., three images -> 0.61.., so tests can tell them apart.
        value = float(NOUL) if NOUL else round(0.01 * len(images) + 0.1 * len(images) + 0.01 * index, 4)
        answers[name] = {'type': 'noul', 'noul': min(max(value, 0.0), 1.0)}
    print(json.dumps({'id': request.get('id'), 'answers': answers, 'latency_ms': 1.0}), flush=True)
