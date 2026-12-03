# 马里奥：三个视觉问题

本地 Python 模拟器与网页，Jev 云端回答三个 Noul。模型只看前方的裁剪图片，
不控制模拟器、不读取 RAM、不规划按键序列。位置、是否落地、截图、阈值和按键由代码负责。
同页保留涂鸦侦探作为热身。

## 安装与运行

`gym-super-mario-bros` 自带 ROM。**由读者自己决定是否安装该包。**
本仓库不包含、不复制、不分发 ROM，也不提供下载游戏映像的脚本。
把示例环境放在仓库外，截图和录屏仅放 ignored 的 `devlocal/`。

已在 MacBook Air M2、16 GB、macOS 27.0.1、Python 3.11.16 上验证。仓库根目录的
`README.md` 有把这些步骤合成一条命令的版本（`./run.sh`，并会顺带编译本地 Clef 后端）：

```sh
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r examples/mario_demo/requirements.txt
.venv/bin/python examples/mario_demo/server.py
```

打开 <http://127.0.0.1:8766>。无需 GPU 模型，也不启动其他应用或 tmux 会话。
Python 包内原生 NES 模拟器在本机运行，模型推理在 TypeSafe 服务端。
安装版本固定为 gym-super-mario-bros 7.4.0、nes-py 8.2.1、gym 0.26.2、numpy 1.26.4。
旧 Gym 会打印维护提示，本次实际运行不需要修改第三方包。

服务端读取 `TYPESAFE_API_KEY`，未设置时读取权限为 `0600` 的
`~/.config/typesafe.env`。密钥不进入页面、日志或提交。不要在命令行参数里粘贴密钥。

页面提供四个策略。选择后点“重开”生效；“单步”执行一次地面决策；“自动”连续执行；
“暂停”等待当前步骤完成后停止。切换热身标签可以使用原来的涂鸦页面。
只有 Jev 策略和手动提交涂鸦会产生云端请求。

## 固定流程与对照

按照 FluidUse 源码的裁剪、问题、阈值和宏动作移植，详见 [NOTICE](NOTICE)。
`retro_bridge.py` 只作为参考阅读，没有复制它的 ROM 安装逻辑、lookahead 或学生模型。

三个区域都相对原桥的 RAM Y 加 32 所得脚面定位，水平偏移为16像素：

| 问题 | 原图区域 width×height | 相对脚面的 top | 最近邻放大后 |
| --- | --- | --- | --- |
| 敌人 | 64×80 | -48 | 320×400 |
| 管子、砖块或台阶 | 64×48 | -48 | 384×288 |
| 地板中的坑 | 96×64 | -32 | 480×320 |

保持原始裁剪，只调整整数放大倍数，使每边满足 Jev 的280–1568像素要求。
每张图通过独立 UUID 在对应问题的 instructions 中引用。三题合并成一次请求，
固定 `jev-1.14.0`，携带 `TypeSafe-Danger-Zone-Images: true`。

任一概率严格大于0.5就长跳，否则跑。跑为右+B六帧；长跳为一帧右+B、
22帧右+A+B、四帧右+B。之后继续右+B等落地，最多90帧；若仍未落地则停止，
不会偷偷改动作或继续向空中截图提问。模拟器在模型请求期间暂停推进。

- 只跑策略始终选择run。
- 随机策略在每次决策以0.5概率选择jump，固定随机种子。
- 内存真值策略把同一裁剪区域的RAM标签转为0/1，然后用相同阈值和动作。
- Jev策略只用三个模型概率。RAM标签仅用于评估，不发送给模型。

“真值”是三个视觉问题的程序化标签，不是最佳路线求解器。
即使它失败，也不能推导所有固定跑跳序列都不可能通关。

## 内存标签与复现

[RAM.md](RAM.md) 逐项列出 RAM map、反汇编出处、地址、格子映射、可见敌人过滤及边界。
标签限定 vanilla World 1-1，不推广到其他关卡。
敌人以可见Goomba/Koopa OAM图块与裁剪矩形相交为准，包括画面中仍可见的压扁敌人。
障碍排除背景、金币和隐藏砖；坑检查实际裁剪内 Y=208 的地板列，两行同时为空才算。
它们是矩形/格子重叠判据，不是逐像素分割或危险程度真值。

运行无API的实际帧核对：

```sh
.venv/bin/python examples/mario_demo/verify_ram.py \
  --output devlocal/mario-demo/ram-new
```

运行一局并保存每一步原帧、裁剪、RAM证据、概率与统计：

```sh
.venv/bin/python examples/mario_demo/evaluate.py \
  --policy truth --out devlocal/mario-demo/truth-new
.venv/bin/python examples/mario_demo/evaluate.py \
  --policy jev --max-decisions 8 --out devlocal/mario-demo/smoke-new
.venv/bin/python examples/mario_demo/evaluate.py \
  --policy jev --out devlocal/mario-demo/jev-new
```

另可选 `--policy run`、`--policy random --seed 0`。每局一次生命，死亡即结束，
最多200个决策。输出目录必须是新的；不覆盖旧失败，也不自动重开直到成功。
补充感知检查可对真值轨迹选出的负例及三个正例帧调用一次模型：

```sh
.venv/bin/python examples/mario_demo/audit_crops.py \
  --reference devlocal/mario-demo/truth-new --out devlocal/mario-demo/crops-new
```

所有新网页和评测的API尝试共用 `devlocal/mario-demo/api-ledger.jsonl`，
每次网络发送前以文件锁记账，达到400次就拒绝，包括429/529重试和本页涂鸦请求。
429/529退避后最多重试三次；其他失败暂停，不自动替换成真值答案。
不要删除或更换账本来绕过本轮限额。已独立启动的旧涂鸦服务不属于这个新服务器。
API失败未返回usage时，不能从本机判断其是否计费；账本保留此类尝试。

离线测试：

```sh
.venv/bin/python -m unittest discover \
  -s examples/mario_demo -p 'test_*.py'
```

## 本地 Clef（Metal）

`DECISION_BACKEND=clef`（或网页上的 clef 策略）不访问网络。`clef_local.py` 在本机常驻一个
`clef-decide-server` 进程，三张裁剪图经它的标准输入/输出往返，模型是本地 Clef 权重加
ApxInf 的 Metal 后端。后端只需要键盘输入，不需要 GPU 之外的服务。

```sh
# MLX 0.32.3 C++ SDK：cargo build 需要头文件，运行期需要 libmlx.dylib。
# 二者都由根 README 快速上手里 run.sh 建好的 venv 提供；忘记导出时，
# 编译会在 build.rs 处 panic，运行会报 dyld: @rpath/libmlx.dylib …。
export MLX_ROOT="$PWD/.venv/lib/python3.11/site-packages/mlx"
export DYLD_LIBRARY_PATH="$MLX_ROOT/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"

cargo build --release --locked --bin clef-decide-server
export APXINF_DECIDE_CMD="$PWD/target/release/clef-decide-server \
  --model <checkpoint> --model-variant reference --model-name metal_clef"
export DECISION_BACKEND=clef
.venv/bin/python examples/mario_demo/evaluate.py \
  --policy clef --out devlocal/mario-demo/clef-local
```

`<checkpoint>` 是权重目录：需含 `config.json`、`joint_head_config.json`、
`joint_head.safetensors`、`model-*.safetensors` 分片及索引、`tokenizer.json`，
以及 `preprocessor_config.json`。权重本身不在仓库内，按根 README
[下载模型权重](../../README.zh-CN.md#下载模型权重)获取（`hf download` 得到的
MLX 导出只带 `processor_config.json`，其 `image_processor` 字段需按根 README
说明解包成 `preprocessor_config.json`，否则加载会报该文件不存在）。首个 `ready`
行在权重加载完成后打印，`APXINF_LOAD_TIMEOUT` 默认 600 秒。每次决策的 `latency_ms` 从解码
图片开始计时，与基准一致。`--model-variant reference` 在任何 Metal 架构上都能运行；
`auto` 只在通过质量门槛的架构上选择优化组合。三题一次请求时每道题都会看到三张图，因此
`clef_local.py` 默认 `separate`：三道题、三次请求，每张图只回答它自己的问题。

### 复现 ANE+GPU 头条数字（single + 调优 profile）

当初的头条数字（M1 Pro 单决策约 1.9 秒、39 步通关）来自 **single 合并单图协议**
——每决策 1 张 96×80 宽裁图、1 次请求 —— 加 `v035` 调优 profile，而不是上面
`evaluate.py` 默认的 3 裁图 `separate` 路径；后者每决策 3 倍视觉输入，物理上到不了
1.9 秒。同目录的 `mario_bench.py` 是那套 harness 的移植，profile 在 `profiles/`：

```sh
export MLX_ROOT="$PWD/.venv/lib/python3.11/site-packages/mlx"
export DYLD_LIBRARY_PATH="$MLX_ROOT/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
export APXINF_DECIDE_CMD="$PWD/target/release/clef-decide-server \
  --model $HOME/Models/clef-flash-4bit-b5adbe2 --model-variant gpu-ane-columns"

.venv/bin/python examples/mario_demo/mario_bench.py --mode all
```

`--mode all` 依次打 `single` / `joint` / `separate` 延迟探针，再用 `v035`、`v042`
跑整局（均用 `single` 协议）。`v035` 的 run=4 帧、分题阈值与 `jump-short`/`wait`
由 `apply_config` 装进 bridge；`profiles/*.json` 里的 `metrics` 是 11 月调优机的
记录，本机结果以 `mario_bench.py` 当次打印为准。步幅与阈值是按机器调的
（`v042` 在 M1 Pro 上曾死于 x=2764），换机器请复核 profile。`single` 的合并裁图
没有 RAM 标签，所以「内存真值」策略不能与它同用。

## 兼容性

`DECISION_BACKEND=d3` 现在会明确报“尚未接入”，没有部署替代模型。
本地路径是上面的 `clef`；它通过模型的 schema 决策接口（`decide_schema` /
`decide_schema_with_images`）接入，不经过 d3 的 `DecisionBackend.decide(crops)`。
Mario只用Noul，不依赖Box；d3-lite不支持原生Box这一限制仍影响涂鸦热身。

TypeSafe Jev API与自建JEV-27B-VL不是同一个HTTP协议，也不是同一个模型。
后者的源码在 `yuhai-china/JEV-27B-DEMO` 的 `master` 分支，本次只读，未安装运行。
其README要求80GB以上显卡，不适合在这台16GB MBA上部署。

| 项目 | TypeSafe Jev，本例 | d3-lite模型包，未来适配 | JEV-27B-VL自建服务，只作说明 |
| --- | --- | --- | --- |
| 路径 | `/v1/systemone` | `/v1/systemone`参考契约 | `/v1/decide` |
| 问题结构 | `questions`命名对象，三题可合并 | 命名问题对象；逐题前向/可批处理 | 单个`kind`、`question`；Choice另给`options` |
| 图片 | UUID `assets`，在各题instructions引用 | 顶层`images` data URL，通常由各问题共享；要隔离三张crop可分三次或专门做逐题适配 | `state`混合字符串和`{"image": "data:..."}` |
| Noul输出 | `answers[id].noul` | 可映射yes概率 | `options`和`probabilities`列表，按`true`的位置取值 |
| Score/Choice | 有序criteria或命名criteria | 可映射 | Score默认0–5；当前server支持更宽Choice，客户端老文档的2–16限制不能替代server源码 |
| 额外行为 | 实验图片头，固定1.14 | 不实现本地服务或计算路径 | 有可选thinking、tournament等逻辑，不能默认当纯一次前向 |

## 来源

- [FluidUse JevMarioDemo](https://github.com/FluidInference/FluidUse/tree/cfba4d3fa4b996d0b680549416caf7aba6be770c/Sources/JevMarioDemo)，Apache-2.0。
- [d3 Apple Silicon演示](https://vllm-sr.ai/blog/decision-3-0-on-apple-silicon/)。其d3-lite Mario学生经过LoRA蒸馏。
- [JEV-27B-DEMO](https://github.com/yuhai-china/JEV-27B-DEMO/tree/403b9662a76ef621ecbf3224d6b2b4e1a205701c)，Apache-2.0；`common/serve_decide.py`与`jev_client.py`。
- [TypeSafe Images](https://docs.typesafe.ai/images) 与 [HTTP API](https://docs.typesafe.ai/api)。

FluidUse报告的JEV-9B、d3博客的CoreML模型、我们的TypeSafe Jev1.14，在模型、
图片放大、批次请求、平台与完整控制协议上存在差异，不能按决策次数直接排名。
本次实际结果见 [RESULTS.md](RESULTS.md)。
