const $ = (id) => document.getElementById(id);
const questions = [
  ["enemy", "前方有敌人吗？", "前方 4 格 · 身体高度"],
  ["obstacle", "前方有障碍吗？", "前方 4 格 · 管子、砖块或台阶"],
  ["gap", "前方地面有坑吗？", "前方 6 格 · 地面"],
];
let snapshot = null;
let busy = false;
let automatic = false;
let activeTab = "mario";

for (const [key, title, description] of questions) {
  const article = document.createElement("article");
  article.className = "crop";
  const image = document.createElement("img");
  image.id = `crop-${key}`;
  image.className = "crop-image";
  image.alt = `${title} 判断截图`;
  const detail = document.createElement("div");
  const heading = document.createElement("h3");
  heading.textContent = title;
  const caption = document.createElement("p");
  caption.textContent = description;
  const probability = document.createElement("div");
  probability.className = "probability";
  const value = document.createElement("span");
  value.id = `probability-${key}`;
  value.textContent = "—";
  const truth = document.createElement("span");
  truth.id = `truth-${key}`;
  truth.className = "truth unknown";
  truth.textContent = "内存标签待定";
  probability.append(value, truth);
  const meter = document.createElement("div");
  meter.className = "meter";
  const fill = document.createElement("div");
  fill.id = `fill-${key}`;
  fill.className = "fill";
  meter.append(fill);
  detail.append(heading, caption, probability, meter);
  article.append(image, detail);
  $("crops").append(article);
}

function controls() {
  const done = Boolean(snapshot?.meta?.done);
  for (const id of ["step", "auto"]) $(id).disabled = busy || automatic || done || !snapshot;
  for (const id of ["reset", "policy", "seed", "mario-tab", "warmup-tab"]) $(id).disabled = busy || automatic;
  $("pause").disabled = !automatic;
  $("download").disabled = !snapshot?.log?.length;
}

function status(message, error = false) {
  $("run-state").textContent = message;
  $("run-state").className = error ? "error" : "";
}

function percent(value) {
  return typeof value === "number" ? `${(value * 100).toFixed(1)}%` : "—";
}

// The policy axis now selects the backend: `clef` is the local ApxInf path,
// `jev` keeps the documented cloud wording unchanged.
const BACKEND_NOTES = {
  clef: {
    title: "ApxInf Metal · 本地 · 无云端请求",
    detail: "仅 ApxInf Clef 策略点击单步或自动才调用本机常驻决策进程；三张裁图不出本机，不产生云端请求与费用。自动每次等待上一步完成；暂停会等当前请求结束。",
    local: "本地决策走 JSONL 常驻 worker（separate 协议：每题一张裁图，3 请求/决策）。本地请求不计入云端 400 次预算；每步延迟见逐步记录的「延迟」列。",
    footnote: "概率是本地 ApxInf Metal 对截图的判断。内存真值用于核对感知；它不会替模型规划路线。截图与日志文件仅保存在本机，不上传任何服务。",
    price: false,
  },
  jev: {
    title: "jev-1.14.0 · 云端 · 实验图片功能",
    detail: "仅 Jev 策略点击单步或自动才调用云端 API。其他策略与重开不调用 API。自动每次等待上一步完成；暂停会等当前请求结束。",
    local: "本地 d3-lite 尚未接入。马里奥只用 Noul；热身里的 Box 在 d3-lite 上不可用。",
    footnote: "概率是模型对截图的判断。内存真值用于核对感知；它不会替模型规划路线。截图与日志文件仅保存在本机；Jev 判断会把三张裁剪图发送到 TypeSafe。",
    price: true,
  },
};

function backendNote(policy) {
  return BACKEND_NOTES[policy] || BACKEND_NOTES.jev;
}

function updateBackendNote(policy) {
  const note = backendNote(policy);
  $("backend-title").textContent = note.title;
  $("backend-detail").textContent = note.detail;
  $("backend-local").textContent = note.local;
  $("footnote").textContent = note.footnote;
  $("price-note").hidden = !note.price;
}

function label(value) {
  return value === true ? "有" : value === false ? "无" : "未知";
}

// Sub-millisecond latencies (the local worker on a fake backend) round to "0 ms",
// which hides that anything was measured; keep one decimal below 1 ms.
function latency(value) {
  if (typeof value !== "number") return "—";
  return `${value < 1 ? value.toFixed(1) : Math.round(value)} ms`;
}

function render(data) {
  snapshot = data;
  const meta = data.meta || {};
  if (data.frame) $("frame").src = data.frame;
  $("capture-note").textContent = `本次判断截图来自移动前 x=${data.decision_x ?? meta.x ?? "—"}；左侧为动作后的游戏画面。`;
  $("position").textContent = `x ${meta.x ?? "—"} · 帧 ${meta.frames ?? "—"}`;
  $("decisions").textContent = data.decisions ?? 0;
  $("game-time").textContent = meta.time ?? "—";
  $("ground").textContent = meta.on_ground === true ? "已落地" : meta.on_ground === false ? "空中" : "—";
  $("result").textContent = meta.flag ? "到达旗杆" : meta.done ? "本局结束" : "进行中";
  $("result").title = meta.death_cause || "";
  $("policy").value = data.policy || "jev";
  for (const [key] of questions) {
    const crop = data.crops?.[key];
    if (crop?.image) $( `crop-${key}`).src = crop.image;
    else $(`crop-${key}`).removeAttribute("src");
    const probability = data.probabilities?.[key];
    $(`probability-${key}`).textContent = percent(probability);
    const truth = $(`truth-${key}`);
    truth.textContent = `内存 · ${label(crop?.label)}`;
    truth.className = `truth${typeof crop?.label === "boolean" ? "" : " unknown"}`;
    $(`fill-${key}`).style.width = `${typeof probability === "number" ? probability * 100 : 0}%`;
    $(`fill-${key}`).className = `fill${probability > 0.5 ? " high" : ""}`;
  }
  const usage = data.usage || {};
  const entries = data.log || [];
  const policy = data.policy || "jev";
  // Local requests are the sum of per-decision worker requests; the cloud API
  // counter keeps coming from the Jev ledger and must stay untouched.
  const localRequests = entries.reduce((total, entry) => total + (entry.attempts || 0), 0);
  const cloud = `API ${usage.attempts ?? 0} / ${usage.limit ?? 400} 次`;
  const spent = `输入 ${(usage.input_tokens ?? 0).toLocaleString()} token · $${(usage.cost_usd ?? 0).toFixed(6)}`;
  $("usage").textContent = policy === "clef"
    ? `本地请求 ${localRequests} 次 · 云端 ${cloud} · ${spent}`
    : `${cloud} · ${spent}`;
  updateBackendNote(policy);
  $("log-count").textContent = entries.length;
  if (entries.length) {
    $("log").replaceChildren();
    for (const entry of entries.slice().reverse()) {
      const row = document.createElement("tr");
      const values = [entry.step, `${entry.x_before} → ${entry.x_after}`, entry.action,
        ...questions.map(([key]) => `${percent(entry.probabilities?.[key])} · ${label(entry.labels?.[key])}`),
        typeof entry.latency_ms === "number" ? latency(entry.latency_ms) : "—",
        `${entry.input_tokens ?? 0} / ${entry.output_tokens ?? 0}`, entry.flag ? "旗杆" : entry.done ? "结束" : "继续"];
      for (const value of values) {
        const cell = document.createElement("td");
        cell.textContent = value ?? "—";
        row.append(cell);
      }
      $("log").append(row);
    }
  } else {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 9;
    cell.className = "empty";
    cell.textContent = "等待第一次决策。概率旁的标记表示内存标签。";
    row.append(cell);
    $("log").replaceChildren(row);
  }
  controls();
}

async function request(path, payload) {
  const response = await fetch(path, payload === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "请求未完成。");
  return data;
}

async function operation(path, payload) {
  if (busy) return false;
  busy = true;
  controls();
  status(path.endsWith("step") ? "正在判断并执行当前步骤…" : "正在读取游戏状态…");
  try {
    render(await request(path, payload));
    if (snapshot.meta?.done) automatic = false;
    status(snapshot.meta?.flag ? "到达旗杆，本局结束。" : snapshot.meta?.done ? `本局结束 · ${snapshot.meta.death_cause || "原因见记录"}` : automatic ? "自动运行中…" : "已暂停，可以单步继续。");
    return true;
  } catch (error) {
    automatic = false;
    status(error.message, true);
    return false;
  } finally {
    busy = false;
    controls();
  }
}

$("step").addEventListener("click", () => operation("/api/mario/step", {}));
$("auto").addEventListener("click", async () => {
  if (busy || automatic || snapshot?.meta?.done) return;
  automatic = true;
  controls();
  while (automatic) {
    if (!await operation("/api/mario/step", {})) break;
  }
  controls();
});
$("pause").addEventListener("click", () => {
  automatic = false;
  status(busy ? "暂停已请求，等待当前步骤结束。" : "已暂停。");
  controls();
});
$("reset").addEventListener("click", () => {
  if (!$("seed").reportValidity()) return;
  const seed = Number($("seed").value);
  if (!Number.isInteger(seed) || seed < 0 || seed > 2 ** 32 - 1) {
    status("请输入 0 至 4294967295 的整数种子。", true);
    return;
  }
  operation("/api/mario/reset", {policy: $("policy").value, seed});
});
$("policy").addEventListener("change", () => {
  updateBackendNote($("policy").value);
  status("点击重开后应用新策略。");
});
$("download").addEventListener("click", () => {
  const content = {policy: snapshot.policy, meta: snapshot.meta, usage: snapshot.usage, log: snapshot.log};
  const url = URL.createObjectURL(new Blob([JSON.stringify(content, null, 2)], {type: "application/json"}));
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `mario-${snapshot.policy}-${snapshot.decisions}-steps.json`;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
function selectTab(tab) {
  if (busy || automatic) return;
  activeTab = tab;
  $("mario-panel").hidden = activeTab !== "mario";
  $("warmup-panel").hidden = activeTab !== "warmup";
  for (const name of ["mario", "warmup"]) {
    $(`${name}-tab`).classList.toggle("selected", name === activeTab);
    $(`${name}-tab`).setAttribute("aria-pressed", String(name === activeTab));
  }
  if (tab === "warmup" && !$("warmup").src) $("warmup").src = $("warmup").dataset.src;
}
$("mario-tab").addEventListener("click", () => selectTab("mario"));
$("warmup-tab").addEventListener("click", () => selectTab("warmup"));
operation("/api/mario/state");
