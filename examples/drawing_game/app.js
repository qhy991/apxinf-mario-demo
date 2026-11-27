"use strict";

const $ = (id) => document.getElementById(id);
const canvas = $("drawing");
const context = canvas.getContext("2d");
const overlay = $("overlay").getContext("2d");
const controls = document.querySelectorAll("button,input,select");
let targets = {};
let busy = false;
let dirty = false;
let drawing = false;
let erasing = false;
let ready = false;

function emptyResults(message = "画面已更新。点击提交，让侦探重新判断。") {
  overlay.clearRect(0, 0, 640, 480);
  const paragraph = document.createElement("p");
  paragraph.className = "empty";
  paragraph.textContent = message;
  $("results").replaceChildren(paragraph);
}

function setBusy(value) {
  busy = value;
  controls.forEach((control) => { control.disabled = value || !ready; });
  $("submit").disabled = value || !ready || !dirty;
  document.body.classList.toggle("busy", value);
}

function changed() {
  emptyResults();
  $("status").textContent = "画好了就提交；每次点击只请求一次。";
}

function resetCanvas() {
  context.fillStyle = "white";
  context.fillRect(0, 0, 640, 480);
  dirty = false;
  changed();
  $("submit").disabled = true;
  $("status").textContent = "先画几笔，或上传一张图片。";
}

function point(event) {
  const bounds = canvas.getBoundingClientRect();
  return [(event.clientX - bounds.left) * 640 / bounds.width, (event.clientY - bounds.top) * 480 / bounds.height];
}

canvas.addEventListener("pointerdown", (event) => {
  if (busy || !ready) return;
  event.preventDefault();
  drawing = true;
  canvas.setPointerCapture(event.pointerId);
  changed();
  context.strokeStyle = erasing ? "white" : $("color").value;
  context.fillStyle = context.strokeStyle;
  context.lineWidth = Number($("width").value);
  context.lineCap = "round";
  context.lineJoin = "round";
  const [x, y] = point(event);
  context.beginPath();
  context.arc(x, y, context.lineWidth / 2, 0, Math.PI * 2);
  context.fill();
  context.beginPath();
  context.moveTo(x, y);
  dirty = true;
  $("submit").disabled = false;
});
canvas.addEventListener("pointermove", (event) => {
  if (!drawing || busy) return;
  context.lineTo(...point(event));
  context.stroke();
});
for (const name of ["pointerup", "pointercancel", "lostpointercapture"]) {
  canvas.addEventListener(name, () => { drawing = false; });
}
$("clear").addEventListener("click", resetCanvas);
$("target").addEventListener("change", changed);
$("eraser").addEventListener("click", () => {
  erasing = !erasing;
  $("eraser").setAttribute("aria-pressed", String(erasing));
});
$("color").addEventListener("input", () => {
  erasing = false;
  $("eraser").setAttribute("aria-pressed", "false");
});

async function request(path, body, contentType) {
  const response = await fetch(path, {method: "POST", headers: {"Content-Type": contentType}, body});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "请求失败，请稍后重试。");
  return result;
}

$("upload").addEventListener("change", async () => {
  const file = $("upload").files[0];
  if (!file || busy) return;
  changed();
  setBusy(true);
  $("status").textContent = "正在本机转正并缩放图片…";
  try {
    if (file.size > 16 * 1024 * 1024) throw new Error("请选择不超过 16 MiB 的图片。");
    const result = await request("/api/normalize", file, "application/octet-stream");
    const image = new Image();
    image.src = result.image;
    await image.decode();
    context.drawImage(image, 0, 0, 640, 480);
    dirty = true;
    $("status").textContent = "图片已在本机转正并预览，点击提交才进行模型判断。";
  } catch (error) {
    $("status").textContent = error.message;
  } finally {
    $("upload").value = "";
    setBusy(false);
  }
});

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function section(title, summary) {
  const node = element("div", undefined, "judgment");
  node.append(element("h3", title), element("p", summary, "summary"));
  $("results").append(node);
  return node;
}

function distribution(parent, probabilities, labels) {
  Object.entries(probabilities).sort((a, b) => b[1] - a[1]).forEach(([key, probability]) => {
    const row = element("div", undefined, "bar-row");
    const bar = document.createElement("progress");
    bar.max = 1;
    bar.value = probability;
    bar.setAttribute("aria-label", labels[key] || key);
    row.append(element("span", labels[key] || key), bar, element("span", `${(probability * 100).toFixed(0)}%`));
    parent.append(row);
  });
}

function render(result) {
  $("results").replaceChildren();
  const {guess, present, completeness, location} = result.answers;
  const labels = {...targets, none: "其他 / 没有"};
  const guessed = section("Choice · 主角是什么？", labels[guess.choice] || guess.choice);
  distribution(guessed, guess.probabilities, labels);
  const presence = section(`Noul · 有${targets[$("target").value]}吗？`, `${(present.noul * 100).toFixed(0)}% 的“是”概率`);
  distribution(presence, {yes: present.noul, no: 1 - present.noul}, {yes: "存在", no: "不存在"});
  const score = section("Score · 目标画完整了吗？", `${completeness.score.toFixed(2)} / 3`);
  score.append(element("p", "0 没有 · 1 模糊/残缺 · 2 可辨认 · 3 特征完整。显示的是概率加权等级，不是画技分数。", "detail"));
  distribution(score, completeness.probabilities, {0: "没有", 1: "模糊/残缺", 2: "可辨认", 3: "特征完整"});
  if (result.capabilities.box) {
    const visible = present.noul >= .5;
    const box = section("Box · 目标在哪里？", visible ? "已在画布上圈出" : "存在概率低，已隐藏框");
    box.append(element("p", `定位 confidence ${(location.confidence * 100).toFixed(0)}%。${visible ? "框也可能圈错，请核对画面。" : "Box 总会返回框；此时不用它推断位置。"}`, "detail"));
    if (visible) {
      const b = location.box;
      overlay.strokeStyle = "#d6467f";
      overlay.lineWidth = 3;
      overlay.setLineDash([9, 5]);
      overlay.strokeRect(b.left * 640, b.top * 480, (b.right - b.left) * 640, (b.bottom - b.top) * 480);
    }
  } else {
    section("Box · 本地模式不支持", "不显示定位框").append(element("p", result.capability_notice, "detail"));
  }
  const cost = result.estimated_input_cost_usd === null ? "本地模式不估算 API 费用" : `估算费用 $${result.estimated_input_cost_usd.toFixed(7)}，按 $0.042 / 百万输入 token`;
  const metrics = element("div", undefined, "metrics");
  metrics.append(element("div", `${result.provider} · ${result.model}`), element("div", `请求耗时 ${(result.latency_ms / 1000).toFixed(2)} 秒 · 输入 ${result.usage.input_tokens} / 输出 ${result.usage.output_tokens} token`), element("div", cost));
  $("results").append(metrics);
}

$("submit").addEventListener("click", async () => {
  if (busy || !dirty) return;
  drawing = false;
  emptyResults("侦探正在看图…");
  setBusy(true);
  $("status").textContent = "正在判断，请稍候。";
  try {
    const body = {target: $("target").value, image: canvas.toDataURL("image/png").split(",")[1]};
    const result = await request("/api/decide", JSON.stringify(body), "application/json");
    render(result);
    $("status").textContent = "判断完成。加一笔或换个目标，再试一轮。";
  } catch (error) {
    emptyResults(error.message);
    $("status").textContent = "本次未得到有效结果。可以手动重试。";
  } finally {
    setBusy(false);
  }
});

resetCanvas();
emptyResults("还没有线索。画一个目标，或者上传图片，再请侦探看看。");
fetch("/api/config").then(async (response) => {
  if (!response.ok) throw new Error("无法连接本地服务。");
  return response.json();
}).then((config) => {
  targets = config.targets;
  Object.entries(targets).forEach(([key, label]) => {
    const option = element("option", label);
    option.value = key;
    $("target").append(option);
  });
  $("provider").textContent = `${config.provider} · ${config.model}`;
  $("privacy").textContent = config.cloud
    ? "点击“请侦探看看”会把当前图片发送至 TypeSafe 云端。上传预处理在本机完成。视觉功能实验中，可能看错。"
    : "当前使用本机 d3-lite 服务。支持分类、存在判断和评分；不支持 Box 定位。";
  ready = true;
  setBusy(false);
}).catch((error) => { $("status").textContent = error.message; });
