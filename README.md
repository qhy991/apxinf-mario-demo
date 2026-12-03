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
| `auto` | 1,853 ms | 0.75× | Default: GPU-only `Gpu` on M1 Pro, reference everywhere else — never an ANE composition at this rev |
| `gpu-ane-columns` | **1,446 ms** | **0.59× (1.70× faster)** | GPU + ANE column split (**fastest**; cold Core ML compile ~63–69 s) |

> **Notes**: `gpu-ane-columns` warms up across its first few requests (2.3–3.4 s) before settling at ~1.44 s once all 32 layers have cached plans. `auto` does **not** select the ANE compositions at the rev this demo pins: it picks the GPU-only `Gpu` composition on `applegpu_g13s` (M1 Pro) and the reference composition on every other chip, including M2 (`applegpu_g14g`) and M4 (`applegpu_g16g`), logging `Clef: no optimized composition is qualified on …` there. To run GPU + ANE, set `APXINF_CLEF_VARIANT=gpu-ane-columns` explicitly — its `auto` qualification lives on a branch this demo does not build against.

## Verified Hardware

GPU + ANE results below all use the explicit `gpu-ane-columns` composition (never the `auto` fallback), measured with one command on all three machines:

```sh
# same MLX/DYLD exports as Headless CLI Reproduction, plus the explicit variant:
export APXINF_DECIDE_CMD="$PWD/target/release/clef-decide-server \
  --model $HOME/Models/clef-flash-4bit-b5adbe2 --model-variant gpu-ane-columns"
# joint column: export MARIO_CLEF_PROTOCOL=joint
.venv/bin/python examples/mario_demo/evaluate.py \
  --policy clef --seed 0 --max-decisions 25 --out <new-dir>
```

| Apple Silicon | GPU arch | Flow verified | GPU + ANE · `separate` | GPU + ANE · `joint` | `auto` · `separate` |
| --- | --- | --- | ---: | ---: | ---: |
| **M1 Pro** (MacBook Pro, 16 GB) | `applegpu_g13s` | `./run.sh` · web · `--preview` · headless | **5,185 ms** | **3,681 ms** | 5,449 ms (`Gpu`, no ANE) |
| **M4** (Mac mini, 16 GB) | `applegpu_g16g` | `./run.sh` · web · headless — the CLT-only mini needs `SDKROOT=…MacOSX26.5.sdk` | **4,821 ms** | **3,280 ms** | 4,994 ms (reference) |
| **M2** (MacBook Air, 16 GB) | `applegpu_g14g` | `./run.sh` · web · headless — crates.io stalled 12-02, built fine 12-03 | 13,240 ms ⚠ | 13,229 ms ⚠ | drift-bound ⚠ |

*All rows from the current pin (`infinigence/ApxInf@a8f0202`), median per decision, 2026-12-03. `separate` = the demo default (3 upscaled crops, 3 requests); `joint` = `MARIO_CLEF_PROTOCOL=joint` (same crops in one request — each question sees all 3 images, probabilities shift slightly, and the trajectory becomes 18 all-run decisions). GPU + ANE beats `auto` by ~5% (M1 Pro) and ~4% (M4) in separate mode and more clearly in joint mode, with stable latency on both fan-cooled machines (<2% spread).*

⚠ *M2 Air — on the fanless machine the thermal drift is larger than the composition difference. Right after the 2026-12-02 reboot a reference (`auto`) episode measured 8,958 ms/decision; after ~18 minutes of continuous GPU + ANE episodes the same binary and composition measured 24,232 ms/decision (2.7×), with the GPU + ANE arms in between at ~13.2 s. An interleaved A/C/C/A check (5-decision arms, 2-minute cooldowns, 12-minute initial cooldown) was started but aborted — a concurrent bulk `rm -rf` on the same machine pushed the load average to 19–69 and invalidated every arm. Re-run the paired check on an idle Air before drawing an ANE-vs-reference conclusion there. With the cheaper merged single-crop harness (one 96×80 image and one request per decision) the same M2 GPU + ANE path measured ~2.9 s/decision in November; threshold/step profiles are machine-specific (M2 prefers `run=3`, M1 Pro `run=4`) and must be re-confirmed per machine.*

#### Reproducing the headline (single-crop) numbers

The headline table above is the **tuned single-crop** configuration (`vision=single`: one wide 96×80 crop, one request per decision, `v035` moves/thresholds) — a different, lighter workload than the Verified Hardware table's default 3-crop protocol. The repository ships that harness as [`examples/mario_demo/mario_bench.py`](examples/mario_demo/mario_bench.py) with the recorded profiles in [`examples/mario_demo/profiles/`](examples/mario_demo/profiles/):

```sh
export MLX_ROOT="$PWD/.venv/lib/python3.11/site-packages/mlx"
export DYLD_LIBRARY_PATH="$MLX_ROOT/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
export APXINF_DECIDE_CMD="$PWD/target/release/clef-decide-server \
  --model $HOME/Models/clef-flash-4bit-b5adbe2 --model-variant gpu-ane-columns"
# for evaluate.py instead: also export MARIO_VISION_MODE=single MARIO_CLEF_PROTOCOL=single

.venv/bin/python examples/mario_demo/mario_bench.py --mode all
```

`--mode all` probes `single` / `joint` / `separate` latency, then plays `v035` and `v042` (`single` vision). Measured 2026-12-03 with the demo's own harness:

| Machine | `v035` play | `single` probe | Conditions |
| --- | --- | ---: | --- |
| **M1 Pro** | 39 decisions · x=3161 · **flag** · 110.8 s · 2,917 ms/decision | 2,132 ms | moderate load, heat-soaked from a morning of episodes |
| **M4** (mini) | 39 decisions · x=3161 · score 800 · **flag** · **86.5 s** · **2,214 ms/decision** | 2,196 ms | idle (load 1.3), fan-cooled |
| **M2** (Air) | 39 decisions · x=3161 · **flag** · 391.2 s · 8,961 ms/decision | 8,247 ms | load 18→50 (Spotlight re-indexing after a mass deletion) |
| *Recorded 2026-11-06* | *39 decisions · flag · 98.1 s · 1,838 ms* | *1,891 ms* | *tuning machine* |

The **full-clear outcome reproduces on all three chips**; the recorded latency is matched by short idle probes (M1 Pro 2,132 ms vs 1,891 recorded; an earlier idle M2 burst measured 3,106 ms vs ~2,985 recorded), while a 39-decision episode tracks thermal and system load — the idle, fan-cooled M4 finished in **86.5 s, faster than the recorded 98.1 s**. Profiles are machine-tuned: `v035` is the flagging profile; `v042` died at x=1964–2764 on every machine today (it had already died at x=2764 on the M1 Pro in November).

---

## Quick Start

### Option A — 15-Second Interactive UI Preview (No 9B Weights or Rust Build Needed)

Want to try the live NES arcade UI, inspect the 3 vision crops, and run `RAM Ground Truth` / `Random` / `Run Only` policies immediately? No model download and no Rust build — the first launch only fetches the emulator and web UI from PyPI (~1 minute).

```sh
git clone https://github.com/qhy991/apxinf-mario-demo.git
cd apxinf-mario-demo
./run.sh --preview
```

Open **<http://127.0.0.1:8766>** (click **`EN` / `中文`** in the top-right to switch UI language anytime).

### Option B — Full Local 9B Metal + ANE Inference (One Command)

Download the weights once first (see [Get the Model Weights](#get-the-model-weights) — ~5.8 GiB), then:

```sh
./run.sh
```

Then open **<http://127.0.0.1:8766>**, select **ApxInf Clef (Local)** under *Policy*, and click **Reset** → **Auto** (or **Step**).

On first run, `./run.sh` automatically:
1. Creates `.venv` with Python 3.11 via `uv` — uv downloads a managed CPython if you don't have one — and installs the NES emulator, web server, and MLX 0.32.3 C++ SDK.
2. Builds `target/release/clef-decide-server` (links against [`qhy991/apxinf-metal`](https://github.com/qhy991/apxinf-metal); takes a few minutes once).
3. Starts the local arcade server — local `clef` inference is **100% offline** from that point on.

> `run.sh` does **not** download the model. It checks the checkpoint **before** building — a wrong `APXINF_CLEF_MODEL` fails within seconds instead of after a full compile — and on first launch derives `preprocessor_config.json` from `processor_config.json` when that file is absent. Fetch the weights once, as described below.

### Prerequisites

| Component | Requirement |
| --- | --- |
| Machine | Apple Silicon Mac (Metal + Core ML / ANE); **16 GB RAM recommended** — verified on an M1 Pro 16 GB (≈ 5.8 GiB of weights plus vision activations) |
| Toolchain | Xcode Command Line Tools, Rust (`stable`), [uv](https://docs.astral.sh/uv). Preview mode only needs `uv`; no system Python is required (uv installs 3.11) |
| Model weights | `Clef Flash 4-bit` export — see [Get the Model Weights](#get-the-model-weights) |
| Disk | ~10 GB free: weights 5.8 GiB + `.venv` + Rust build + package caches |
| Network | **First run only**: PyPI (Python deps), crates.io + GitHub (Rust), Hugging Face (weights). After that, local `clef` inference is fully offline (the optional `jev` policy is cloud by design) |
| NES ROM | `run.sh` installs `gym-super-mario-bros`, which supplies the ROM. **This repo contains, copies, and distributes no ROMs.** |

Verify the toolchain from a login shell before the first run:

```sh
xcode-select -p      # → /Library/Developer/CommandLineTools
rustc --version      # → rustc 1.x
uv --version
command -v cargo uv  # both must print a path
```

> **Shell `PATH`**: `run.sh` calls `uv` and `cargo` from `PATH`. They normally live in `~/.local/bin` and `~/.cargo/bin`, which login shells add automatically but IDE-launched terminals and `sh -c` often do not (`run.sh: cargo: command not found`). If a check above is empty: `source "$HOME/.cargo/env"` and put `~/.local/bin` on `PATH`.

### Get the Model Weights

One time, ~5.8 GiB. The demo runs the **4-bit MLX export of Cloudflare's Clef Flash** ([`mlx-community/clef-flash-4bit`](https://huggingface.co/mlx-community/clef-flash-4bit)) — the exact checkpoint the benchmark above was measured with. It is public (no Hugging Face token) and lives outside this repository:

```sh
MODEL_DIR="$HOME/Models/clef-flash-4bit-b5adbe2"

# --with socksio: some machines export ALL_PROXY as a SOCKS URL, and the hf
# CLI's httpx client needs socksio just to start on those hosts.
uvx --with socksio --from huggingface_hub hf download mlx-community/clef-flash-4bit \
  --revision b5adbe2c3a95200d4bf04a0727c8ec457157d5e1 \
  --local-dir "$MODEL_DIR"

# run.sh performs this step itself on first launch; run it by hand only when
# driving clef-decide-server / evaluate.py without run.sh. ApxInf reads
# preprocessor_config.json as a flat image-processor object, while the MLX
# export nests the same contract under image_processor in processor_config.json.
python3 - <<'PY'
import json, pathlib
d = pathlib.Path.home() / "Models" / "clef-flash-4bit-b5adbe2"
p = json.loads((d / "processor_config.json").read_text())
(d / "preprocessor_config.json").write_text(
    json.dumps(p.get("image_processor", p), indent=2) + "\n"
)
PY
```

- The `b5adbe2…` revision is pinned because the 2.04× numbers above were measured on exactly these files; the default directory name encodes it. `hf download` resumes after an interruption.
- Weights somewhere else? `APXINF_CLEF_MODEL=/path/to/export ./run.sh`. The directory must contain `config.json`, the `model-*.safetensors` shards plus `model.safetensors.index.json`, `joint_head.safetensors` plus `joint_head_config.json`, `tokenizer.json`, and `preprocessor_config.json`.
- Do **not** point at the original bf16 [`Cloudflare/clef-flash`](https://huggingface.co/Cloudflare/clef-flash) (~19 GB): this demo expects the 4-bit export.
- This download is the only model-related network step; the NES ROM comes from `gym-super-mario-bros`, not from here.
- **Transit time varies enormously.** A normal broadband link takes minutes; some corporate networks throttle the HF CDN to well under 1 MB/s — on the author's network on 2026-12-03 both an M2 Air and an M4 mini measured 0.4–0.7 MB/s (multi-hour for 5.8 GiB). Start the download in the background; `hf download` resumes.

> **MLX C++ SDK matching**: ApxInf's Metal bridge compiles against MLX 0.32.3 headers/libs (`MLX_ROOT`) and loads `libmlx.dylib` at runtime (`DYLD_LIBRARY_PATH`). Because the pip `mlx` wheel bundles both (`site-packages/mlx/{include,lib}`), `run.sh` wires them automatically. To point at a custom MLX install:
> ```sh
> MLX_ROOT=$(python3 -c 'import mlx, os; print(os.path.dirname(mlx.__file__))') ./run.sh
> ```
> `run.sh`'s default `MLX_ROOT` assumes the Python 3.11 venv it creates; a `.venv` made with another Python version needs an explicit `MLX_ROOT`.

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
| `MARIO_CLEF_PROTOCOL` | `separate` | `separate` (1 crop/req × 3) · `joint` (3 crops in 1 req) · `single` (1 merged crop, 3 questions in 1 req) |
| `MARIO_VISION_MODE` | `separate` | `single` adds the wide `all` crop the single protocol needs (set before the bridge imports; `mario_bench.py` sets it from the profile instead) |
| `MARIO_CROP_<NAME>` | per-question default | `dx,width` override for that question's crop window |
| `MARIO_SHORT_JUMP_FRAMES` / `MARIO_SHORT_JUMP_TAIL_FRAMES` | unset | add a `jump-short` fixed move, used by the tuned profiles |
| `MARIO_WAIT_FRAMES` | unset | add a `wait` fixed move, used by the tuned profiles |
| `APXINF_DECIDE_TIMEOUT` / `APXINF_LOAD_TIMEOUT` | `180` / `600` s | Per-decision and initial load timeouts |
| `APXINF_WORKER_STDERR` | discarded | Optional file path for worker stderr diagnostics |
| `APXINF_DECIDE_TIMING_FILE` | unset | Optional JSON path recording spawn / ready / first-decision timings |
| `TYPESAFE_API_KEY` | unset | Cloud Jev policy (`--policy jev`) and drawing-game warm-up only; falls back to `~/.config/typesafe.env` (mode `0600`). Never read by the local `clef` policy |
| `MARIO_API_LEDGER` | `devlocal/mario-demo/api-ledger.jsonl` | File-locked attempt ledger for the cloud Jev path (400-request cap) |

---

## Headless CLI Reproduction

Run a full unattended episode without opening a browser. Run this after at least one `./run.sh` (which builds the binary and creates the venv), and carry the same MLX paths `run.sh` sets — the binary has no embedded rpath:

```sh
# MLX 0.32.3 C++ SDK: headers for `cargo build`, libmlx.dylib at runtime.
export MLX_ROOT="$PWD/.venv/lib/python3.11/site-packages/mlx"
export DYLD_LIBRARY_PATH="$MLX_ROOT/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"

export APXINF_DECIDE_CMD="$PWD/target/release/clef-decide-server \
  --model $HOME/Models/clef-flash-4bit-b5adbe2 --model-variant auto"
.venv/bin/python examples/mario_demo/evaluate.py \
  --policy clef --seed 0 --max-decisions 25 --out /tmp/clef-run.json
```

- Missing `MLX_ROOT`/`DYLD_LIBRARY_PATH` is the usual failure here: `dyld: Library not loaded: @rpath/libmlx.dylib … no LC_RPATH's found`. See [Troubleshooting](#troubleshooting).
- `--policy clef`: local ApxInf Metal/ANE worker
- `--policy run|random|truth`: zero-model baselines (run only / seeded random / RAM ground-truth labels)
- `--policy jev`: optional cloud comparison (requires `TYPESAFE_API_KEY`; never called by any other policy)

---

## Troubleshooting

**`run.sh: cargo: command not found` (or the same for `uv`).** Your shell is not a login shell, so `~/.cargo/bin` / `~/.local/bin` are not on `PATH`. Run `source "$HOME/.cargo/env"`, add `~/.local/bin` to `PATH`, or start a new login shell; then `command -v cargo uv` must both print a path.

**Link fails with `tapi error: malformed file` / `unknown architecture arm64e.x1`** (while building `nes-py` or an `apxinf-*` build script). Command Line Tools-only Macs (no full Xcode) ship an `ld` (ld-1267) older than the active SDK: the macOS 27 `.tbd` files reference `arm64e.x1`, which it does not understand. `./run.sh` detects this (it probes the real link) and falls back to the newest SDK `ld` can handle — normally `MacOSX26.5.sdk` — so the command above just works; the explicit `SDKROOT=…` form is only needed when building cargo by hand. Install the recommended update anyway (`softwareupdate --list`, then `sudo softwareupdate --install "Command Line Tools for Xcode 27.2-27.2"`): without it every build on that machine pays the fallback.

**`cargo` stalls on the registry: `transfer too slow: failed to transfer more than 10 bytes in 30s` / `Empty reply from server`.** The Rust build must reach `index.crates.io` and `static.crates.io`; on some corporate VPNs and proxies those transfers hang even though `curl https://github.com` works. Try `CARGO_HTTP_MULTIPLEXING=false CARGO_HTTP_TIMEOUT=300 CARGO_NET_RETRY=10 ./run.sh` (forces HTTP/1.1), configure a crates.io mirror in `~/.cargo/config.toml` (`rsproxy.cn` or a university mirror), or build from a network that can reach crates.io. The Python side does not need crates.io — only the Rust step does. These stalls are network and time-of-day, not chip capability: on the M2 test machine they persisted for hours on 2026-12-02, and the same machine built the pinned revision normally the next day. If a machine still cannot build, a `clef-decide-server` binary built on another Apple Silicon Mac with the same OS runs unchanged there (that is how the 2026-12-02 reference measurements behind the hardware notes were produced).

**`hf download` fails with `Using SOCKS proxy, but the 'socksio' package is not installed`.** Your shell exports `ALL_PROXY` / `all_proxy` as a `socks5://…` URL; the `hf` CLI's httpx client needs `socksio` to start on those hosts even when an HTTP proxy handles the traffic. Use the `--with socksio` form from [Get the Model Weights](#get-the-model-weights), or unset the SOCKS variable when an HTTP(S) proxy is also configured (`env -u ALL_PROXY uvx …`).

**Worker logs `Clef: no optimized composition is qualified on "applegpu_g14g"` / `"applegpu_g16g"` (or similar).** Expected at the rev this demo pins: `auto` never selects an ANE composition (see the variant notes). Set `APXINF_CLEF_VARIANT=gpu-ane-columns`; if GPU + ANE is *slower* than `auto` there, you are likely on a fanless machine — see the thermal note in [Verified Hardware](#verified-hardware).

**`dyld: Library not loaded: @rpath/libmlx.dylib … no LC_RPATH's found`.** `clef-decide-server` is linked without an rpath; `libmlx.dylib` comes from the `mlx` wheel in the venv. `./run.sh` sets `DYLD_LIBRARY_PATH` for you — when running the binary or `evaluate.py` by hand, export it exactly as in [Headless CLI Reproduction](#headless-cli-reproduction).

**`cargo build` panics in `apxinf-mlx/build.rs` (`MLX_ROOT` …).** The build needs an MLX 0.32.3 C++ SDK with `include/` and `lib/`. Use the one in the venv:

```sh
export MLX_ROOT="$PWD/.venv/lib/python3.11/site-packages/mlx"
export DYLD_LIBRARY_PATH="$MLX_ROOT/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
cargo build --release --locked --bin clef-decide-server
```

**`no checkpoint at …`.** The weights are missing — follow [Get the Model Weights](#get-the-model-weights). `run.sh` performs this check **before** the Rust build, so it fails within a second or two.

**`load: …/preprocessor_config.json: No such file or directory`.** The checkpoint directory is missing the image-processor file. `./run.sh` derives it from `processor_config.json` automatically at launch; when bypassing `run.sh`, run the `python3` step in [Get the Model Weights](#get-the-model-weights) instead.

**First `gpu-ane-columns` request seems stuck for ~60–90 s.** Expected: Core ML compiles the layer plans during the first few requests (~63–69 s cold), then the warm cache is reused and latency settles (~2.3–3.4 s → ~1.44 s on M1 Pro). `MARIO_CLEF_WARM_START=1` (default) moves the *weight load* to Reset; it does not skip this plan-compile warm-up. `APXINF_LOAD_TIMEOUT` (default 600 s) covers the initial load, `APXINF_DECIDE_TIMEOUT` (default 180 s) each decision.

**`Port 8766 is already in use`.** `MARIO_PORT=8767 ./run.sh`, or stop the previous server.

**The page says the local worker failed.** Capture the worker's own output: `APXINF_WORKER_STDERR=/tmp/clef-worker.log ./run.sh`, and optionally `APXINF_DECIDE_TIMING_FILE=/tmp/clef-timing.json` for spawn/ready/first-decision timings. On a cold first decision, raise `APXINF_DECIDE_TIMEOUT` (default 180 s) and `APXINF_LOAD_TIMEOUT` (default 600 s).

---

## Project Layout

```text
run.sh                          One-command launcher (full local 9B or --preview UI mode)
Cargo.toml                      Single engine dependency: qhy991/apxinf-metal (mlx, coreml)
src/bin/clef-decide-server.rs   Persistent local JSONL decision server
assets/                         Bilingual EN/ZH side-by-side GIFs and benchmark cards
examples/mario_demo/            NES bridge, bilingual EN/ZH web UI, local/cloud backends, evaluator, tests
examples/mario_demo/mario_bench.py   Tuned latency/play harness (single/joint/separate) over the recorded profiles
examples/mario_demo/profiles/        Tuned profiles (v035 clears World 1-1; `metrics` are the November tuning run)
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
