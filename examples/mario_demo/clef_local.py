"""Local ApxInf Clef decision backend for the Mario demo.

Talks JSONL over stdin/stdout to one resident ApxInf decision process
(``clef-decide-server``, which this repository's ``run.sh`` builds). No cloud
traffic and no credentials: the three crops never leave the machine.

Request shape::

    {"id": 1, "state": "...", "questions": {"enemy": {"type": "noul",
     "instructions": "..."}}, "images": ["<base64 png>", ...]}

Response shape::

    {"id": 1, "answers": {"enemy": {"type": "noul", "noul": 0.42}},
     "latency_ms": 2710.5}

Protocols
---------
``joint``     one request with the three crops and the three questions (cheapest,
              but every question sees all three pictures).
``separate``  three requests, one crop and one question each; this keeps the
              demo's "each question only sees its own crop" semantics.
``single``    one wide merged crop with all three questions in one request: the
              configuration behind the headline benchmark numbers (the bridge
              adds the ``all`` crop when ``MARIO_VISION_MODE=single``; the
              ``mario_bench.py`` harness does it from the profile).

Symmetric-warm knobs (both campaign arms get identical values)
--------------------------------------------------------------
``MARIO_CLEF_WARM_START=1``
    Call ``_ensure_started()`` in ``ClefLocalBackend.__init__`` — i.e. at
    ``Session.reset`` — instead of on the first ask. Steps keep their existing
    ``latency_ms`` semantics on both arms.

``APXINF_DECIDE_TIMING_FILE=<path>``
    Side channel for the campaign: on close the worker best-effort writes a
    JSON file ``{"schema": "mario-clef-timing/1", ...}`` containing
    ``spawn_ms`` (process spawn → ready line), ``ready_ms`` (reset → ready),
    ``first_response_ms`` (reset → first decision response) and the epoch
    timestamps behind them. Unset → no file, no behaviour change.
"""

from __future__ import annotations

import base64
import json
import os
import queue
import select
import shlex
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:  # In the demo this is the shared error type imported by server.py.
    from backend import DecisionError
except Exception:  # Local unit tests import this module without PIL / drawing_game.
    class DecisionError(Exception):
        """An error whose message is safe to show in the browser."""


ORDER = ('enemy', 'obstacle', 'gap')
JOINT = 'joint'
SEPARATE = 'separate'
SINGLE = 'single'  # one wide crop, three questions in one request
DEFAULT_STATE = 'Answer each question using only the picture it refers to.'
DEFAULT_TIMEOUT = float(os.environ.get('APXINF_DECIDE_TIMEOUT', '180'))
LOAD_TIMEOUT = float(os.environ.get('APXINF_LOAD_TIMEOUT', '600'))


class ClefLocalWorker:
    """Owns one resident decision process and speaks one JSON line per request."""

    def __init__(self, command=None, timeout=DEFAULT_TIMEOUT, env=None):
        raw = command if command is not None else os.environ.get('APXINF_DECIDE_CMD', '')
        if not raw:
            raise DecisionError('缺少 APXINF_DECIDE_CMD：请指定本地 ApxInf 决策进程的命令行。')
        self.command = shlex.split(raw) if isinstance(raw, str) else list(raw)
        self.timeout = timeout
        self.env = dict(env) if env else None
        self.proc = None
        self.request_id = 0
        # Concurrent-dispatch support (relay leg: request-level parallelism).
        # The reader thread is the ONLY consumer of proc.stdout and demuxes
        # responses by `id`, so several ask() callers can share one resident
        # process without cross-wiring replies; the old single-caller
        # write-wait-read behaviour is preserved when only one ask is in flight.
        self._start_lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._pending = {}
        self._reader = None
        # Spawn/ready side channel (symmetric-warm campaign). `APXINF_DECIDE_TIMING_FILE`
        # names a JSON file the worker writes best-effort on close; unset → no
        # file and no behaviour change (tests, Jev). Epochs are wall-clock
        # seconds so a reader can pair them with its own clock.
        self._timing_path = os.environ.get('APXINF_DECIDE_TIMING_FILE')
        # The worker is built inside ClefLocalBackend.__init__, which runs in
        # Session.reset; this is therefore the campaign's "reset" reference.
        self._session_epoch = time.time()
        self._spawn_epoch = None
        self._ready_epoch = None
        self._first_response_epoch = None
        self._spawn_ms = None
        self._ready_info = None
        self._timing_written = False

    # -- process lifetime -------------------------------------------------
    def _ensure_started(self):
        if self.proc is not None and self.proc.poll() is None:
            return
        child_env = None
        if self.env:
            child_env = dict(os.environ)
            child_env.update(self.env)
        # Worker diagnostics (proxy retries, decide-server load errors) are lost
        # with DEVNULL; APXINF_WORKER_STDERR redirects them to a log file for the
        # live demo / auto runs. Unset keeps the previous behaviour (tests, Jev).
        stderr_target = subprocess.DEVNULL
        stderr_log = os.environ.get('APXINF_WORKER_STDERR')
        if stderr_log:
            stderr_target = open(stderr_log, 'ab', buffering=0)
        self.proc = subprocess.Popen(
            self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=stderr_target, text=True, bufsize=1, env=child_env,
        )
        self._spawn_epoch = time.time()
        spawn_started = time.perf_counter()
        line = self._readline(LOAD_TIMEOUT, starting=True)
        try:
            ready = json.loads(line)
        except ValueError:
            self.close()
            raise DecisionError('ApxInf 决策进程启动输出不是 JSON。') from None
        if not isinstance(ready, dict) or ready.get('type') != 'ready':
            self.close()
            detail = ready.get('error') if isinstance(ready, dict) else None
            raise DecisionError('ApxInf 决策进程未就绪。' + (f' {detail}' if detail else ''))
        self._ready_epoch = time.time()
        # spawn_ms = process spawn → ready line (load + the server's own
        # pre-ready warm). ready_ms = Session.reset (worker construction) →
        # ready line, so with MARIO_CLEF_WARM_START it is reset→ready and
        # without it also includes the idle gap to the first ask.
        self._spawn_ms = (time.perf_counter() - spawn_started) * 1000
        self._ready_info = {key: ready[key] for key in
                            ('type', 'model', 'variant', 'load_ms', 'warm_ms',
                             'codes_verified') if key in ready}
        self.model = ready.get('model') if isinstance(ready.get('model'), str) else 'clef'
        self.variant = ready.get('variant') if isinstance(ready.get('variant'), str) else 'auto'
        # From here on the dedicated reader owns stdout; responses are routed
        # to per-request queues by id.
        self._reader = threading.Thread(
            target=self._reader_loop, name='decide-reader', daemon=True)
        self._reader.start()
        return None

    def _reader_loop(self):
        """Single stdout consumer: demultiplex responses by request id."""
        try:
            for line in self.proc.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    response = json.loads(line)
                except ValueError:
                    self._fail_pending('ApxInf 决策进程返回了无法解析的数据。')
                    return
                if self._first_response_epoch is None:
                    # First decision response after spawn/reset: the campaign's
                    # first-click guard reads this from the timing file.
                    self._first_response_epoch = time.time()
                pending = self._pending.pop(response.get('id'), None)
                if pending is not None:
                    pending.put(response)
        except Exception as error:  # stream closed / process gone
            self._fail_pending(f'ApxInf 决策进程读取出错：{error}')

    def _fail_pending(self, message):
        for pending in list(self._pending.values()):
            try:
                pending.put_nowait({'__error__': message})
            except queue.Full:
                pass
        self._pending.clear()

    def _readline(self, timeout, starting=False):
        stream = self.proc.stdout
        ready, _, _ = select.select([stream], [], [], timeout)
        if not ready:
            self.close()
            stage = '启动（加载模型）' if starting else '响应'
            raise DecisionError(f'ApxInf 决策进程{stage}超时（{timeout:.0f} 秒）。')
        line = stream.readline()
        if line == '':
            code = self.proc.wait()
            self.close()
            raise DecisionError(f'ApxInf 决策进程在响应前退出（状态码 {code}）。')
        return line

    def close(self):
        proc, self.proc = self.proc, None
        if proc is None:
            self._write_timing()
            return
        try:
            if proc.poll() is None:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
                proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            proc.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        finally:
            for stream in (proc.stdin, proc.stdout):
                try:
                    stream.close()
                except OSError:
                    pass
        self._fail_pending('ApxInf 决策进程已停止。')
        if self._reader is not None and self._reader is not threading.current_thread():
            self._reader.join(timeout=1)
        self._reader = None
        self._write_timing()

    # -- symmetric-warm hooks ---------------------------------------------
    def start(self):
        """Spawn the resident process now (instead of on the first ask).

        Called by ClefLocalBackend when ``MARIO_CLEF_WARM_START`` is set, i.e.
        at Session.reset; the campaign sets the flag identically on both arms.
        """
        with self._start_lock:
            self._ensure_started()

    def _write_timing(self):
        """Best-effort side-channel write (never raises).

        Format: ``{"schema": "mario-clef-timing/1", ...}`` with ``spawn_ms``
        (process spawn → ready line), ``ready_ms`` (Session.reset → ready
        line), the three epoch timestamps and ``first_response_*`` for the
        first-click guard. Written atomically (tmp + rename) on close.
        """
        path = self._timing_path
        if not path or self._timing_written:
            return
        self._timing_written = True
        session, spawn, ready, first = (
            self._session_epoch, self._spawn_epoch,
            self._ready_epoch, self._first_response_epoch)

        def gap(later, earlier):
            return round((later - earlier) * 1000, 3) if later and earlier else None

        payload = {
            'schema': 'mario-clef-timing/1',
            'command': list(self.command),
            'session_epoch_s': session,
            'spawn_epoch_s': spawn,
            'ready_epoch_s': ready,
            'first_response_epoch_s': first,
            'close_epoch_s': time.time(),
            'spawn_ms': gap(ready, spawn),          # spawn → ready
            'ready_ms': gap(ready, session),        # reset → ready
            'first_response_ms': gap(first, session),  # reset → first response
            'first_ask_ms': gap(first, ready),      # ready → first response
            'ready': self._ready_info,
        }
        try:
            target = Path(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.tmp')
            temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n')
            os.replace(temporary, target)
        except OSError:
            pass

    # -- one request ------------------------------------------------------
    def ask(self, questions, images, state=DEFAULT_STATE):
        with self._start_lock:
            self._ensure_started()
        pending = queue.Queue(maxsize=1)
        with self._write_lock:
            self.request_id += 1
            request_id = self.request_id
            self._pending[request_id] = pending
            request = {
                'id': request_id,
                'state': state,
                'questions': questions,
                'images': [base64.b64encode(image).decode('ascii') for image in images],
            }
            started = time.perf_counter()
            try:
                self.proc.stdin.write(json.dumps(request, ensure_ascii=False) + '\n')
                self.proc.stdin.flush()
            except (BrokenPipeError, OSError):
                self._pending.pop(request_id, None)
                self.close()
                raise DecisionError('ApxInf 决策进程不可写，已停止本步。') from None
        try:
            response = pending.get(timeout=self.timeout)
        except queue.Empty:
            self._pending.pop(request_id, None)
            self.close()
            raise DecisionError(f'ApxInf 决策进程响应超时（{self.timeout:.0f} 秒）。') from None
        elapsed = (time.perf_counter() - started) * 1000
        if isinstance(response, dict) and '__error__' in response:
            raise DecisionError(str(response['__error__']))
        if not isinstance(response, dict) or response.get('id') != request_id:
            raise DecisionError('ApxInf 决策进程响应与请求不匹配。')
        if 'error' in response:
            raise DecisionError('ApxInf 决策失败：' + str(response['error'])[:200])
        return response, elapsed


class ClefLocalBackend:
    """Implements the demo's ``DecisionBackend`` contract against ApxInf Clef."""

    provider = 'ApxInf Metal'
    model = 'clef-flash-4gb-local'

    def __init__(self, worker=None, protocol=None, questions=None):
        self.protocol = (protocol or os.environ.get('MARIO_CLEF_PROTOCOL', SEPARATE)).strip().lower()
        if self.protocol not in (JOINT, SEPARATE, SINGLE):
            raise DecisionError('MARIO_CLEF_PROTOCOL 只能是 joint、separate 或 single。')
        self.worker = worker or ClefLocalWorker()
        self.questions = questions if questions is not None else _demo_questions()
        # Assigned before any start so both arms report the same model/variant
        # in steps.json (the lazy path never refreshed these either).
        self.model = getattr(self.worker, 'model', 'clef')
        self.variant = getattr(self.worker, 'variant', 'auto')
        # Symmetric warm start: spawn the resident server at Session.reset
        # instead of on the first ask. The campaign sets
        # MARIO_CLEF_WARM_START identically on both arms, so this moves work
        # across the reset boundary without giving either arm more of it.
        if _env_flag('MARIO_CLEF_WARM_START'):
            starter = getattr(self.worker, 'start', None)
            if starter is None:
                raise DecisionError('MARIO_CLEF_WARM_START 需要支持 start() 的 worker。')
            try:
                starter()
            except DecisionError:
                self.close()
                raise

    def _instructions(self, scene, question, index, count):
        if self.protocol == JOINT and count > 1:
            return f'{scene}\nThis question refers to image {index + 1} of {count}.\n{question}'
        return f'{scene}\n{question}'

    def decide(self, crops, tag='interactive'):
        names = [name for name in ORDER if name in crops]
        if not names:
            raise DecisionError('没有可用于决策的裁图。')
        missing = [name for name in names if name not in self.questions]
        if missing:
            raise DecisionError('缺少题面：' + ', '.join(missing))
        started = time.perf_counter()
        questions = {
            name: {
                'type': 'noul',
                'instructions': self._instructions(
                    self.questions[name][0], self.questions[name][1],
                    ORDER.index(name), len(names)),
            }
            for name in names
        }
        probabilities = {}
        latency_ms = 0.0
        requests = 0
        if self.protocol == SINGLE:
            crop = crops.get('all')
            if crop is None:
                raise DecisionError('single 模式缺少合并裁图 all（设置 MARIO_VISION_MODE=single）。')
            response, elapsed = self.worker.ask(questions, [crop['png']])
            answers = response.get('answers') or {}
            for name in names:
                probabilities[name] = _noul(answers, name)
            latency_ms, requests = elapsed, 1
        elif self.protocol == JOINT:
            payload_questions = {name: questions[name] for name in names}
            response, elapsed = self.worker.ask(
                payload_questions, [crops[name]['png'] for name in names])
            answers = response.get('answers') or {}
            for name in names:
                probabilities[name] = _noul(answers, name)
            latency_ms, requests = elapsed, 1
        else:
            parallel = os.environ.get('MARIO_CLEF_PARALLEL', '').strip().lower() in (
                '1', 'true', 'yes')
            if parallel:
                # Request-level parallelism (relay leg): the 3 questions are
                # independent, so dispatch them together against the one
                # resident process (the hardened worker demuxes replies by
                # id). Real overlap additionally needs a decide-server built
                # with --concurrency 3; against the default single-threaded
                # server the requests only pipeline at its stdin loop.
                with ThreadPoolExecutor(max_workers=len(names)) as pool:
                    futures = {
                        name: pool.submit(
                            self.worker.ask, {name: questions[name]},
                            [crops[name]['png']])
                        for name in names
                    }
                    replies = {name: futures[name].result() for name in names}
                for name in names:
                    response, elapsed = replies[name]
                    probabilities[name] = _noul(response.get('answers') or {}, name)
                    latency_ms += elapsed
                    requests += 1
                # The demo's decision latency is the wall the player waits,
                # not the sum of request times that now overlap.
                latency_ms = (time.perf_counter() - started) * 1000
            else:
                for name in names:
                    response, elapsed = self.worker.ask({name: questions[name]}, [crops[name]['png']])
                    probabilities[name] = _noul(response.get('answers') or {}, name)
                    latency_ms += elapsed
                    requests += 1
        return {
            'probabilities': probabilities,
            'model': self.model,
            'variant': self.variant,
            'provider': self.provider,
            'protocol': self.protocol,
            'attempts': requests,
            'latency_ms': latency_ms,
            'totals_ms': (time.perf_counter() - started) * 1000,
            'usage': {'input_tokens': 0, 'output_tokens': 0},
            'cost_usd': 0.0,
        }

    def close(self):
        self.worker.close()


def _env_flag(name):
    return os.environ.get(name, '').strip().lower() in ('1', 'true', 'yes')


def _noul(answers, name):
    answer = answers.get(name)
    if not isinstance(answer, dict) or answer.get('type') != 'noul':
        raise DecisionError(f'缺少问题 {name} 的 noul 回答。')
    value = answer.get('noul')
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0.0 <= value <= 1.0:
        raise DecisionError(f'问题 {name} 的概率无效。')
    return float(value)


def _demo_questions():
    """The Mario demo's three Noul questions, without importing PIL or the server."""
    try:
        from backend import QUESTIONS  # noqa: PLC0415  (same directory in the demo)
    except Exception:
        return {}
    return {name: (scene, question) for name, (scene, question) in QUESTIONS.items()}
