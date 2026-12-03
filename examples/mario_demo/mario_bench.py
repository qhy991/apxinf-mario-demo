#!/usr/bin/env python3
"""Run the tuned Clef Mario harness: a latency probe or a full episode.

Modes:
  latency  -- one request per decision in the selected vision mode, report timings
  play     -- full episode with a tuned profile (default: the flagging v035 config)
  all      -- latency for single/joint/separate, then play v035 and v042

Vision modes:
  separate  -- 3 upscaled crops, 3 requests per decision (the demo default)
  joint     -- the same 3 crops in one request
  single    -- one wide merged crop, 3 questions in one request: the
               configuration behind the headline benchmark numbers

The model binary, checkpoint and CoreML cache are configured through
``APXINF_DECIDE_CMD`` (``run.sh`` exports it for the interactive demo). See the
root README's "Reproducing the headline" section for a ready-made command line.
Profiles live in ``profiles/`` beside this file; each one's recorded ``metrics``
are the November run on the tuning machine, not a promise for yours.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
PROFILES = BASE / "profiles"
sys.path.insert(0, str(BASE))

import bridge  # noqa: E402
from backend import QUESTIONS  # noqa: E402
from clef_local import ClefLocalBackend  # noqa: E402

UNION_CROP = (16, 96, -48, 80)


def apply_config(config: dict) -> None:
    """Install a tuned profile's crops and fixed moves into the bridge."""
    bridge.CROP_SPECS = {
        "enemy": (config.get("enemy_dx", 16), config.get("enemy_width", 64), -48, 80),
        "obstacle": (16, 64, -48, 48),
        "gap": (config.get("gap_dx", 16), config.get("gap_width", 96), -32, 64),
    }
    if config.get("vision") == "single":
        bridge.CROP_SPECS["all"] = UNION_CROP
    run = config.get("run_frames", 4)
    jump, tail = config.get("jump_frames", 22), config.get("jump_tail", 4)
    short, short_tail = config.get("short_jump_frames", 12), config.get("short_jump_tail", 2)
    bridge.MOVES = {
        "run": [0x82] * run,
        "jump": [0x82] + [0x83] * jump + [0x82] * tail,
        "jump-short": [0x82] + [0x83] * short + [0x82] * short_tail,
    }
    if config.get("wait_enabled"):
        bridge.MOVES["wait"] = [0x00] * config.get("wait_frames", 1)


def choose(probabilities: dict, config: dict) -> str:
    if probabilities["gap"] > config.get("thr_gap", 0.45):
        return "jump-short"
    if probabilities["obstacle"] > config.get("thr_obstacle", 0.55):
        return "jump"
    if probabilities["enemy"] > config.get("thr_enemy", 0.45):
        return "jump-short"
    floor = config.get("wait_floor")
    if config.get("wait_enabled") and floor is not None and max(probabilities.values()) > floor:
        return "wait"
    return "run"


def play(backend, config: dict, max_decisions: int) -> dict:
    apply_config(config)
    game = bridge.MarioGame()
    observation = game.reset()
    steps, latencies = 0, []
    try:
        while steps < max_decisions and not observation["meta"]["done"]:
            result = backend.decide(observation["crops"], tag="mario-bench")
            latencies.append(result["latency_ms"])
            observation = game.advance(choose(result["probabilities"], config))
            steps += 1
    finally:
        meta = observation["meta"]
        game.close()
    return {
        "decisions": steps,
        "x": meta["x"],
        "score": meta.get("score", 0),
        "coins": meta.get("coins", 0),
        "flag": bool(meta.get("flag")),
        "deaths": 0 if meta.get("flag") else 1,
        "latency_median_ms": round(statistics.median(latencies), 1) if latencies else None,
        "wall_seconds": None,
    }


def latency_probe(backend, mode: str, samples: int) -> dict:
    config = {"vision": mode}
    apply_config(config)
    game = bridge.MarioGame()
    observation = game.reset()
    latencies, attempts = [], set()
    try:
        for _ in range(samples):
            if observation["meta"]["done"]:
                break
            result = backend.decide(observation["crops"], tag="latency")
            latencies.append(result["latency_ms"])
            attempts.add(result.get("attempts"))
            observation = game.advance("run")
    finally:
        game.close()
    return {
        "mode": mode,
        "samples": len(latencies),
        "median_latency_ms": round(statistics.median(latencies), 1),
        "min_latency_ms": round(min(latencies), 1),
        "max_latency_ms": round(max(latencies), 1),
        "requests_per_decision": sorted(attempts),
        "images_per_decision": 1 if mode == "single" else 3,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("latency", "play", "all"), default="latency")
    parser.add_argument("--vision", choices=("separate", "joint", "single"), default="single")
    parser.add_argument("--config", help="profile json (for --mode play)")
    parser.add_argument("--max-decisions", type=int, default=60)
    parser.add_argument("--samples", type=int, default=5)
    args = parser.parse_args()

    questions = {name: (scene, question) for name, (scene, question) in QUESTIONS.items()}
    backend = ClefLocalBackend(questions=questions, protocol=args.vision)
    started = time.perf_counter()
    try:
        if args.mode == "all":
            for vision in ("single", "joint", "separate"):
                backend.protocol = vision
                print(json.dumps(dict(kind="latency", **latency_probe(backend, vision, args.samples)),
                                 ensure_ascii=False), flush=True)
            for name in ("v035", "v042"):
                config = json.loads((PROFILES / f"{name}.json").read_text())["config"]
                config["vision"] = "single"
                backend.protocol = "single"
                began = time.perf_counter()
                metrics = play(backend, config, args.max_decisions)
                metrics.pop("wall_seconds", None)
                print(json.dumps(dict(kind="play", profile=name, vision="single",
                                      wall_seconds=round(time.perf_counter() - began, 1), **metrics),
                                 ensure_ascii=False), flush=True)
        elif args.mode == "latency":
            print(json.dumps(latency_probe(backend, args.vision, args.samples), ensure_ascii=False),
                  flush=True)
        else:
            if not args.config:
                parser.error("--mode play requires --config <profile.json>")
            config = json.loads(Path(args.config).read_text())["config"]
            config["vision"] = args.vision
            metrics = play(backend, config, args.max_decisions)
            metrics["wall_seconds"] = round(time.perf_counter() - started, 1)
            metrics["vision"] = args.vision
            print(json.dumps(metrics, ensure_ascii=False), flush=True)
    finally:
        backend.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
