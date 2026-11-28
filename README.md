<div align="center">

# 🍄 Super Mario Bros. × Local 9B VLM on Apple Silicon

**A 9B 4-bit vision-language model plays & clears World 1-1 completely offline — 2.04× faster inference via GPU + Apple Neural Engine (ANE) co-execution.**

**English** | [简体中文](README.zh-CN.md)

[![Apple Silicon](https://img.shields.io/badge/Apple_Silicon-Metal_%2B_ANE-000000?logo=apple&logoColor=white)](https://github.com/qhy991/apxinf-metal)
[![Offline](https://img.shields.io/badge/Inference-100%25_Local_%26_Offline-1d675b)](#quick-start)
[![Speedup](https://img.shields.io/badge/Model_Thinking-2.04%C3%97_Faster-8b6cff)](#verified-m1-pro-benchmark-world-1-1-full-clear)
[![Parity](https://img.shields.io/badge/Action_Parity-39%2F39_Exact_Match-ffb656)](#verified-m1-pro-benchmark-world-1-1-full-clear)
[![EngineTailor](https://img.shields.io/badge/Optimized_by-EngineTailor-3b82f6)](https://github.com/qhy991/EngineTailor)
[![License](https://img.shields.io/badge/License-PolyForm_Noncommercial_1.0.0-d97706)](LICENSE)

<br/>

<img src="assets/demo-m1pro-en.gif" alt="Stock MLX vs EngineTailor-Optimized ApxInf playing Super Mario Bros. World 1-1 side-by-side on M1 Pro" width="100%"/>

*Real MacBook Pro M1 Pro (16 GB) paired recording (`12×` playback, real-time clocks): **identical 9B 4-bit weights, identical 39 decisions, identical 1,269 NES frames to the flagpole** — ApxInf (GPU + ANE) finishes **76 seconds sooner**.*

</div>

---

## Why This Demo?

Most local VLM demos show a single static image caption. This repo turns a real **9B 4-bit multimodal decision model (`Clef Flash`)** into a live, inspectable NES arcade loop running **100% locally on Apple Silicon**:

- **Zero cheats, zero cloud APIs**: Every step pauses the NES emulator, extracts **3 pixel-exact crops** in front of Mario's feet, asks three binary vision questions (*Enemy? Obstacle? Pit?*), and runs inference completely on-device via Rust + Metal + Core ML (ANE). The model never reads RAM and never plans button combos.
- **Visible, honest engine speedup**: Because the emulator pauses while the model thinks, faster inference shows up directly as **shorter freezes and a faster run to the flagpole**.
- **Built & optimized with [EngineTailor](https://github.com/qhy991/EngineTailor)**: Autonomous optimization campaigns discovered the GPU + Neural Engine column/neuron co-execution split, fused Metal kernels (mRoPE / RMSNorm / LUT), and warm Core ML cache placement — verified under strict numerical and decision parity gates.
- **Bilingual Web Arcade UI (`EN / 中文`)**: Inspect Mario's live NES frame, all 3 model vision crops, live probabilities vs. RAM ground-truth audit labels, and per-step latency logs in your browser.

---

## Verified M1 Pro Benchmark (World 1-1 Full Clear)

Paired **A → C → C → A** measurement on **MacBook Pro M1 Pro (16 GB)** using the exact same `clef-flash-4bit` weights, same `v035` threshold policy, and deterministic World 1-1 (39 decisions, 1,269 NES frames = 21.15 s of 60 fps gameplay):

| Engine | Hardware Path | Flag Cleared | Action Parity | Model Thinking (A1/C1 · A2/C2) | Median / Decision | Total Wall to Flagpole* |
| --- | --- | :---: | :---: | ---: | ---: | ---: |
| **Stock MLX** (`clef_mlx.py` · `mlx-vlm 0.7.4`) | M1 Pro GPU | ✅ (x=3161) | 39 / 39 | 152.4 s · 150.2 s | 3.91 s · 3.85 s | 173.5 s · 171.4 s |
| **ApxInf (EngineTailor-Optimized)** | **M1 Pro GPU + ANE** | ✅ (x=3161) | **39 / 39 (0 diff)** | **76.5 s · 74.5 s** | **1.92 s · 1.88 s** | **97.7 s · 95.6 s** |
| **Speedup** | | | **Exact trajectory** | **2.00× faster** | **2.04× faster** | **1.78× faster (76 s earlier)** |

*\*Total wall time = model thinking + 21.15 s of identical 60 fps NES gameplay frames (warm-up and model load excluded). Repeat spread across paired arms is < 3%.*

<p align="center">
  <img src="assets/result-card-m1pro-en.png" alt="M1 Pro World 1-1 summary card: 173.5 s vs 97.7 s" width="88%"/>
</p>

### Three ApxInf Metal Variants (`APXINF_CLEF_VARIANT`)

Measured on M1 Pro with the same weights across 22 distinct obstacle crops (2 rounds, 24 requests):

| `APXINF_CLEF_VARIANT` | Per Request | Relative | Description |
| --- | ---: | ---: | --- |
| `reference` | 2,458 ms | 1.00× | GPU-only reference Metal backend |
| `auto` | 1,853 ms | 0.75× | Default: selects the qualified schedule per Apple Silicon chip |
| `gpu-ane-columns` | **1,446 ms** | **0.59× (1.70× faster)** | GPU + ANE column split (**fastest**; cold Core ML compile ~63–69 s) |

> **Notes**: `gpu-ane-columns` warms up across its first few requests (2.3–3.4 s) before settling at ~1.44 s once all 32 layers have cached plans. On Apple M4 (`applegpu_g16g`), `auto` automatically switches to an error-sorted INT8/FP16 ANE + Q4 GPU neuron split.

---

## Quick Start

### Option A — 15-Second Interactive UI Preview (No 9B Weights or Rust Build Needed)

Want to try the live NES arcade UI, inspect the 3 vision crops, and run `RAM Ground Truth` / `Random` / `Run Only` policies immediately?

```sh
git clone https://github.com/qhy991/apxinf-mario-demo.git
cd apxinf-mario-demo
./run.sh --preview
```

Open **<http://127.0.0.1:8766>** (click **`EN` / `中文`** in the top-right to switch UI language anytime).

### Option B — Full Local 9B Metal + ANE Inference (One Command)

```sh
./run.sh
```

Then open **<http://127.0.0.1:8766>**, select **ApxInf Clef (Local)** under *Policy*, and click **Reset** → **Auto** (or **Step**).

On first run, `./run.sh` automatically:
1. Creates `.venv` (Python 3.11) via `uv` and installs the NES emulator, web server, and MLX 0.32.3 C++ SDK.
2. Builds `target/release/clef-decide-server` (links against [`qhy991/apxinf-metal`](https://github.com/qhy991/apxinf-metal); takes a few minutes once).
3. Starts the local arcade server — **100% offline** from that point on.

### Prerequisites

| Component | Requirement |
| --- | --- |
| Machine | Apple Silicon Mac (Metal + Core ML / ANE) |
| Toolchain | Xcode Command Line Tools, Rust (`stable`), [uv](https://docs.astral.sh/uv) (preview mode only needs `uv`) |
| Model weights | Local `Clef Flash 4-bit` export directory (default `~/Models/clef-flash-4bit-b5adbe2`, override via `APXINF_CLEF_MODEL`) |
| Network | First `cargo build` only; fully offline once built |
| NES ROM | Supplied by `gym-super-mario-bros` when installed by the user. **This repo contains, copies, and distributes no ROMs.** |

> **MLX C++ SDK matching**: ApxInf's Metal bridge compiles against MLX 0.32.3 headers/libs (`MLX_ROOT`) and loads `libmlx.dylib` at runtime (`DYLD_LIBRARY_PATH`). Because the pip `mlx` wheel bundles both (`site-packages/mlx/{include,lib}`), `run.sh` wires them automatically. To point at a custom MLX install:
> ```sh
> MLX_ROOT=$(python3 -c 'import mlx, os; print(os.path.dirname(mlx.__file__))') ./run.sh
> ```

---

## How It Works — 3 Crops, 3 Questions, 0 Cheats

```mermaid
flowchart TD
    A["NES Emulator Pauses at Mario's Grounded Position"] --> B["Extract 3 Crops Relative to Feet (+16 px Ahead)"]
    B --> C["Nearest-Neighbor Integer Upscale (280–1568 px) → PNG"]
    C --> D["Persistent Local Rust Worker (stdin JSONL)"]
    D --> E["ApxInf Metal + ANE: Vision Tower → Backbone → 3 Binary Probabilities"]
    E --> F{"Any p > threshold?"}
    F -- "Yes" --> G["Long Jump: R+B (1f) → R+A+B (22f) → R+B (4f)"]
    F -- "No" --> H["Run Right: R+B (6 frames)"]
    G --> I["Hold R+B Until Landing (max 90f) → Next Decision"]
    H --> I
```

Three deterministic crop windows (relative to Mario's feet, `+16 px` horizontal offset):

| Vision Question | Raw NES Crop | Top Offset | Upscaled Input |
| --- | --- | ---: | --- |
| **Enemy ahead?** | `64 × 80` | `-48 px` | `320 × 400` |
| **Pipe, brick, or step ahead?** | `64 × 48` | `-48 px` | `384 × 288` |
| **Pit in the floor?** | `96 × 64` | `-32 px` | `480 × 320` |

Under the default `separate` protocol, each question sees only its own UUID-tagged crop (3 focused requests per decision). Setting `MARIO_CLEF_PROTOCOL=joint` batches all 3 crops into a single request. Image decoding, layout, and vision token expansion all happen inside the Rust ApxInf worker; the Python page only sends RGB8 pixels.

---

## Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `APXINF_CLEF_MODEL` | `~/Models/clef-flash-4bit-b5adbe2` | Path to local Clef Flash 4-bit checkpoint |
| `APXINF_CLEF_VARIANT` | `auto` | ApxInf Metal schedule (`reference` / `auto` / `gpu-ane-columns`) |
| `MARIO_PORT` | `8766` | Local web UI port |
| `MARIO_PREVIEW` | `0` | Set `1` (or pass `--preview`) to launch UI without Rust build or weights |
| `MARIO_VENV` | `.venv` | Python virtualenv path |
| `MLX_ROOT` | venv `mlx` pkg | MLX 0.32.3 C++ SDK root (`include/` + `lib/`) |
| `MARIO_CLEF_WARM_START` | `1` | Preload weights on Reset so decision #1 doesn't pay load time |
| `MARIO_CLEF_PROTOCOL` | `separate` | `separate` (1 crop/req × 3) or `joint` (3 crops in 1 req) |
| `APXINF_DECIDE_TIMEOUT` / `APXINF_LOAD_TIMEOUT` | `180` / `600` s | Per-decision and initial load timeouts |
| `APXINF_WORKER_STDERR` | discarded | Optional file path for worker stderr diagnostics |
| `APXINF_DECIDE_TIMING_FILE` | unset | Optional JSON path recording spawn / ready / first-decision timings |

---

## Headless CLI Reproduction

Run a full unattended episode without opening a browser:

```sh
export APXINF_DECIDE_CMD="$PWD/target/release/clef-decide-server \
  --model $HOME/Models/clef-flash-4bit-b5adbe2 --model-variant auto"
.venv/bin/python examples/mario_demo/evaluate.py \
  --policy clef --seed 0 --max-decisions 25 --out /tmp/clef-run.json
```

- `--policy clef`: local ApxInf Metal/ANE worker
- `--policy run|random|truth`: zero-model baselines (run only / seeded random / RAM ground-truth labels)
- `--policy jev`: optional cloud comparison (requires `TYPESAFE_API_KEY`; never called by any other policy)

---

## Project Layout

```text
run.sh                          One-command launcher (full local 9B or --preview UI mode)
Cargo.toml                      Single engine dependency: qhy991/apxinf-metal (mlx, coreml)
src/bin/clef-decide-server.rs   Persistent local JSONL decision server
assets/                         Bilingual EN/ZH side-by-side GIFs and benchmark cards
examples/mario_demo/            NES bridge, bilingual EN/ZH web UI, local/cloud backends, evaluator, tests
examples/drawing_game/          Optional Doodle Detective warm-up tab (cloud Jev path)
requirements-mlx.txt            Pinned MLX 0.32.3 C++ SDK requirement
```

---

## Companion Projects

- **[EngineTailor](https://github.com/qhy991/EngineTailor)** — Autonomous LLM/VLM inference engine optimization harness (multi-agent `codex`/`claude`/`agy` + Humanize orchestration, 139 curated CUDA & Apple Silicon optimization recipes, strict numerical & semantic verification gates).
- **[apxinf-metal](https://github.com/qhy991/apxinf-metal)** — Rust + Metal + Core ML edge inference backend powering `clef-decide-server`.

---

## License & Boundaries

- **Non-Commercial License**: Original code in this repository is licensed under the **[PolyForm Noncommercial License 1.0.0](LICENSE)** (`PolyForm-Noncommercial-1.0.0`). Commercial use is prohibited; contact the author for commercial licensing.
- **No ROMs**: This repository contains no game ROMs and no ROM download scripts; installing `gym-super-mario-bros` is solely the user's choice.
- **No Weights or Keys**: Contains no model weights and no API credentials.
- **Third-Party Notices**: Ported gameplay rules, crop coordinates, and RAM audit methodology are credited in [`examples/mario_demo/NOTICE`](examples/mario_demo/NOTICE), [`examples/mario_demo/LICENSE-FluidUse`](examples/mario_demo/LICENSE-FluidUse), and [`examples/mario_demo/RAM.md`](examples/mario_demo/RAM.md).
