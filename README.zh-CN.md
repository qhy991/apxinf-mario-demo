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
| `auto` | 1,853 ms | 0.75× | 默认：按芯片架构自动选择已验收的最优切分方案 |
| `gpu-ane-columns` | **1,446 ms** | **0.59×（快 1.70×）** | GPU + 神经引擎列切分，**最快**；首次 Core ML 编译约 63–69 s |

> **说明**：`gpu-ane-columns` 前几次请求需走完 32 层预热（2.3–3.4 s），进入稳态后稳定在 ~1.44 s。在 Apple M4（`applegpu_g16g`）上，`auto` 会自动切换为按量化误差排序的 INT8/FP16 ANE + Q4 GPU 神经元切分。

---

## 快速上手

### 方式一：15 秒极速预览模式（无需下载 9B 权重，无需编译 Rust）

想先体验互动马里奥网页、观察三张视觉裁剪框，并用「内存真值 / 随机跳 / 只跑不跳」策略试玩？直接跑：

```sh
git clone https://github.com/qhy991/apxinf-mario-demo.git
cd apxinf-mario-demo
./run.sh --preview
```

打开 **<http://127.0.0.1:8766>**（页面右上角支持一键切换 **中文 / EN**）。

### 方式二：一条命令启动完整 9B 本地 Metal + ANE 推理

```sh
./run.sh
```

打开 **<http://127.0.0.1:8766>**，把策略切到 **ApxInf Clef 本地**，点击「重开」→「自动」（或「单步」）。

首次运行 `run.sh` 会自动完成：
1. 用 `uv` 创建 `.venv`（Python 3.11），安装 NES 模拟器、Web 服务与 MLX 0.32.3 C++ SDK；
2. 编译 Rust 决策服务 `target/release/clef-decide-server`（依赖 [`qhy991/apxinf-metal`](https://github.com/qhy991/apxinf-metal)，首次约需几分钟）；
3. 启动本地网页 —— 之后全程 **100% 离线**，秒开直连。

### 运行前提

| 项目 | 要求 |
| --- | --- |
| 机器 | Apple Silicon Mac（Metal + Core ML / ANE） |
| 工具 | Xcode Command Line Tools、Rust (`stable`)、[uv](https://docs.astral.sh/uv)（预览模式仅需 `uv`） |
| 模型权重 | 本地 `Clef Flash 4-bit` 导出目录（默认 `~/Models/clef-flash-4bit-b5adbe2`，可用 `APXINF_CLEF_MODEL` 指定） |
| 网络 | 仅首次 `cargo build` 需要；编译后完全离线 |
| ROM 说明 | 由用户自行安装的 `gym-super-mario-bros` 包提供；**本仓库不含、不复制、不分发任何 ROM** |

> **MLX C++ SDK 对齐**：ApxInf 的 Metal 桥接在编译期依赖 MLX 0.32.3 头文件与库（`MLX_ROOT`），运行期需加载同一份 `libmlx.dylib`（`DYLD_LIBRARY_PATH`）。pip 的 `mlx` wheel 已内置全套 SDK（`site-packages/mlx/{include,lib}`），`run.sh` 会自动绑定；如需指定自定义路径：
> ```sh
> MLX_ROOT=$(python3 -c 'import mlx, os; print(os.path.dirname(mlx.__file__))') ./run.sh
> ```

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
| `MARIO_CLEF_PROTOCOL` | `separate` | `separate`（单图单问 × 3）或 `joint`（三图合一次） |
| `APXINF_DECIDE_TIMEOUT` / `APXINF_LOAD_TIMEOUT` | `180` / `600` s | 单次决策 / 首次加载超时上限 |
| `APXINF_WORKER_STDERR` | 丢弃 | 可选：将决策进程 stderr 落盘便于排障 |
| `APXINF_DECIDE_TIMING_FILE` | 不写 | 可选：退出时写出 spawn / ready / 首步响应时间 JSON |

---

## 无头命令行复现一整局

无需打开浏览器，直接命令行跑完整评估并导出逐步 JSON：

```sh
export APXINF_DECIDE_CMD="$PWD/target/release/clef-decide-server \
  --model $HOME/Models/clef-flash-4bit-b5adbe2 --model-variant auto"
.venv/bin/python examples/mario_demo/evaluate.py \
  --policy clef --seed 0 --max-decisions 25 --out /tmp/clef-run.json
```

- `--policy clef`：本地 ApxInf Metal + ANE 推理
- `--policy run|random|truth`：三条不调模型的本地对照（只跑 / 固定种子随机 / RAM 内存真值标签）
- `--policy jev`：可选云端对照（需 `TYPESAFE_API_KEY`，其他策略绝不触发网络请求）

---

## 目录结构

```text
run.sh                          一条命令入口（完整本地 9B 推理 或 --preview 15秒预览）
Cargo.toml                      唯一引擎依赖：qhy991/apxinf-metal (mlx, coreml)
src/bin/clef-decide-server.rs   常驻本地 JSONL 决策进程
assets/                         中英双语 M1 Pro 同屏对比动图与成绩卡片
examples/mario_demo/            NES 桥接、中英双语街机网页、本地/云端后端、评估脚本与单测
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
