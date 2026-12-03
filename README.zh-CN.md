<div align="center">

# 🍄 本地 9B 视觉模型实时玩超级马里奥 · Apple Silicon

**9B 4-bit 多模态决策模型 100% 本地离线通关 World 1-1 —— 基于 EngineTailor 自动优化的 GPU + Apple 神经引擎 (ANE) 协同推理，模型思考提速 2.04×。**

[English](README.md) | **简体中文**

[![Apple Silicon](https://img.shields.io/badge/Apple_Silicon-Metal_%2B_ANE-000000?logo=apple&logoColor=white)](https://github.com/qhy991/apxinf-metal)
[![Offline](https://img.shields.io/badge/推理方式-100%25_本地离线-1d675b)](#快速上手)
[![Speedup](https://img.shields.io/badge/模型思考提速-2.04%C3%97-8b6cff)](#m1-pro-实测成绩world-1-1-完整通关)
[![Parity](https://img.shields.io/badge/动作一致性-39%2F39_零分歧-ffb656)](#m1-pro-实测成绩world-1-1-完整通关)
[![EngineTailor](https://img.shields.io/badge/优化框架-EngineTailor-3b82f6)](https://github.com/qhy991/EngineTailor)
[![License](https://img.shields.io/badge/License-PolyForm_Noncommercial_1.0.0-d97706)](LICENSE)

<br/>

<img src="assets/demo-m1pro-zh.gif" alt="MacBook Pro M1 Pro 实测：MLX 官方实现 vs EngineTailor 优化 ApxInf 同屏通关超级马里奥 1-1" width="100%"/>

*MacBook Pro M1 Pro (16 GB) 真实交替录制（按真实耗时 `12×` 播放，右上角为真实秒表）：**完全相同的 9B 4-bit 权重、完全相同的 39 步动作、完全相同的 1,269 帧画面** —— ApxInf（GPU + 神经引擎协同）提前 **76 秒** 撞线到达旗杆。*

</div>

---

## 为什么做这个 Demo？

大多数端侧多模态 Demo 只展示静态看图说话。这个仓库把一个真正的 **9B 4-bit 视觉决策模型（`Clef Flash`）** 接进本地 NES 超级马里奥模拟器，在 Apple Silicon 上 **100% 离线实时运行、每一步都可检视**：

- **不作弊、不上云**：每一步暂停模拟器，只从马里奥脚面前方裁出 **3 张局部截图**，问模型三个二元视觉问题（*有敌人吗？有障碍吗？有坑吗？*），全部推理在本机 Metal + Core ML (ANE) 上完成。模型不读内存、不规划按键连招、裁图不出本机。
- **肉眼可见的引擎加速**：因为游戏在模型思考时暂停，更快的推理引擎直接表现为**更短的卡顿与更快的通关速度**——同款模型、同一套动作、完全公平的硬核竞速。
- **由 [EngineTailor](https://github.com/qhy991/EngineTailor) 自动优化**：GPU + 神经引擎（ANE）列/神经元切分、mRoPE/RMSNorm/LUT Metal 融合算子与 Core ML 温缓存落盘，全部在严格的数值与决策一致门禁下验证通过。
- **中英双语互动街机网页（`EN / 中文`）**：浏览器里实时观看 NES 画面、三张模型输入裁剪图、每项概率与内存真值核对标签，以及逐步耗时日志。

---

## M1 Pro 实测成绩（World 1-1 完整通关）

在 **MacBook Pro M1 Pro (16 GB)** 上按 **A → C → C → A** 交替录制（消除发热漂移），使用同一份 `clef-flash-4bit` 权重、同一套 `v035` 阈值策略、确定性 World 1-1（共 39 次决策、1,269 帧 NES 画面 = 21.15 秒 60 fps 游戏画面本身）：

| 引擎 | 硬件执行路径 | 通关旗杆 | 动作一致性 | 模型纯思考耗时 (A1/C1 · A2/C2) | 单步中位耗时 | 到达旗杆真实总耗时* |
| --- | --- | :---: | :---: | ---: | ---: | ---: |
| **MLX 官方实现**（`clef_mlx.py` · `mlx-vlm 0.7.4`） | M1 Pro GPU | ✅ (x=3161) | 39 / 39 | 152.4 s · 150.2 s | 3.91 s · 3.85 s | 173.5 s · 171.4 s |
| **ApxInf（EngineTailor 优化）** | **M1 Pro GPU + ANE** | ✅ (x=3161) | **39 / 39（零分歧）** | **76.5 s · 74.5 s** | **1.92 s · 1.88 s** | **97.7 s · 95.6 s** |
| **加速比** | | | **轨迹完全一致** | **快 2.00×** | **快 2.04×** | **快 1.78×（早 76 s 通关）** |

*\*真实总耗时 = 模型思考总耗时 + 两边完全一致的 21.15 秒 60 fps 游戏画面（不含首次加载与预热）。同引擎两轮重复偏差均 < 3%。*

<p align="center">
  <img src="assets/result-card-m1pro-zh.png" alt="M1 Pro World 1-1 通关对比卡片：173.5 s vs 97.7 s" width="88%"/>
</p>

### ApxInf Metal 三档执行策略（`APXINF_CLEF_VARIANT`）

同一台 M1 Pro、同一份权重、22 个不同障碍裁剪、2 轮 24 次请求实测：

| `APXINF_CLEF_VARIANT` | 单次请求 | 相对基线 | 说明 |
| --- | ---: | ---: | --- |
| `reference` | 2,458 ms | 1.00× | 纯 GPU 参考实现 |
| `auto` | 1,853 ms | 0.75× | 默认：M1 Pro 上选 GPU-only 的 `Gpu` 组合，其余芯片走 reference —— 本版本不会自动选择任何 ANE 组合 |
| `gpu-ane-columns` | **1,446 ms** | **0.59×（快 1.70×）** | GPU + 神经引擎列切分，**最快**；首次 Core ML 编译约 63–69 s |

> **说明**：`gpu-ane-columns` 前几次请求需走完 32 层预热（2.3–3.4 s），进入稳态后稳定在 ~1.44 s。`auto` 在本 Demo 钉住的版本上**不会**选择 ANE 组合：M1 Pro（`applegpu_g13s`）选 GPU-only 的 `Gpu`，其余芯片（含 M2 `applegpu_g14g`、M4 `applegpu_g16g`）一律走 reference，并打印 `Clef: no optimized composition is qualified on …`。要跑 GPU + ANE，需显式设 `APXINF_CLEF_VARIANT=gpu-ane-columns` —— 它的 `auto` 资格在本 Demo 未依赖的分支上。

## 已验证硬件

下表所有 GPU + ANE 数字都是显式 `gpu-ane-columns` 组合（不是 `auto` 回退），三台机器用同一条命令测得：

```sh
# 与「无头命令行复现」相同的 MLX/DYLD 导出，再显式指定组合：
export APXINF_DECIDE_CMD="$PWD/target/release/clef-decide-server \
  --model $HOME/Models/clef-flash-4bit-b5adbe2 --model-variant gpu-ane-columns"
# joint 列：export MARIO_CLEF_PROTOCOL=joint
.venv/bin/python examples/mario_demo/evaluate.py \
  --policy clef --seed 0 --max-decisions 25 --out <新建目录>
```

| Apple Silicon | GPU 架构 | 已验证流程 | GPU + ANE · `separate` | GPU + ANE · `joint` | `auto` · `separate` |
| --- | --- | --- | ---: | ---: | ---: |
| **M1 Pro**（MacBook Pro，16 GB） | `applegpu_g13s` | `./run.sh` · 网页 · `--preview` · 无头 | **5,185 ms** | **3,681 ms** | 5,449 ms（`Gpu`，无 ANE） |
| **M4**（Mac mini，16 GB） | `applegpu_g16g` | `./run.sh` · 网页 · 无头 —— 只装 CLT 的 mini 需加 `SDKROOT=…MacOSX26.5.sdk` | **4,821 ms** | **3,280 ms** | 4,994 ms（reference） |
| **M2**（MacBook Air，16 GB） | `applegpu_g14g` | `./run.sh` · 网页 · 无头 —— crates.io 12-02 卡死、12-03 正常 | 13,240 ms ⚠ | 13,229 ms ⚠ | 受温漂支配 ⚠ |

*全部基于当前钉住版本（`infinigence/ApxInf@a8f0202`），单决策中位，2026-12-03。`separate` = Demo 默认（3 张放大裁图、3 次请求）；`joint` = `MARIO_CLEF_PROTOCOL=joint`（同样 3 张图合一次请求 —— 每道题都看到全部 3 张图，概率轻微漂移，轨迹变为 18 步全跑）。GPU + ANE 在 `separate` 下比 `auto` 快约 5%（M1 Pro）与 4%（M4），`joint` 下差距更明显，两台有风扇机器延迟稳定（离散度 <2%）。*

⚠ *M2 Air —— 无风扇机器上的温漂大于组合之间的差异。2026-12-02 刚重启后，reference（`auto`）整局测得 8,958 ms/决策；连续跑约 18 分钟 GPU + ANE 局之后，同一二进制、同一组合测得 24,232 ms/决策（2.7×），中间的 GPU + ANE 手臂约 13.2 s。为此启动过 A/C/C/A 交错对照（每臂 5 决策、臂间冷却 120 s、起始冷却 12 分钟），但因同一台机器上另一个会话正在批量 `rm -rf`，load average 冲到 19–69，所有手臂数据作废，已中止。要在 Air 上比较 ANE 与 reference，须等机器空闲重跑配对对照。更轻的合并单图 harness（每决策 1 张 96×80 图、1 次请求）在 11 月测得同一 M2 GPU + ANE 路径约 2.9 s/决策；阈值与步幅配置因机器而异（M2 宜 `run=3`，M1 Pro 宜 `run=4`），换机器必须重新确认。*

#### 复现头条数字（single 合并单图）

上文头条表是**调优过的 single 合并单图配置**（`vision=single`：每决策 1 张 96×80 宽裁图、1 次请求，`v035` 步幅与阈值）—— 与「已验证硬件」表默认的 3 裁图协议不是同一个负载，后者每决策 3 倍视觉输入。仓库已把这套 harness 移植为 [`examples/mario_demo/mario_bench.py`](examples/mario_demo/mario_bench.py)，记录的 profile 在 [`examples/mario_demo/profiles/`](examples/mario_demo/profiles/)：

```sh
export MLX_ROOT="$PWD/.venv/lib/python3.11/site-packages/mlx"
export DYLD_LIBRARY_PATH="$MLX_ROOT/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
export APXINF_DECIDE_CMD="$PWD/target/release/clef-decide-server \
  --model $HOME/Models/clef-flash-4bit-b5adbe2 --model-variant gpu-ane-columns"
# 若改用 evaluate.py：另设 MARIO_VISION_MODE=single MARIO_CLEF_PROTOCOL=single

.venv/bin/python examples/mario_demo/mario_bench.py --mode all
```

`--mode all` 依次打 `single` / `joint` / `separate` 延迟探针，再用 `v035`、`v042` 跑整局
（均 `single` 协议）。2026-12-03 用 Demo 自带 harness 实测：

| 机器 | `v035` 整局 | `single` 探针 | 条件 |
| --- | --- | ---: | --- |
| **M1 Pro** | 39 步 · x=3161 · **通关** · 110.8 s · 2,917 ms/决策 | 2,132 ms | 负载中等，机身因整早连续跑局已预热 |
| **M4**（mini） | 39 步 · x=3161 · score 800 · **通关** · **86.5 s** · **2,214 ms/决策** | 2,196 ms | 空闲（load 1.3），有风扇 |
| **M2**（Air） | 39 步 · x=3161 · **通关** · 391.2 s · 8,961 ms/决策 | 8,247 ms | load 18→50（Spotlight 正在为一次批量删除重建索引） |
| *2026-11-06 记录* | *39 步 · 通关 · 98.1 s · 1,838 ms* | *1,891 ms* | *调优机* |

**三颗芯片都复现了整局通关**；记录中的延迟由空闲短测复现（M1 Pro 2,132 ms vs 记录 1,891；此前 M2 空闲短测 3,106 ms vs 记录 ~2,985），而 39 步整局跟随机身温度与系统负载变化 —— 空闲有风的 M4 只用 **86.5 s，比记录的 98.1 s 还快**。Profile 是按机器调的：`v035` 是通关 profile；`v042` 今天在三台机器上都死于 x=1964–2764（11 月它在 M1 Pro 上就死于 x=2764）。

---

## 快速上手

### 方式一：15 秒极速预览模式（无需下载 9B 权重，无需编译 Rust）

想先体验互动马里奥网页、观察三张视觉裁剪框，并用「内存真值 / 随机跳 / 只跑不跳」策略试玩？不需要下载模型、不需要编译 Rust —— 首次启动只从 PyPI 拉取模拟器与网页依赖（约 1 分钟）：

```sh
git clone https://github.com/qhy991/apxinf-mario-demo.git
cd apxinf-mario-demo
./run.sh --preview
```

打开 **<http://127.0.0.1:8766>**（页面右上角支持一键切换 **中文 / EN**）。

### 方式二：一条命令启动完整 9B 本地 Metal + ANE 推理

先一次性下载好模型权重（见[下载模型权重](#下载模型权重)，约 5.8 GiB），然后：

```sh
./run.sh
```

打开 **<http://127.0.0.1:8766>**，把策略切到 **ApxInf Clef 本地**，点击「重开」→「自动」（或「单步」）。

首次运行 `run.sh` 会自动完成：
1. 用 `uv` 创建 `.venv`（Python 3.11；本机没有 Python 时 uv 会自动下载托管版），安装 NES 模拟器、Web 服务与 MLX 0.32.3 C++ SDK；
2. 编译 Rust 决策服务 `target/release/clef-decide-server`（依赖 [`qhy991/apxinf-metal`](https://github.com/qhy991/apxinf-metal)，首次约需几分钟）；
3. 启动本地网页 —— 之后本地 `clef` 推理全程 **100% 离线**，秒开直连。

> `run.sh` **不会**下载模型；它在编译**之前**检查权重目录 —— `APXINF_CLEF_MODEL` 指错时一两秒内就失败，而不是白等一次完整编译 —— 并在首次启动时若缺 `preprocessor_config.json` 则自动由 `processor_config.json` 派生。权重只需按下文下载一次。

### 运行前提

| 项目 | 要求 |
| --- | --- |
| 机器 | Apple Silicon Mac（Metal + Core ML / ANE）；**建议 16 GB 内存** —— 已在 M1 Pro 16 GB 上验证（权重约 5.8 GiB，另需视觉塔激活等运行时内存） |
| 工具 | Xcode Command Line Tools、Rust (`stable`)、[uv](https://docs.astral.sh/uv)。预览模式仅需 `uv`；无需系统 Python（uv 会安装 3.11） |
| 模型权重 | `Clef Flash 4-bit` 导出目录 —— 见[下载模型权重](#下载模型权重) |
| 磁盘 | 预留约 10 GB：权重 5.8 GiB + `.venv` + Rust 编译产物 + 包缓存 |
| 网络 | **仅首次运行需要**：PyPI（Python 依赖）、crates.io + GitHub（Rust 依赖）、Hugging Face（权重）。之后本地 `clef` 推理完全离线（可选的 `jev` 策略本就是云端） |
| ROM 说明 | `run.sh` 会安装 `gym-super-mario-bros`，ROM 由该包自带；**本仓库不含、不复制、不分发任何 ROM** |

首次运行前，建议在登录 shell 里核对工具链：

```sh
xcode-select -p      # → /Library/Developer/CommandLineTools
rustc --version      # → rustc 1.x
uv --version
command -v cargo uv  # 两者都必须打印出路径
```

> **Shell `PATH`**：`run.sh` 从 `PATH` 调用 `uv` 和 `cargo`，它们通常位于 `~/.local/bin` 与 `~/.cargo/bin`，登录 shell 会自动加入，但 IDE 里开的终端或 `sh -c` 往往不会（表现为 `run.sh: cargo: command not found`）。若上面某条为空：执行 `source "$HOME/.cargo/env"`，并把 `~/.local/bin` 加入 `PATH`。

### 下载模型权重

一次即可，约 5.8 GiB。Demo 运行的是 **Cloudflare Clef Flash 的 4-bit MLX 导出**（[`mlx-community/clef-flash-4bit`](https://huggingface.co/mlx-community/clef-flash-4bit)）—— 正是上文实测成绩所用的那一版。该仓库公开、无需 Hugging Face token，且放在本仓库之外：

```sh
MODEL_DIR="$HOME/Models/clef-flash-4bit-b5adbe2"

# --with socksio：部分机器把 ALL_PROXY 设成 SOCKS 地址，hf CLI 的 httpx
# 客户端在这些机器上必须有 socksio 才能构造（即使实际流量走 HTTP 代理）。
uvx --with socksio --from huggingface_hub hf download mlx-community/clef-flash-4bit \
  --revision b5adbe2c3a95200d4bf04a0727c8ec457157d5e1 \
  --local-dir "$MODEL_DIR"

# 走 run.sh 时这一步由它在首次启动时自动完成；只有绕过 run.sh
# 直接驱动 clef-decide-server / evaluate.py 才需要手动执行。
# ApxInf 要求 preprocessor_config.json 是扁平的图像处理器对象，
# 而 MLX 导出把同一份契约嵌在 processor_config.json 的 image_processor 下。
python3 - <<'PY'
import json, pathlib
d = pathlib.Path.home() / "Models" / "clef-flash-4bit-b5adbe2"
p = json.loads((d / "processor_config.json").read_text())
(d / "preprocessor_config.json").write_text(
    json.dumps(p.get("image_processor", p), indent=2) + "\n"
)
PY
```

- 固定 `b5adbe2…` 版本，是因为上文 2.04× 的成绩就是在这些文件上测得的，默认目录名里的后缀正是它。`hf download` 中断后可续传。
- 想放在别处？`APXINF_CLEF_MODEL=/path/to/export ./run.sh`。目录内需包含 `config.json`、`model-*.safetensors` 分片及 `model.safetensors.index.json`、`joint_head.safetensors` 及 `joint_head_config.json`、`tokenizer.json` 与 `preprocessor_config.json`。
- **不要**指向原始 bf16 版 [`Cloudflare/clef-flash`](https://huggingface.co/Cloudflare/clef-flash)（约 19 GB）：本 Demo 需要的是 4-bit 导出。
- 这是唯一与模型有关的联网步骤；NES ROM 来自 `gym-super-mario-bros`，与这里无关。
- **传输耗时差异极大。** 普通宽带几分钟即可；部分企业网会把 HF CDN 限速到 1 MB/s 以下 —— 作者网络 2026-12-03 实测 M2 Air 与 M4 mini 均只有 0.4–0.7 MB/s（5.8 GiB 要数小时）。请放后台下载，`hf download` 可续传。

> **MLX C++ SDK 对齐**：ApxInf 的 Metal 桥接在编译期依赖 MLX 0.32.3 头文件与库（`MLX_ROOT`），运行期需加载同一份 `libmlx.dylib`（`DYLD_LIBRARY_PATH`）。pip 的 `mlx` wheel 已内置全套 SDK（`site-packages/mlx/{include,lib}`），`run.sh` 会自动绑定；如需指定自定义路径：
> ```sh
> MLX_ROOT=$(python3 -c 'import mlx, os; print(os.path.dirname(mlx.__file__))') ./run.sh
> ```
> `run.sh` 的默认 `MLX_ROOT` 假定它自己创建的 Python 3.11 venv；若 `.venv` 是用其他 Python 版本建的，需要显式指定 `MLX_ROOT`。

---

## 工作原理：三张裁图、三个问题、零作弊

```mermaid
flowchart TD
    A["模拟器在马里奥落地时暂停"] --> B["按脚面定位裁出 3 块区域（水平偏移 +16 px）"]
    B --> C["最近邻整数放大到 280–1568 px 并编码 PNG"]
    C --> D["写入常驻 Rust 决策进程 stdin（JSONL）"]
    D --> E["ApxInf Metal + ANE：视觉塔 → 骨干网 → 三个二元概率"]
    E --> F{"任一概率 > 阈值？"}
    F -- "是" --> G["长跳：右+B (1帧) → 右+A+B (22帧) → 右+B (4帧)"]
    F -- "否" --> H["向右跑：右+B (6帧)"]
    G --> I["保持右+B 等落地（最多 90 帧）→ 下一步决策"]
    H --> I
```

三个裁剪区域（相对马里奥脚面，水平偏移 `+16 px`）：

| 视觉问题 | 原始 NES 裁剪 | 相对脚面 Top | 放大后输入 |
| --- | --- | ---: | --- |
| **前方有敌人吗？** | `64 × 80` | `-48 px` | `320 × 400` |
| **前方有管子、砖块或台阶吗？** | `64 × 48` | `-48 px` | `384 × 288` |
| **前方地板有坑吗？** | `96 × 64` | `-32 px` | `480 × 320` |

默认 `separate` 协议下每个问题只看自己对应的 UUID 裁图（每步 3 次请求）；设置 `MARIO_CLEF_PROTOCOL=joint` 可将三图三问合并为单次请求。PNG 解码、张量布局与视觉 token 展开全部由 Rust ApxInf 侧完成。

---

## 环境变量一览

| 变量 | 默认值 | 作用 |
| --- | --- | --- |
| `APXINF_CLEF_MODEL` | `~/Models/clef-flash-4bit-b5adbe2` | 本地 Clef Flash 4-bit 权重目录 |
| `APXINF_CLEF_VARIANT` | `auto` | ApxInf Metal 档位（`reference` / `auto` / `gpu-ane-columns`） |
| `MARIO_PORT` | `8766` | 本地网页端口 |
| `MARIO_PREVIEW` | `0` | 设为 `1`（或传 `--preview`）免编译免权重启动互动 UI |
| `MARIO_VENV` | `.venv` | Python 虚拟环境路径 |
| `MLX_ROOT` | venv 中的 `mlx` | MLX 0.32.3 C++ SDK 目录（`include/` + `lib/`） |
| `MARIO_CLEF_WARM_START` | `1` | 重开时即预热权重，避免首步背负加载延迟 |
| `MARIO_CLEF_PROTOCOL` | `separate` | `separate`（单图单问 × 3）· `joint`（三图合一次）· `single`（一张合并图、三问一次请求） |
| `MARIO_VISION_MODE` | `separate` | `single` 会加上 single 协议所需的宽裁图 `all`（须在 bridge 导入前设置；`mario_bench.py` 改由 profile 设置） |
| `MARIO_CROP_<NAME>` | 各题默认 | 该题裁图窗口的 `dx,width` 覆盖 |
| `MARIO_SHORT_JUMP_FRAMES` / `MARIO_SHORT_JUMP_TAIL_FRAMES` | 不设 | 增加调优 profile 使用的 `jump-short` 固定动作 |
| `MARIO_WAIT_FRAMES` | 不设 | 增加调优 profile 使用的 `wait` 固定动作 |
| `APXINF_DECIDE_TIMEOUT` / `APXINF_LOAD_TIMEOUT` | `180` / `600` s | 单次决策 / 首次加载超时上限 |
| `APXINF_WORKER_STDERR` | 丢弃 | 可选：将决策进程 stderr 落盘便于排障 |
| `APXINF_DECIDE_TIMING_FILE` | 不写 | 可选：退出时写出 spawn / ready / 首步响应时间 JSON |
| `TYPESAFE_API_KEY` | 不设 | 仅云端 Jev 策略（`--policy jev`）与涂鸦热身使用；缺省时回退读取权限为 `0600` 的 `~/.config/typesafe.env`。本地 `clef` 策略绝不读取 |
| `MARIO_API_LEDGER` | `devlocal/mario-demo/api-ledger.jsonl` | 云端 Jev 路径的文件锁尝试账本（400 次请求上限） |

---

## 无头命令行复现一整局

无需打开浏览器，直接命令行跑完整评估并导出逐步 JSON。请先至少跑过一次 `./run.sh`（它会编译出二进制并建好 venv），并手动补上 `run.sh` 会设置的那两个 MLX 路径 —— 二进制没有内嵌 rpath：

```sh
# MLX 0.32.3 C++ SDK：`cargo build` 用头文件，运行期加载 libmlx.dylib。
export MLX_ROOT="$PWD/.venv/lib/python3.11/site-packages/mlx"
export DYLD_LIBRARY_PATH="$MLX_ROOT/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"

export APXINF_DECIDE_CMD="$PWD/target/release/clef-decide-server \
  --model $HOME/Models/clef-flash-4bit-b5adbe2 --model-variant auto"
.venv/bin/python examples/mario_demo/evaluate.py \
  --policy clef --seed 0 --max-decisions 25 --out /tmp/clef-run.json
```

- 这里最常见的失败就是漏掉 `MLX_ROOT`/`DYLD_LIBRARY_PATH`：`dyld: Library not loaded: @rpath/libmlx.dylib … no LC_RPATH's found`。详见[排障](#排障)。
- `--policy clef`：本地 ApxInf Metal + ANE 推理
- `--policy run|random|truth`：三条不调模型的本地对照（只跑 / 固定种子随机 / RAM 内存真值标签）
- `--policy jev`：可选云端对照（需 `TYPESAFE_API_KEY`，其他策略绝不触发网络请求）

---

## 排障

**`run.sh: cargo: command not found`（或 `uv` 报同样错误）。** 当前 shell 不是登录 shell，`~/.cargo/bin` / `~/.local/bin` 不在 `PATH` 里。执行 `source "$HOME/.cargo/env"`，把 `~/.local/bin` 加入 `PATH`，或新开一个登录 shell；之后 `command -v cargo uv` 必须都能打印出路径。

**链接阶段报 `tapi error: malformed file` / `unknown architecture arm64e.x1`**（编译 `nes-py` 或任意 `apxinf-*` build script 时）。只装了 Command Line Tools、没有完整 Xcode 的 Mac，自带的 `ld`（ld-1267）比当前 SDK 旧：macOS 27 SDK 的 `.tbd` 用到了它不认识的 `arm64e.x1` 架构。`./run.sh` 现在会自己探一次真实链接，失败就回退到 `ld` 能处理的最新 SDK（通常是 `MacOSX26.5.sdk`），照常跑即可；手动 cargo 编译时才需要显式写 `SDKROOT=…`。仍建议装推荐更新（`softwareupdate --list` 后执行 `sudo softwareupdate --install "Command Line Tools for Xcode 27.2-27.2"`）—— 不装的话该机每次编译都要付回退的代价。

**`cargo` 拉取 registry 时卡死：`transfer too slow: failed to transfer more than 10 bytes in 30s` / `Empty reply from server`。** Rust 编译必须访问 `index.crates.io` 与 `static.crates.io`；在部分企业 VPN / 代理下，即使 `curl https://github.com` 正常，这两个域名的传输也会挂住。先试 `CARGO_HTTP_MULTIPLEXING=false CARGO_HTTP_TIMEOUT=300 CARGO_NET_RETRY=10 ./run.sh`（强制 HTTP/1.1），或在 `~/.cargo/config.toml` 里配置 crates.io 镜像（`rsproxy.cn` 或单位镜像），或换一个能直连 crates.io 的网络。Python 侧不依赖 crates.io，只有 Rust 这一步需要。这类卡死是网络与时段问题，不是芯片能力问题：M2 测试机上 2026-12-02 卡了几个小时，同一台机器第二天就把钉住的版本正常编了出来。若某台机器仍然编不了，用另一台同系统 Apple Silicon Mac 编出的 `clef-decide-server` 可以直接在本机运行（硬件说明里 2026-12-02 的 reference 测量就是这样来的）。

**`hf download` 报 `Using SOCKS proxy, but the 'socksio' package is not installed`。** 你的 shell 把 `ALL_PROXY` / `all_proxy` 设成了 `socks5://…` 地址；`hf` CLI 的 httpx 客户端在这些机器上必须有 `socksio` 才能启动，即便实际流量走 HTTP 代理。改用[下载模型权重](#下载模型权重)里的 `--with socksio` 写法；若同时配置了 HTTP(S) 代理，也可以直接去掉 SOCKS 变量（`env -u ALL_PROXY uvx …`）。

**worker 打印 `Clef: no optimized composition is qualified on "applegpu_g14g"` / `"applegpu_g16g"`（或类似内容）。** 在本 Demo 钉住的版本上属预期：`auto` 不会选择任何 ANE 组合（见变体说明）。改设 `APXINF_CLEF_VARIANT=gpu-ane-columns`；若此时 GPU + ANE 反而比 `auto` 慢，多半是无风扇机器正在降频 —— 见[已验证硬件](#已验证硬件)的散热说明。

**`dyld: Library not loaded: @rpath/libmlx.dylib … no LC_RPATH's found`。** `clef-decide-server` 链接时没有写入 rpath，`libmlx.dylib` 来自 venv 里的 `mlx` wheel。`./run.sh` 会替你设置 `DYLD_LIBRARY_PATH`；手动跑二进制或 `evaluate.py` 时，请照[无头命令行复现](#无头命令行复现一整局)先导出这两个变量。

**`cargo build` 在 `apxinf-mlx/build.rs` 处 panic（提示 `MLX_ROOT`）。** 编译需要带 `include/` 与 `lib/` 的 MLX 0.32.3 C++ SDK，直接用 venv 里那份：

```sh
export MLX_ROOT="$PWD/.venv/lib/python3.11/site-packages/mlx"
export DYLD_LIBRARY_PATH="$MLX_ROOT/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
cargo build --release --locked --bin clef-decide-server
```

**`no checkpoint at …`。** 权重目录不存在 —— 按[下载模型权重](#下载模型权重)操作。`run.sh` 现在在 Rust 编译**之前**检查，一两秒内就会失败。

**`load: …/preprocessor_config.json: No such file or directory`。** 权重目录缺少图像处理器文件。`./run.sh` 启动时会自动由 `processor_config.json` 派生；绕过 `run.sh` 时改执行[下载模型权重](#下载模型权重)里的那段 `python3`。

**首次 `gpu-ane-columns` 请求看似卡住 60–90 秒。** 属正常：Core ML 会在最初几次请求里编译各层 plan（冷启动约 63–69 秒），之后热缓存直接复用，耗时回落（M1 Pro 上约 2.3–3.4 秒 → ~1.44 秒）。`MARIO_CLEF_WARM_START=1`（默认）只是把**权重加载**挪到「重开」阶段，并不会跳过这段 plan 编译预热。首次加载看 `APXINF_LOAD_TIMEOUT`（默认 600 秒），单次决策看 `APXINF_DECIDE_TIMEOUT`（默认 180 秒）。

**`Port 8766 is already in use`。** 用 `MARIO_PORT=8767 ./run.sh`，或先停掉上一个 server。

**页面提示本地决策进程启动失败。** 把 worker 自己的输出留下来：`APXINF_WORKER_STDERR=/tmp/clef-worker.log ./run.sh`，需要时再加 `APXINF_DECIDE_TIMING_FILE=/tmp/clef-timing.json` 记录 spawn / ready / 首步响应时间。首次冷启动慢时，可调高 `APXINF_DECIDE_TIMEOUT`（默认 180 秒）与 `APXINF_LOAD_TIMEOUT`（默认 600 秒）。

---

## 目录结构

```text
run.sh                          一条命令入口（完整本地 9B 推理 或 --preview 15秒预览）
Cargo.toml                      唯一引擎依赖：qhy991/apxinf-metal (mlx, coreml)
src/bin/clef-decide-server.rs   常驻本地 JSONL 决策进程
assets/                         中英双语 M1 Pro 同屏对比动图与成绩卡片
examples/mario_demo/            NES 桥接、中英双语街机网页、本地/云端后端、评估脚本与单测
examples/mario_demo/mario_bench.py   调优延迟/整局 harness（single/joint/separate）+ 记录的 profiles
examples/mario_demo/profiles/        调优 profile（v035 可通关；`metrics` 为 11 月调优机的记录）
examples/drawing_game/          可选热身页「涂鸦侦探」（云端 Jev 路径）
requirements-mlx.txt            MLX 0.32.3 C++ SDK 版本锚
```

---

## 关联项目

- **[EngineTailor](https://github.com/qhy991/EngineTailor)** —— 自动化大模型推理引擎优化框架（支持 `codex` / `claude` / `agy` 多 Agent 与 Humanize 编排、139 条 CUDA & Apple Silicon 实证优化 Recipe、严格数值与语义验收门禁）。
- **[apxinf-metal](https://github.com/qhy991/apxinf-metal)** —— 驱动 `clef-decide-server` 的 Rust + Metal + Core ML 端侧推理后端。

---

## 许可与边界

- **非商业许可**：本仓库原创代码采用 **[PolyForm Noncommercial License 1.0.0](LICENSE)**（`PolyForm-Noncommercial-1.0.0`），仅限非商业用途；如需商业授权请联系作者。
- **不含 ROM**：本仓库不含游戏 ROM，也不提供下载脚本；是否安装 `gym-super-mario-bros` 由使用者自行决定。
- **不含权重与密钥**：不包含任何模型权重或云端凭据。
- **第三方致谢**：移植的游戏规则、裁剪区域与 RAM 标注口径详见 [`examples/mario_demo/NOTICE`](examples/mario_demo/NOTICE)、[`examples/mario_demo/LICENSE-FluidUse`](examples/mario_demo/LICENSE-FluidUse) 与 [`examples/mario_demo/RAM.md`](examples/mario_demo/RAM.md)。
