# 涂鸦侦探

在画布上画房子、树、鱼、猫或火箭，或上传 PNG/JPEG。点击一次提交，Jev 猜主角、
判断指定目标是否存在、评完整度并画出定位框。修改目标可以测试“图里没有它”的情况。

这是本地网页原型，推理在 TypeSafe 云端执行。默认固定 `jev-1.14.0`，
视觉与 Box 属于实验功能。图片不会在后台自动发送。

## 运行

从仓库根目录执行：

```sh
uv venv --python 3.12 devlocal/multimodal-game/venv
uv pip install --python devlocal/multimodal-game/venv/bin/python \
  -r examples/drawing_game/requirements.txt
devlocal/multimodal-game/venv/bin/python examples/drawing_game/server.py
```

打开 <http://127.0.0.1:8765>。用 `--port 8766` 可以换端口。按 Ctrl-C 停止自己的服务。

服务端从环境变量 `TYPESAFE_API_KEY` 或 `~/.config/typesafe.env` 读取密钥，
环境变量优先。密钥文件保持 `0600`。不需要把密钥粘贴到网页，也不要写入仓库。
程序仅监听 loopback，网页只访问本机服务。静态文件使用固定白名单。

上传预处理在本机进行：验证静态 PNG/JPEG、按 EXIF 转正、等比缩放并留白到
640 × 480。点击“请侦探看看”才向 TypeSafe 发送规范化后的图片。
请求固定携带实验图片头，使用 UUID 引用图片。

## 如何理解结果

- Choice 展示每个候选的概率，包含“其他／没有”。
- Noul 展示指定目标的存在概率。改动目标不会让 Choice 的题目得到答案提示。
- Score 是四级完整度的期望值，不是绘画水平的客观评分。
- Box 只在存在概率 ≥ 0.5 时显示。Box confidence 原样展示，没有冒充存在概率。
- 页面显示 API 请求时间、输入和输出 token，以及输入 token × $0.042/M 的估价。

完整说明和后端差异见[教程草稿](../../doc/multimodal-decision-tutorial-draft.md)。

## 本地 d3-lite 接口

```sh
DECISION_BACKEND=d3 \
D3_ENDPOINT=http://127.0.0.1:8080/v1/systemone \
  devlocal/multimodal-game/venv/bin/python examples/drawing_game/server.py
```

这只是选择适配器，需要维护者另外提供已经支持 d3-lite 图片推理的本地服务。
不会启动 Transformers 服务，也不会把 Python 参考模型冒充 ApxInf。

适配器发送 `{model,state,questions,images:[data_url]}`，需要兼容 d3 模型包
`d3_server.py` 的 `{model,answers,usage}` 返回契约。图片在所有问题间共享。
Choice、Noul 和 Score 可以映射；d3-lite 当前没有原生 Box，适配器省略定位问题，
页面明确提示不支持。TypeSafe 密钥不会发送给这个本地端点，本地模式不估算云端费用。

## 复现验证

离线契约测试不调用付费 API：

```sh
devlocal/multimodal-game/venv/bin/python examples/drawing_game/test_game.py
```

八张固定 PNG 绘图，每图调用一次，每次四个问题：

```sh
devlocal/multimodal-game/venv/bin/python examples/drawing_game/evaluate.py \
  --out devlocal/multimodal-game/eval-new
```

加 `--generate-only` 可以只查看测试图片。输出目录必须是新的。
报告保留全部结果，包括不一致的例子，不做自动重试或挑选最好结果。

浏览器测试需要正在运行的本机服务、Chrome 和 Playwright：

```sh
uv pip install --python devlocal/multimodal-game/venv/bin/python \
  -r examples/drawing_game/requirements-test.txt
devlocal/multimodal-game/venv/bin/python examples/drawing_game/verify_ui.py \
  --out devlocal/multimodal-game/browser-new
```

默认仅检查画图、上传和布局，不调用模型。加 `--live` 会增加且只增加两次调用，
用实际鼠标事件画房子，并分别查找房子和不存在的猫。`--browser` 可指定 Chrome
可执行文件，`--url` 可指定本机服务地址。浏览器使用独立的临时配置，不打开已有会话。

## 2026-10-18 的实际结果

客户端是 MacBook Air M2、16 GB、macOS 27.0.1。模型在 Jev 云端，
不是 M2 本地推理速度。十次真实请求均成功，响应模型均为 `jev-1.14.0`。

| 检查 | 结果 |
| --- | --- |
| 固定绘图 Choice | 有明确标签的 7/7 一致；残缺房子不设唯一类别标签 |
| 固定绘图 Noul | 有明确标签的 7/7 一致；残缺房子不设存在性标签 |
| 固定绘图 Score | 与作者等级标签一致 7/8；残缺房子预标 1，模型最高概率等级为 2 |
| 固定绘图 Box | 5 个存在目标，IoU 中位数 0.931，范围 0.899–0.964；最大边缘误差 0.0192 |
| 空白／目标缺失 | 两例均低存在概率；不能用返回的 Box 推断存在 |
| 实际浏览器画布 | 房子识别成功，存在概率 0.96；找猫概率 0.02，界面隐藏框 |
| 固定绘图请求耗时 | 8 次，中位数 510 ms，范围 487–547 ms |
| 浏览器两次的服务端请求耗时 | 505 ms、512 ms |
| 总量与费用 | 14,308 输入 token，1,242 输出 token；估算 $0.000600936 |

时间包含网络往返、API 响应读取和结果解析，固定绘图计时不含图片预处理，
不是严格隔离环境的服务性能基准。没有和本地模型比较速度。

固定图来自可复现的绘图脚本，浏览器图来自真实 canvas 鼠标绘制。
未测试真实照片、摄像头或复杂自然场景，不能把小样本一致率推广到这些输入。
Score 的人工标签带有主观性，保留的残缺房子分歧是教程的讨论例子。

本次原始证据在本 checkout 的 ignored 目录中：

- `devlocal/multimodal-game/eval-01/`，八张图片、题目、响应、逐例判定和汇总。
- `devlocal/multimodal-game/browser-01/`，画布 PNG、两次响应、桌面和移动端截图。
- `devlocal/multimodal-game/browser-offline-03/`，无付费调用的上传与布局检查。

这些本机证据不会随 Git 推送。重新运行上述脚本可产生自己的记录。

无付费调用的第二次浏览器检查遇到 Playwright 字符串条件与页面 CSP 的冲突，
保留在 `browser-offline-02/`。验证脚本改用 locator 断言，第三次检查通过后作为上传证据。
