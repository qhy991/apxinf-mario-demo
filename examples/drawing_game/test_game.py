"""Offline contract checks. No provider requests or real credentials are used."""

import base64
import io
import json
import os
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request
import uuid

from PIL import Image

import backends
from server import GameServer


def png(size=(640, 480), color="red"):
    stream = io.BytesIO()
    Image.new("RGB", size, color).save(stream, format="PNG")
    return stream.getvalue()


def response(questions):
    answers = {}
    for name, question in questions.items():
        kind = question["type"]
        if kind == "noul":
            answer = {"noul": .9}
        elif kind == "box":
            answer = {"box": {"left": .1, "right": .9, "top": .2, "bottom": .8}, "confidence": .8}
        else:
            keys = list(question["criteria"]) if kind == "choice" else [str(i) for i in range(len(question["criteria"]))]
            answer = {"probabilities": {key: float(i == 0) for i, key in enumerate(keys)}, "confidence": 1}
            answer["choice" if kind == "choice" else "score"] = keys[0] if kind == "choice" else 0
        answers[name] = {"type": kind, **answer}
    return {"model": "jev-1.14.0", "answers": answers, "usage": {"input_tokens": 1000, "output_tokens": 80}}


class ImageTests(unittest.TestCase):
    def test_small_image_is_padded_and_metadata_removed(self):
        with Image.open(io.BytesIO(backends.normalize_image(png((320, 160))))) as image:
            self.assertEqual(image.size, (640, 480))
            self.assertEqual(image.getpixel((0, 0)), (255, 255, 255))
            self.assertEqual(image.getpixel((320, 240)), (255, 0, 0))
            self.assertEqual(image.getexif(), {})

    def test_exif_is_applied_before_fit(self):
        original = Image.new("RGB", (300, 600), "red")
        exif = original.getexif()
        exif[274] = 6
        stream = io.BytesIO()
        original.save(stream, format="JPEG", exif=exif)
        with Image.open(io.BytesIO(backends.normalize_image(stream.getvalue()))) as image:
            self.assertEqual(image.getpixel((320, 0)), (255, 255, 255))
            self.assertGreater(image.getpixel((0, 240))[0], 200)
            self.assertEqual(len(image.getexif()), 0)

    def test_invalid_oversize_and_animated_images_rejected(self):
        for raw in (b"not an image", b"x" * (backends.MAX_IMAGE_BYTES + 1)):
            with self.assertRaises(ValueError):
                backends.normalize_image(raw)
        stream = io.BytesIO()
        Image.new("RGB", (300, 300), "red").save(stream, format="PNG", save_all=True, append_images=[Image.new("RGB", (300, 300), "blue")])
        with self.assertRaises(ValueError):
            backends.normalize_image(stream.getvalue())


class ProviderTests(unittest.TestCase):
    @patch.dict(os.environ, {"TYPESAFE_API_KEY": "offline-test-secret"})
    def test_jev_wire_contract_and_cost(self):
        questions = backends.build_questions("house")
        with patch.object(backends, "post_json", return_value=response(questions)) as post:
            result = backends.JevBackend().decide(png(), questions)
        endpoint, payload, headers = post.call_args.args
        self.assertEqual(endpoint, "https://api.typesafe.ai/v1/systemone")
        self.assertEqual(headers["TypeSafe-Danger-Zone-Images"], "true")
        self.assertEqual(payload["model"], "jev-1.14.0")
        reference = payload["state"]["image"]
        self.assertEqual(str(uuid.UUID(reference)), reference)
        self.assertEqual(json.dumps(payload).count(reference), 2)
        self.assertEqual(base64.b64decode(payload["assets"][reference]["data_base64"]), png())
        self.assertAlmostEqual(result["estimated_input_cost_usd"], .000042)
        self.assertNotIn("offline-test-secret", json.dumps(result))

    def test_d3_omits_box_and_authorization(self):
        questions = backends.build_questions("house")
        supported = {name: value for name, value in questions.items() if value["type"] != "box"}
        with patch.object(backends, "post_json", return_value=response(supported)) as post:
            result = backends.D3Backend("http://127.0.0.1:8000/v1/systemone").decide(png(), questions)
        _, payload, headers = post.call_args.args
        self.assertEqual(headers, {})
        self.assertNotIn("location", payload["questions"])
        self.assertTrue(payload["images"][0].startswith("data:image/png;base64,"))
        self.assertFalse(result["capabilities"]["box"])
        self.assertNotIn("location", result["answers"])
        with self.assertRaises(ValueError):
            backends.D3Backend("https://example.com/v1/systemone")

    def test_provider_error_body_is_not_exposed(self):
        error = urllib.error.HTTPError("https://api.typesafe.ai", 401, "secret-response", {}, io.BytesIO(b"secret-response"))
        with patch("urllib.request.OpenerDirector.open", side_effect=error):
            with self.assertRaises(backends.DecisionError) as caught:
                backends.post_json("https://api.typesafe.ai/v1/systemone", {}, {})
        self.assertIn("401", str(caught.exception))
        self.assertNotIn("secret-response", str(caught.exception))

    def test_malformed_answer_is_rejected(self):
        questions = backends.build_questions("house")
        raw = response(questions)
        raw["answers"]["present"]["noul"] = float("nan")
        with self.assertRaises(backends.DecisionError):
            backends.checked_result(raw, questions)


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.server = GameServer(("127.0.0.1", 0), backends.JevBackend())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.origin = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def call(self, path, data=None, origin=None):
        headers = {"Origin": self.origin if origin is None else origin}
        request = urllib.request.Request(self.origin + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(request) as result:
                return result.status, result.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def test_static_files_never_include_source_or_credentials(self):
        for path in ("/backends.py", "/server.py", "/.env", "/../../.config/typesafe.env"):
            self.assertEqual(self.call(path)[0], 404)
        status, raw = self.call("/api/config")
        self.assertEqual(status, 200)
        self.assertNotIn("key", raw.decode().lower())

    def test_cross_origin_request_is_rejected_before_provider(self):
        self.assertEqual(self.call("/api/decide", b"{}", "https://example.com")[0], 403)

    def test_single_inflight_request_and_normalization(self):
        status, raw = self.call("/api/normalize", png((300, 400)))
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(raw)["image"].startswith("data:image/png;base64,"))
        data = json.dumps({"image": base64.b64encode(png()).decode(), "target": "house"}).encode()
        self.server.deciding.acquire()
        try:
            self.assertEqual(self.call("/api/decide", data)[0], 409)
        finally:
            self.server.deciding.release()


if __name__ == "__main__":
    unittest.main()
