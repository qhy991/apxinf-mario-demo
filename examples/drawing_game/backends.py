"""Image preparation and decision providers for the drawing game."""

import base64
import io
import json
import math
import os
from pathlib import Path
import time
from typing import Protocol
import urllib.error
import urllib.parse
import urllib.request
import uuid
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_IMAGE_BYTES = 16 * 1024 * 1024
MAX_REQUEST_BYTES = 32 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 25_000_000
TARGETS = {
    "house": ("房子", "a house", "a roof, walls, and a door or window"),
    "tree": ("树", "a tree", "a trunk and a crown of branches or leaves"),
    "fish": ("鱼", "a fish", "a body, a tail, and an eye or fin"),
    "cat": ("猫", "a cat", "a head with pointed ears, eyes, and whiskers or a body"),
    "rocket": ("火箭", "a rocket", "a pointed nose, a long body, and fins or exhaust"),
    "red_rectangle": ("红色矩形", "a red rectangle", "a closed rectangular shape colored red"),
    "blue_circle": ("蓝色圆形", "a blue circle", "a closed circular shape colored blue"),
}


class DecisionError(Exception):
    """An error whose message is safe to show in the browser."""


class DecisionBackend(Protocol):
    provider: str
    model: str

    def decide(self, image_bytes: bytes, questions: dict) -> dict: ...


def normalize_image(raw: bytes) -> bytes:
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("请选择不超过 16 MiB 的 PNG 或 JPEG 图片。")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as original:
                if original.format not in {"PNG", "JPEG"} or getattr(original, "n_frames", 1) != 1:
                    raise ValueError("只接受静态 PNG 或 JPEG 图片。")
                original.load()
                oriented = ImageOps.exif_transpose(original).convert("RGBA")
                fitted = ImageOps.contain(oriented, (640, 480), Image.Resampling.LANCZOS)
                canvas = Image.new("RGB", (640, 480), "white")
                canvas.paste(fitted, ((640 - fitted.width) // 2, (480 - fitted.height) // 2), fitted)
                result = io.BytesIO()
                canvas.save(result, format="PNG")
                return result.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as from_error:
        raise ValueError("图片损坏或像素过多，请重新导出较小的 PNG 或 JPEG。") from from_error


def build_questions(target: str) -> dict:
    if target not in TARGETS:
        raise ValueError("请选择列表中的目标。")
    _, noun, features = TARGETS[target]
    return {
        "guess": {
            "type": "choice",
            "instructions": "What is the main, most prominent object shown in `image`? Choose none if none fits.",
            "criteria": {**{key: value[1] for key, value in TARGETS.items()}, "none": "No recognizable object, or a different object."},
        },
        "present": {"type": "noul", "instructions": f"Is {noun} visibly present anywhere in `image`?"},
        "completeness": {
            "type": "score",
            "instructions": f"How completely does `image` depict {noun}? Judge visible features, not artistic skill.",
            "criteria": [
                f"No depiction of {noun} is visible.",
                f"Only incomplete or unclear marks suggest {noun}; its identifying shape is missing.",
                f"Recognizable as {noun}, but some defining features are missing or unclear.",
                f"A clear, complete depiction of {noun}, including {features}.",
            ],
        },
        "location": {"type": "box", "instructions": f"The largest {noun} in `image`. Include the whole object."},
    }


def read_api_key() -> str:
    key = os.environ.get("TYPESAFE_API_KEY", "").strip()
    if not key:
        try:
            for line in (Path.home() / ".config/typesafe.env").read_text().splitlines():
                name, separator, value = line.strip().partition("=")
                if separator and name == "TYPESAFE_API_KEY":
                    key = value.strip().strip("\"'")
                    break
        except OSError:
            pass
    if not key:
        raise DecisionError("服务端缺少 TYPESAFE_API_KEY，请配置环境变量或 ~/.config/typesafe.env。")
    return key


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def post_json(endpoint: str, payload: dict, headers: dict) -> dict:
    data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()
    if len(data) > MAX_REQUEST_BYTES:
        raise DecisionError("请求超过 32 MiB，请缩小图片。")
    request = urllib.request.Request(endpoint, data=data, headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=45) as response:
            raw = response.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise DecisionError("决策服务返回的数据过大。")
            return json.loads(raw)
    except urllib.error.HTTPError as error:
        raise DecisionError(f"决策服务返回 HTTP {error.code}。请检查配置或稍后手动重试。") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise DecisionError("无法连接决策服务或请求超时，请检查服务后手动重试。") from None
    except (ValueError, UnicodeError):
        raise DecisionError("决策服务没有返回有效 JSON。") from None


def checked_result(raw: dict, questions: dict) -> dict:
    """Keep only documented result fields; reject incomplete or invalid answers."""
    def number(value, maximum=1):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= maximum:
            raise ValueError("invalid number")
        return value

    answers = {}
    try:
        for name, question in questions.items():
            answer = raw["answers"][name]
            kind = question["type"]
            if answer["type"] != kind:
                raise ValueError("incorrect answer type")
            clean = {"type": kind}
            if kind == "noul":
                clean["noul"] = number(answer["noul"])
            elif kind == "box":
                edges = {edge: number(answer["box"][edge]) for edge in ("left", "right", "top", "bottom")}
                if edges["left"] >= edges["right"] or edges["top"] >= edges["bottom"]:
                    raise ValueError("invalid box")
                clean.update(box=edges, confidence=number(answer["confidence"]))
            else:
                keys = list(question["criteria"]) if kind == "choice" else [str(i) for i in range(len(question["criteria"]))]
                probabilities = {key: number(answer["probabilities"][key]) for key in keys}
                if abs(sum(probabilities.values()) - 1) > .03:
                    raise ValueError("invalid distribution")
                clean.update(probabilities=probabilities, confidence=number(answer["confidence"]))
                if kind == "choice":
                    if answer["choice"] not in keys:
                        raise ValueError("invalid choice")
                    clean["choice"] = answer["choice"]
                else:
                    clean["score"] = number(answer["score"], len(keys) - 1)
                    clean["legend"] = {str(i): level for i, level in enumerate(question["criteria"])}
            answers[name] = clean
        usage = {}
        for key in ("input_tokens", "output_tokens"):
            value = raw["usage"][key]
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError("invalid token count")
            usage[key] = value
        if not isinstance(raw["model"], str):
            raise ValueError("invalid model")
        return {"answers": answers, "usage": usage, "model": raw["model"]}
    except (KeyError, TypeError, ValueError):
        raise DecisionError("决策服务的结果缺少字段或数值无效，本次不显示判断。") from None


class JevBackend:
    provider = "TypeSafe Jev"
    model = "jev-1.14.0"

    def decide(self, image_bytes: bytes, questions: dict) -> dict:
        reference = str(uuid.uuid4())
        payload = {
            "model": self.model, "state": {"image": reference}, "questions": questions,
            "assets": {reference: {"type": "image", "format": "png", "data_base64": base64.b64encode(image_bytes).decode()}},
        }
        start = time.perf_counter()
        raw = post_json("https://api.typesafe.ai/v1/systemone", payload, {
            "Authorization": f"Bearer {read_api_key()}", "TypeSafe-Danger-Zone-Images": "true",
        })
        result = checked_result(raw, questions)
        result.update(provider=self.provider, latency_ms=round((time.perf_counter() - start) * 1000, 1),
                      estimated_input_cost_usd=result["usage"]["input_tokens"] * .042 / 1_000_000,
                      capabilities={"box": True})
        return result


class D3Backend:
    provider = "Local d3-lite"
    model = "vllm-sr/d3-lite"

    def __init__(self, endpoint: str):
        parsed = urllib.parse.urlsplit(endpoint)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"} or parsed.username or parsed.password:
            raise ValueError("D3_ENDPOINT 必须是本机 HTTP 地址。")
        self.endpoint = endpoint

    def decide(self, image_bytes: bytes, questions: dict) -> dict:
        supported = {name: question for name, question in questions.items() if question["type"] != "box"}
        payload = {"model": self.model, "state": {"image": "The attached drawing."}, "questions": supported,
                   "images": ["data:image/png;base64," + base64.b64encode(image_bytes).decode()]}
        start = time.perf_counter()
        result = checked_result(post_json(self.endpoint, payload, {}), supported)
        result.update(provider=self.provider, latency_ms=round((time.perf_counter() - start) * 1000, 1),
                      estimated_input_cost_usd=None, capabilities={"box": False},
                      capability_notice="d3-lite 没有原生 Box 输出；本地模式显示分类、存在判断和评分，不显示定位框。")
        return result


def make_backend() -> DecisionBackend:
    provider = os.environ.get("DECISION_BACKEND", "jev")
    if provider == "jev":
        return JevBackend()
    if provider == "d3":
        endpoint = os.environ.get("D3_ENDPOINT")
        if not endpoint:
            raise ValueError("本地模式需要 D3_ENDPOINT，指向已支持图片的 /v1/systemone 服务。")
        return D3Backend(endpoint)
    raise ValueError("DECISION_BACKEND 只能是 jev 或 d3。")
