"""Run the drawing game on loopback. Credentials stay in the server process."""

import argparse
import base64
import binascii
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading

from backends import DecisionError, MAX_IMAGE_BYTES, TARGETS, build_questions, make_backend, normalize_image

STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
DIRECTORY = Path(__file__).resolve().parent


class GameServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, backend):
        super().__init__(address, Handler)
        self.backend = backend
        self.deciding = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def send_bytes(self, status, data, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, status, data):
        self.send_bytes(status, json.dumps(data, ensure_ascii=False, allow_nan=False).encode(), "application/json")

    def valid_host(self):
        port = self.server.server_address[1]
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def do_GET(self):
        if not self.valid_host():
            self.send_json(403, {"error": "请使用本机地址访问。"})
            return
        if self.path == "/api/config":
            self.send_json(200, {"provider": self.server.backend.provider, "model": self.server.backend.model,
                                 "cloud": self.server.backend.provider == "TypeSafe Jev",
                                 "targets": {key: value[0] for key, value in TARGETS.items()}})
        elif self.path in STATIC:
            filename, mime = STATIC[self.path]
            self.send_bytes(200, (DIRECTORY / filename).read_bytes(), mime)
        else:
            self.send_json(404, {"error": "页面不存在。"})

    def do_POST(self):
        if not self.valid_host() or self.headers.get("Origin") != "http://" + self.headers.get("Host", ""):
            self.send_json(403, {"error": "只接受当前网页发出的请求。"})
            return
        if self.path not in {"/api/normalize", "/api/decide"}:
            self.send_json(404, {"error": "接口不存在。"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            limit = MAX_IMAGE_BYTES if self.path == "/api/normalize" else 24 * 1024 * 1024
            if not 0 < length <= limit:
                self.send_json(413, {"error": "图片或请求过大。"})
                return
            self.connection.settimeout(15)
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("请求不完整。")
            if self.path == "/api/normalize":
                image = normalize_image(body)
                self.send_json(200, {"image": "data:image/png;base64," + base64.b64encode(image).decode()})
                return
            payload = json.loads(body)
            if not isinstance(payload, dict) or set(payload) != {"image", "target"}:
                raise ValueError("请求只能包含图片和目标。")
            questions = build_questions(payload["target"])
            image = normalize_image(base64.b64decode(payload["image"], validate=True))
            if not self.server.deciding.acquire(blocking=False):
                self.send_json(409, {"error": "已有一次判断进行中，请等待完成。"})
                return
            try:
                result = self.server.backend.decide(image, questions)
            finally:
                self.server.deciding.release()
            self.send_json(200, result)
        except DecisionError as error:
            self.send_json(502, {"error": str(error)})
        except (ValueError, TypeError, KeyError, binascii.Error):
            self.send_json(400, {"error": "图片或请求无效。请选择静态 PNG/JPEG，文件不超过 16 MiB，像素不超过 2500 万。"})
        except TimeoutError:
            self.send_json(408, {"error": "读取请求超时，请重新提交。"})
        except Exception:
            self.send_json(500, {"error": "本地服务发生错误，本次未显示结果。"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        backend = make_backend()
    except ValueError as error:
        parser.error(str(error))
    with GameServer(("127.0.0.1", args.port), backend) as server:
        print(f"涂鸦侦探 http://127.0.0.1:{args.port} ({backend.provider}, {backend.model})", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
