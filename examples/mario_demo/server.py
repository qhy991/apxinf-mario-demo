"""Serve Mario and the unchanged drawing warmup on loopback."""

import argparse
import importlib.util
import json
from pathlib import Path
import sys
import threading
import traceback
from http.server import ThreadingHTTPServer

DIRECTORY = Path(__file__).resolve().parent
DRAWING = DIRECTORY.parent / "drawing_game"
sys.path.insert(0, str(DRAWING))
_spec = importlib.util.spec_from_file_location("drawing_http", DRAWING / "server.py")
drawing_http = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(drawing_http)
sys.path.pop(0)

STATIC = {
    "/": (DIRECTORY / "index.html", "text/html"),
    "/mario/app.js": (DIRECTORY / "app.js", "text/javascript"),
    "/mario/style.css": (DIRECTORY / "style.css", "text/css"),
    "/warmup/": (DRAWING / "index.html", "text/html"),
}
POLICIES = {"jev", "clef", "truth", "run", "random"}


def error_message(error):
    """Browser-safe text for a failed step.

    ``DecisionError`` messages are written to be safe to show in the page (see
    backend.py / clef_local.py); anything else keeps the generic wording so an
    unexpected failure cannot leak configuration or credentials.
    """
    try:
        from backend import DecisionError
    except Exception:  # pragma: no cover - the module is always importable here
        DecisionError = ()
    if isinstance(error, DecisionError):
        return '本步未完成：' + str(error)
    return '本步未完成，自动运行已暂停。请检查服务端配置和 API 预算后重试。'


class GameServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, session, drawing_backend):
        super().__init__(address, Handler)
        self.session = session
        self.backend = drawing_backend
        self.deciding = threading.Lock()
        self.mario_lock = threading.Lock()

    def server_close(self):
        super().server_close()
        with self.mario_lock:
            self.session.close()


class Handler(drawing_http.Handler):
    def send_bytes(self, status, data, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self'; connect-src 'self'; frame-src 'self'; frame-ancestors 'self'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.valid_host():
            self.send_json(403, {"error": "请使用本机地址访问。"})
            return
        if self.path in STATIC:
            path, mime = STATIC[self.path]
            self.send_bytes(200, path.read_bytes(), mime)
        elif self.path == "/api/mario/state":
            self.mario_call(self.server.session.snapshot)
        else:
            super().do_GET()

    def mario_call(self, operation):
        if not self.server.mario_lock.acquire(blocking=False):
            self.send_json(409, {"error": "当前步骤仍在运行，请等待完成。"})
            return
        try:
            result = operation()
        except Exception as error:
            self.report_error(error)
            self.send_json(502, {"error": error_message(error)})
        else:
            self.send_json(200, result)
        finally:
            self.server.mario_lock.release()

    def report_error(self, error):
        """Keep the browser message generic, but leave the real cause in the log."""
        traceback.print_exc()
        print(f"mario step failed: {type(error).__name__}: {error}", file=sys.stderr, flush=True)

    def do_POST(self):
        if not self.path.startswith("/api/mario/"):
            super().do_POST()
            return
        if not self.valid_host() or self.headers.get("Origin") != "http://" + self.headers.get("Host", ""):
            self.send_json(403, {"error": "只接受当前网页发出的请求。"})
            return
        if self.path not in {"/api/mario/reset", "/api/mario/step"}:
            self.send_json(404, {"error": "接口不存在。"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                self.send_json(413, {"error": "请求长度无效。"})
                return
            self.connection.settimeout(15)
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("Incomplete request")
            payload = json.loads(body)
            if not isinstance(payload, dict):
                raise ValueError("Expected object")
            if self.path == "/api/mario/step":
                if payload:
                    raise ValueError("Step takes no arguments")
                self.mario_call(self.server.session.step)
            else:
                if set(payload) != {"policy", "seed"}:
                    raise ValueError("Expected policy and seed")
                policy, seed = payload["policy"], payload["seed"]
                if not isinstance(policy, str) or policy not in POLICIES or type(seed) is not int or not 0 <= seed <= 2**32 - 1:
                    raise ValueError("Invalid policy or seed")
                self.mario_call(lambda: self.server.session.reset(policy=policy, seed=seed))
        except (ValueError, TypeError):
            self.send_json(400, {"error": "请使用有效的策略和非负整数种子。"})
        except TimeoutError:
            self.send_json(408, {"error": "读取请求超时。"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    from controller import Session
    from backend import WarmupBackend
    with GameServer(("127.0.0.1", args.port), Session(), WarmupBackend()) as server:
        print(f"马里奥 · 三个视觉问题 http://127.0.0.1:{args.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
