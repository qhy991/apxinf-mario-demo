"""Check HTTP boundaries without an emulator, credentials, or API calls."""

import http.client
import json
import threading
import unittest

from backend import DecisionError
from server import GameServer


class FakeSession:
    def __init__(self):
        self.policy = "jev"
        self.steps = 0
        self.closed = False

    def snapshot(self):
        return {"policy": self.policy, "decisions": self.steps, "meta": {"done": False}}

    def reset(self, policy="jev", seed=0):
        self.policy = policy
        self.steps = 0
        return self.snapshot()

    def step(self):
        self.steps += 1
        return self.snapshot()

    def close(self):
        self.closed = True


class FakeBackend:
    provider = "TypeSafe Jev"
    model = "jev-1.14.0"

    def decide(self, *_args):
        raise AssertionError("No inference is allowed in web tests")


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = FakeSession()
        cls.server = GameServer(("127.0.0.1", 0), cls.session, FakeBackend())
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.host = "127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        assert cls.session.closed

    def request(self, path, payload=None, origin=None, host=None):
        client = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        headers = {"Host": host or self.host}
        method = "GET" if payload is None else "POST"
        if payload is not None:
            headers.update({"Origin": origin or "http://" + self.host, "Content-Type": "application/json"})
        client.request(method, path, body=json.dumps(payload) if payload is not None else None, headers=headers)
        response = client.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        client.close()
        return result

    def test_page_load_does_not_step(self):
        before = self.session.steps
        status, headers, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn("马里奥".encode(), body)
        self.assertIn("frame-ancestors 'self'", headers["Content-Security-Policy"])
        self.assertEqual(self.request("/api/mario/state")[0], 200)
        self.assertEqual(self.session.steps, before)

    def test_page_offers_the_local_clef_policy(self):
        status, _, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn('<option value="clef">ApxInf Clef 本地</option>'.encode(), body)
        self.assertIn(b'id="backend-title"', body)
        self.assertIn(b'id="price-note"', body)

    def test_clef_reset_is_accepted(self):
        result = self.request("/api/mario/reset", {"policy": "clef", "seed": 2})
        self.assertEqual(result[0], 200)
        self.assertEqual(json.loads(result[2])["policy"], "clef")
        # The fake session counts steps for every policy, so a step must still work.
        self.assertEqual(json.loads(self.request("/api/mario/step", {})[2])["decisions"], 1)
        self.session.policy = "jev"

    def test_warmup_routes_remain_available(self):
        for path in ["/warmup/", "/app.js", "/style.css", "/api/config"]:
            self.assertEqual(self.request(path)[0], 200)
        for path in ["/mario/app.js", "/mario/style.css"]:
            self.assertEqual(self.request(path)[0], 200)
        self.assertEqual(self.request("/../AGENTS.md")[0], 404)

    def test_host_and_origin_block_remote_requests(self):
        self.assertEqual(self.request("/", host="evil.example")[0], 403)
        self.assertEqual(self.request("/api/mario/step", {}, origin="https://evil.example")[0], 403)

    def test_explicit_reset_and_step(self):
        result = self.request("/api/mario/reset", {"policy": "truth", "seed": 2})
        self.assertEqual(result[0], 200)
        self.assertEqual(json.loads(result[2])["policy"], "truth")
        result = self.request("/api/mario/step", {})
        self.assertEqual(json.loads(result[2])["decisions"], 1)

    def test_invalid_reset_is_rejected_before_mutation(self):
        for payload in [{"policy": "d3", "seed": 0}, {"policy": "jev", "seed": True},
                        {"policy": "jev", "seed": -1}, {"policy": "jev", "seed": 0, "extra": 1}, []]:
            self.assertEqual(self.request("/api/mario/reset", payload)[0], 400)
        self.assertEqual(self.request("/api/mario/step", {"extra": 1})[0], 400)
        self.assertEqual(self.request("/api/mario/reset", {"policy": "jev", "seed": 0, "large": "x" * 5000})[0], 413)

    def test_busy_session_cannot_be_reset_or_stepped(self):
        self.server.mario_lock.acquire()
        try:
            for path, payload in [("/api/mario/state", None), ("/api/mario/step", {}),
                                  ("/api/mario/reset", {"policy": "run", "seed": 0})]:
                self.assertEqual(self.request(path, payload)[0], 409)
        finally:
            self.server.mario_lock.release()

    def test_decision_error_reason_reaches_the_page(self):
        # DecisionError messages are written to be safe for the browser; a missing
        # or unready local worker must be diagnosable from the page instead of the
        # opaque "本步未完成" wording that real-auto-007 hit.
        previous = self.session.step
        def fail():
            raise DecisionError('ApxInf 决策进程未就绪（worker 启动失败）')
        self.session.step = fail
        try:
            status, _, body = self.request("/api/mario/step", {})
            self.assertEqual(status, 502)
            self.assertIn('ApxInf 决策进程未就绪'.encode(), body)
        finally:
            self.session.step = previous

    def test_internal_error_does_not_echo_secrets(self):
        previous = self.session.step
        def fail():
            raise RuntimeError("synthetic-private-token")
        self.session.step = fail
        try:
            status, _, body = self.request("/api/mario/step", {})
            self.assertEqual(status, 502)
            self.assertNotIn(b"synthetic-private-token", body)
        finally:
            self.session.step = previous


if __name__ == "__main__":
    unittest.main()
