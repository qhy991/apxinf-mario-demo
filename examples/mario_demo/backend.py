"""Server-side Jev decisions with a persistent, process-safe 400-attempt limit."""
from __future__ import annotations

import base64
import fcntl
import io
import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request
import uuid
from typing import Protocol

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'drawing_game'))
from backends import DecisionError, NoRedirect, checked_result, read_api_key
sys.path.pop(0)

ROOT = Path(__file__).resolve().parents[2]
LIMIT = 400
QUESTIONS = {
    'enemy': ('Close-up of the area just ahead of Mario in a Super Mario Bros. level:',
              'Is there an enemy (a brown Goomba or a Koopa) in this picture?'),
    'obstacle': ('Close-up of the space just ahead of Mario in a Super Mario Bros. level, at the height of his body:',
                 'Is there a solid obstacle (a pipe, a block or a step) in this picture?'),
    'gap': ('Close-up of the ground in a Super Mario Bros. level:',
            'Is the brick floor in this picture interrupted by a gap?'),
}


class DecisionBackend(Protocol):
    def decide(self, crops: dict, tag: str = 'interactive') -> dict: ...


class Ledger:
    def __init__(self, path: Path | None = None):
        self.path = path or Path(os.environ.get('MARIO_API_LEDGER', ROOT / 'devlocal/mario-demo/api-ledger.jsonl'))
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _access(self, record=None):
        with self.path.open('a+') as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            rows = [json.loads(line) for line in f if line.strip()]
            if record:
                if record['event'] == 'attempt' and sum(r['event'] == 'attempt' for r in rows) >= LIMIT:
                    raise DecisionError('已达到本轮 400 次 HTTP 尝试上限，包括重试。')
                f.seek(0, 2)
                f.write(json.dumps(record, ensure_ascii=False, allow_nan=False)+'\n')
                f.flush()
                os.fsync(f.fileno())
                rows.append(record)
            return rows

    def append(self, event, **fields):
        return self._access(dict(event=event, timestamp=time.time(), **fields))

    def stats(self):
        rows = self._access()
        attempts = [r for r in rows if r['event'] == 'attempt']
        results = [r for r in rows if r['event'] == 'result']
        tokens = sum(r.get('input_tokens', 0) for r in results)
        return dict(attempts=len(attempts), limit=LIMIT, input_tokens=tokens,
                    output_tokens=sum(r.get('output_tokens', 0) for r in results),
                    cost_usd=tokens*.042/1_000_000,
                    errors=sum(r.get('status') != 200 for r in results),
                    unresolved_attempts=len(attempts)-len(results))


def make_payload(crops):
    assets, questions = {}, {}
    for name, (scene, question) in QUESTIONS.items():
        data = crops[name]['png']
        with Image.open(io.BytesIO(data)) as image:
            if image.format != 'PNG' or not all(280 <= side <= 1568 for side in image.size):
                raise ValueError('Mario crops must be PNG images with each side between 280 and 1568 pixels.')
        if len(data) > 16*1024*1024:
            raise ValueError('Crop exceeds the image byte limit.')
        reference = str(uuid.uuid4())
        assets[reference] = dict(type='image', format='png', data_base64=base64.b64encode(data).decode())
        questions[name] = dict(type='noul', instructions=f'{scene} {reference}\n{question}')
    return dict(model='jev-1.14.0', state='Answer each question using only its accompanying picture.',
                assets=assets, questions=questions)


class JevBackend:
    def __init__(self, ledger: Ledger | None = None):
        self.ledger = ledger or Ledger()

    def decide(self, crops, tag='interactive'):
        result = self.ask(make_payload(crops), tag)
        return dict(probabilities={k: v['noul'] for k, v in result['answers'].items()},
                    **{k: v for k, v in result.items() if k != 'answers'})

    def ask(self, payload, tag):
        body = json.dumps(payload).encode()
        if len(body) > 32*1024*1024:
            raise DecisionError('图片请求超过 32 MiB。')
        key = read_api_key()
        started = time.perf_counter()
        for retry in range(4):
            attempt = str(uuid.uuid4())
            self.ledger.append('attempt', id=attempt, tag=tag, model='jev-1.14.0', retry=retry)
            request = urllib.request.Request('https://api.typesafe.ai/v1/systemone', data=body, headers={
                'Content-Type': 'application/json', 'Authorization': 'Bearer '+key,
                'TypeSafe-Danger-Zone-Images': 'true'})
            tick = time.perf_counter()
            try:
                with urllib.request.build_opener(NoRedirect()).open(request, timeout=45) as response:
                    raw = response.read(2*1024*1024+1)
                    if len(raw) > 2*1024*1024:
                        raise ValueError('Response too large')
                    parsed = json.loads(raw)
                usage = parsed.get('usage', {}) if isinstance(parsed, dict) else {}
                counts = {k: v for k, v in usage.items() if k in ('input_tokens', 'output_tokens') and type(v) is int and v >= 0}
                self.ledger.append('result', id=attempt, tag=tag, status=200,
                                   latency_ms=(time.perf_counter()-tick)*1000, **counts)
                result = checked_result(parsed, payload['questions'])
                if result['model'] != 'jev-1.14.0':
                    raise DecisionError('服务返回的模型版本与固定版本不符，已停止。')
                return dict(answers=result['answers'],
                            model=result['model'], usage=result['usage'], attempts=retry+1,
                            latency_ms=(time.perf_counter()-started)*1000,
                            cost_usd=result['usage']['input_tokens']*.042/1_000_000)
            except urllib.error.HTTPError as error:
                status = error.code
                retry_after = error.headers.get('Retry-After', '')
                self.ledger.append('result', id=attempt, tag=tag, status=status,
                                   latency_ms=(time.perf_counter()-tick)*1000)
                if status in (429, 529) and retry < 3:
                    try:
                        delay = float(retry_after)
                    except ValueError:
                        delay = 2**(retry+1)
                    time.sleep(min(30, max(1, delay)))
                    continue
                raise DecisionError(f'Jev 返回 HTTP {status}，本次未推进游戏。') from None
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                self.ledger.append('result', id=attempt, tag=tag, status='transport_error',
                                   latency_ms=(time.perf_counter()-tick)*1000)
                raise DecisionError('Jev 网络连接失败或超时，未自动重试或推进游戏。') from None
            except (ValueError, UnicodeError):
                raise DecisionError('Jev 返回无法解析的数据，已停止；请查看未完成尝试计数。') from None
        raise DecisionError('Jev 重试次数已耗尽。')


def make_backend(policy='jev'):
    """Pick the decision backend for a policy.

    ``clef`` is the local ApxInf path and always wins; ``jev`` stays the cloud
    path, except that ``DECISION_BACKEND=clef`` keeps the task-5 startup command
    working (a jev-typed session served by the local worker).
    """
    if policy not in ('jev', 'clef'):
        raise DecisionError('只有 jev / clef 策略需要决策后端。')
    provider = 'clef' if policy == 'clef' else os.environ.get('DECISION_BACKEND', 'jev').strip().lower()
    if provider == 'clef':
        from clef_local import ClefLocalBackend
        return ClefLocalBackend()
    if provider != 'jev':
        raise DecisionError('未知的 DECISION_BACKEND；只支持 jev（云端）或 clef（本地 ApxInf）。')
    return JevBackend()


class WarmupBackend:
    provider = 'TypeSafe Jev'
    model = 'jev-1.14.0'

    def __init__(self):
        self.client = JevBackend()

    def decide(self, image_bytes, questions):
        reference = str(uuid.uuid4())
        result = self.client.ask(dict(model=self.model, state={'image': reference}, questions=questions,
                                     assets={reference: dict(type='image', format='png', data_base64=base64.b64encode(image_bytes).decode())}), 'warmup')
        return dict(provider=self.provider, model=result['model'], answers=result['answers'], usage=result['usage'],
                    latency_ms=result['latency_ms'], estimated_input_cost_usd=result['cost_usd'], capabilities={'box': True})
