"""One game owner. Models answer three visual questions; code executes fixed moves."""
from __future__ import annotations

import base64
import random

from backend import Ledger, make_backend
from bridge import MarioGame

POLICIES = ('run', 'random', 'truth', 'jev', 'clef')
MODEL_POLICIES = ('jev', 'clef')


def data_url(raw):
    return 'data:image/png;base64,' + base64.b64encode(raw).decode()


def choose_action(probabilities):
    return 'jump' if any(p > .5 for p in probabilities.values()) else 'run'


class Session:
    def __init__(self, policy='jev', seed=0):
        self.game = MarioGame()
        self.ledger = Ledger()
        self.reset(policy, seed)

    def reset(self, policy='jev', seed=0):
        if policy not in POLICIES or type(seed) is not int:
            raise ValueError('Invalid policy or seed')
        self.policy, self.seed = policy, seed
        self.rng = random.Random(seed)
        self.current = self.game.reset()
        self.decision_observation = self.current
        self.probabilities = None
        self.decisions = 0
        self.log = []
        self.status = '就绪。点击单步或自动后开始。'
        previous = getattr(self, 'backend', None)
        self.backend = make_backend(policy) if policy in MODEL_POLICIES else None
        if previous is not None and hasattr(previous, 'close'):
            previous.close()  # 重开会换后端；常驻 worker 进程必须先关，否则每点一次重开泄漏一个进程。
        return self.snapshot()

    def step(self, tag='interactive'):
        if self.current['meta']['done']:
            raise ValueError('Game already ended')
        if not self.current['meta']['on_ground']:
            raise ValueError('Fixed move exhausted its airborne limit; stop rather than ask on an airborne frame.')
        if self.decisions >= 200:
            raise ValueError('Reached the 200-decision episode limit; reset to start a new episode.')
        before = self.current
        labels = {k: v['label'] for k, v in before['crops'].items()}
        result = dict(latency_ms=0, usage={'input_tokens': 0, 'output_tokens': 0}, cost_usd=0, attempts=0)
        if self.policy in MODEL_POLICIES:
            result = self.backend.decide(before['crops'], tag=tag)
            probabilities = result['probabilities']
            action = choose_action(probabilities)
        elif self.policy == 'truth':
            if any(v is None for v in labels.values()):
                raise ValueError('RAM truth is unknown for this crop; oracle cannot advance.')
            probabilities = {k: float(v) for k, v in labels.items()}
            action = choose_action(probabilities)
        else:
            probabilities = None
            action = 'jump' if self.policy == 'random' and self.rng.random() < .5 else 'run'
        self.current = self.game.advance(action)
        self.decision_observation = before
        self.probabilities = probabilities
        self.decisions += 1
        self.log.append(dict(step=self.decisions, x_before=before['meta']['x'], x_after=self.current['meta']['x'],
                             action=action, probabilities=probabilities, labels=labels,
                             latency_ms=result['latency_ms'], input_tokens=result['usage']['input_tokens'],
                             output_tokens=result['usage']['output_tokens'], cost_usd=result['cost_usd'],
                             attempts=result['attempts'], done=self.current['meta']['done'], flag=self.current['meta']['flag']))
        self.status = ('到达旗杆。' if self.current['meta']['flag'] else
                       '本局结束，死因：'+str(self.current['meta']['death_cause']) if self.current['meta']['done'] else
                       f'已执行 {action}。截图和概率对应移动前 x={before["meta"]["x"]}。')
        return self.snapshot()

    def snapshot(self):
        return dict(meta=self.current['meta'], frame=data_url(self.current['frame']),
                    decision_x=self.decision_observation['meta']['x'],
                    crops={k: dict(image=data_url(v['png']), label=v['label'], rect=v['rect'])
                           for k, v in self.decision_observation['crops'].items()},
                    probabilities=self.probabilities, policy=self.policy, decisions=self.decisions,
                    log=self.log, usage=self.ledger.stats(), status=self.status)

    def close(self):
        if self.backend is not None and hasattr(self.backend, 'close'):
            self.backend.close()
        self.game.close()
