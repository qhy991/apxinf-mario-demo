# 马里奥 · 三个视觉问题

本地 NES 模拟器 + **本地** ApxInf Clef 模型。模型每步只看三张裁剪图，回答三个问题
——前方有没有敌人、有没有管子/砖块/台阶、脚下有没有坑。按键、阈值、宏动作、
截图和地面定位全由代码负责：模型不控制模拟器，不读 RAM，也不规划按键序列。

推理在本机 Metal/Core ML 上跑，三张裁剪图不出机器，不需要任何云端凭据。

```sh
./run.sh
```

然后打开 <http://127.0.0.1:8766>，把中间的策略选成 **本地 ApxInf（clef）**，点「重开」。

第一次运行 `run.sh` 会依次：建 `.venv`（Python 3.11）→ 装模拟器与 MLX C++ SDK →
编译 ApxInf 决策进程（几分钟）→ 启动网页。之后每次都直接起页面。

## 前提

| | 要求 |
| --- | --- |
| 机器 | Apple Silicon Mac（走 Metal 与 Core ML） |
| 工具 | Xcode Command Line Tools、Rust（stable）、[uv](https://docs.astral.sh/uv) |
| 模型 | 一个 Clef Flash 4-bit 导出目录。默认 `~/Models/clef-flash-4bit-b5adbe2`，用 `APXINF_CLEF_MODEL` 改 |
| 网络 | 只在首次 `cargo build` 需要（拉 ApxInf）。跑起来之后完全离线 |
| ROM | `gym-super-mario-bros` 自带 ROM，**是否安装由读者自己决定**。本仓库不含、不复制、不分发 ROM |

`run.sh` 会在缺少 venv 时用 uv 建一个 Python 3.11 环境并安装
`examples/mario_demo/requirements.txt`（gym-super-mario-bros 7.4.0 / nes-py 8.2.1 /
gym 0.26.2 / numpy 1.26.4 / Pillow 13.0.0）和 `requirements-mlx.txt`（mlx 0.32.3）。

MLX 有两件事要一致：ApxInf 的 Metal bridge 在**编译期**要用 MLX 0.32.3 的 C++ 头文件
与库（`MLX_ROOT`），**运行期**要能从同一个地方加载 `libmlx.dylib`
（`DYLD_LIBRARY_PATH`）。pip 的 mlx wheel 就带这套 SDK（`site-packages/mlx/{include,lib}`），
所以 `run.sh` 直接指向 venv 里的那一份。若你自己装了别处的 MLX：

```sh
MLX_ROOT=$(python3 -c 'import mlx, os; print(os.path.dirname(mlx.__file__))') ./run.sh
```

## 环境变量

| 变量 | 默认 | 作用 |
| --- | --- | --- |
| `APXINF_CLEF_MODEL` | `~/Models/clef-flash-4bit-b5adbe2` | checkpoint 目录 |
| `APXINF_CLEF_VARIANT` | `auto` | ApxInf 的 Metal 档位，见下表 |
| `MARIO_PORT` | `8766` | 网页端口 |
| `MARIO_VENV` | `.venv` | Python 环境位置 |
| `MLX_ROOT` | venv 里的 mlx | MLX C++ SDK |
| `MARIO_CLEF_WARM_START` | `1` | 重置时就加载权重（而不是第一步才加载，让首步不背这段延迟） |
| `MARIO_CLEF_PROTOCOL` | `separate` | `separate` = 三个问题各发一张图；`joint` = 三图三问合成一次请求 |
| `APXINF_DECIDE_CMD` | `run.sh` 设好 | 页面为 `clef` 策略拉起的决策进程命令行 |
| `APXINF_DECIDE_TIMEOUT` / `APXINF_LOAD_TIMEOUT` | 180 / 600 s | 单次决策 / 首次加载的上限 |
| `APXINF_WORKER_STDERR` | 丢弃 | 把决策进程的 stderr 落到文件，排查加载失败时用 |
| `APXINF_DECIDE_TIMING_FILE` | 不写 | 关闭时写一份 spawn/ready/首次响应的时间 JSON |

## 三档速度

同一台 M1 Pro、同一份权重、22 个不同的障碍裁剪、2 轮 24 次请求（2026-11-27 实测）：

| `APXINF_CLEF_VARIANT` | 每次请求 | 相对基线 | 说明 |
| --- | --- | --- | --- |
| `reference` | 2458 ms | 1.00 | GPU-only 参考实现 |
| `auto` | 1853 ms | 0.75 | 默认：按机器资格自动选档 |
| `gpu-ane-columns` | **1446 ms** | 0.59 | GPU + 神经引擎分列，**最快**；权重加载 63–69 s |

整局（11 步、同种子同动作、x→313、122 帧）的每步决策耗时：`reference` 8.07 s、
`auto` 6.34 s、`gpu-ane-columns` 5.80 s——每步还摊着模拟器与客户端固定开销，所以比值比
单请求那栏小。

两点提醒：`gpu-ane-columns` 第一档请求偏慢（2005 ms，前六次在 2.3–3.4 s），跑到 32 层
都预测过一遍进入稳态后才落到 ~1.44 s；本机绝对值在不同日子会漂 15–25%，要比较就
同一天交替测。

## 它怎么工作

每一步是这样一个环：

```text
模拟器暂停推进
   ↓ 按脚面定位裁三块（16 px 水平偏移）
   ↓ 每块最近邻整数放大到 Jev 的 280–1568 px 要求，编码成 PNG
   ↓ 一行 JSONL 写进决策进程的 stdin
        {"id":1,"state":"...","questions":{...},"images":["<base64>",...]}
   ↓ ApxInf：vision_preprocess → 视觉塔 → 把图像行拼进 prompt → backbone → 三个 noul
   ↓ {"id":1,"answers":{"enemy":{"noul":0.42},...},"latency_ms":2710.5}
任一概率 > 0.5 → 长跳，否则跑
   ↓ 跑 = 右+B 六帧；长跳 = 右+B 一帧 + 右+A+B 22 帧 + 右+B 四帧
   ↓ 继续右+B 等落地，最多 90 帧；仍未落地就停（不会偷偷改动作，也不会向空中截图提问）
```

三个裁剪区域（相对脚面，水平偏移 16 px）：

| 问题 | 原图区域 | 相对脚面的 top | 放大后 |
| --- | --- | --- | --- |
| 敌人 | 64×80 | −48 | 320×400 |
| 管子、砖块或台阶 | 64×48 | −48 | 384×288 |
| 地板中的坑 | 96×64 | −32 | 480×320 |

三块图各自带一个 UUID，在对应问题的 instructions 里引用。`separate` 协议下这是三次
请求，保证「每个问题只看自己那张图」的语义；`joint` 把它们合起来，更省但每问都看得见
全部三张图。

判定完全在 ApxInf 侧：图像容器解码、布局、dtype、图像 token 展开都由模型负责，
页面只交 RGB8 像素与尺寸。

## 目录

```text
run.sh                          一条命令：环境 + 编译 + 起页面
Cargo.toml                      唯一依赖 = ApxInf
src/bin/clef-decide-server.rs   常驻决策进程（demo 侧客户端，不属于 ApxInf）
examples/mario_demo/            游戏页面、模拟器、本地/云端后端、评估脚本
examples/drawing_game/          涂鸦侦探热身页（纯云端 Jev 路径）
requirements-mlx.txt            MLX C++ SDK 的版本锚
```

`examples/mario_demo/` 里几个值得一提的文件：`clef_local.py` 是本地后端（JSONL 协议、
进程生命周期、warm start 都在这里）；`backend.py` 决定某个策略走本地还是云端；
`evaluate.py` 是无人值守跑一整局的评估入口；`RAM.md` 记 RAM 真值标注的口径；
`NOTICE` 与 `LICENSE-FluidUse` 交代移植来源。

## 复现一整局

不用开网页，直接让模型自己玩：

```sh
export APXINF_DECIDE_CMD="$PWD/target/release/clef-decide-server \
  --model $HOME/Models/clef-flash-4bit-b5adbe2 --model-variant auto"
.venv/bin/python examples/mario_demo/evaluate.py \
  --policy clef --seed 0 --max-decisions 25 --out /tmp/clef-run.json
```

`--policy clef` 走本地 ApxInf；`--policy run|random|truth` 是三个不调模型的对照
（只跑 / 固定种子随机 / RAM 真值标签），`jev` 是云端对照（需要 `TYPESAFE_API_KEY`）。
输出 JSON 里 `steps` 每步都有位置、动作与三个概率。

世界 1-1、种子 0 下的已知结果：11 步、x 从 41 走到 313、122 帧、动作序列
`rrjrrrrrrjj`，最后在 x=313 被空中的 Goomba 撞掉。

## 与云端版的关系

页面里另一个标签「涂鸦侦探」和 `jev` 策略走的是 TypeSafe 云端 API，需要
`TYPESAFE_API_KEY`（或权限 0600 的 `~/.config/typesafe.env`）。密钥不进入页面、
不进入日志、不进入提交，也不要用命令行参数粘贴。这两条路径与本地 ApxInf 路径互不
影响：只有 `jev` 策略和手动提交涂鸦才会发出云端请求。

关卡判据、裁剪区域、阈值和宏动作都按 FluidUse 的公开实现移植，见
[`examples/mario_demo/NOTICE`](examples/mario_demo/NOTICE)；RAM 真值标注的口径见
[`examples/mario_demo/RAM.md`](examples/mario_demo/RAM.md)。真值只是三个视觉问题的
程序化标签，不是最优通关求解器——它失败并不能推出所有固定跑跳序列都过不去。

## 许可与边界

- 本仓库原创代码仅限非商业用途，采用 [PolyForm Noncommercial License 1.0.0](LICENSE)（`PolyForm-Noncommercial-1.0.0`）许可，禁止任何商业用途；如需商业授权请联系作者。
- 本仓库**不含 ROM**，不提供下载游戏映像的脚本；模拟器与 ROM 由
  `gym-super-mario-bros` 包提供，装不装由你自己决定。
- 本仓库**不含模型权重**，也不含任何云端密钥。
- 移植来源与各自的许可见 `examples/mario_demo/NOTICE` 与
  [`LICENSE-FluidUse`](examples/mario_demo/LICENSE-FluidUse)。
- 截图、录屏、跑分产物属于过程文件，放 `devlocal/`，已被 git 忽略。
