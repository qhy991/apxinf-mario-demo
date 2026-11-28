const $ = (id) => document.getElementById(id);

const I18N = {
  zh: {
    htmlLang: "zh-CN",
    toggleLabel: "EN",
    docTitle: "马里奥 · 三个视觉问题",
    pageTitle: "马里奥 · 三个视觉问题",
    pageSubtitle: "模型看前方，代码负责落地、位置与按键。",
    marioTab: "马里奥",
    warmupTab: "热身 · 涂鸦侦探",
    lblPolicy: "策略",
    lblSeed: "随机种子",
    optPolicy: {
      jev: "Jev 视觉判断",
      clef: "ApxInf Clef 本地",
      truth: "内存真值",
      run: "只跑不跳",
      random: "随机跳",
    },
    reset: "重开",
    step: "单步",
    auto: "自动",
    pause: "暂停",
    lblDecisions: "决策步数",
    lblGameTime: "游戏时间",
    lblGround: "落地状态",
    lblResult: "结果",
    lblVisionHeading: "这一步看到了什么",
    lblVisionRule: "任一概率 > 0.5 就长跳，否则向右跑 6 帧。",
    lblLogHeading: "逐步记录",
    download: "下载 JSON",
    priceNote: "输入估价 $0.042 / 百万 token",
    th: ["步", "位置", "动作", "敌人", "障碍", "坑", "延迟", "输入 / 输出 token", "结果"],
    warmupNote: "先用涂鸦熟悉 Choice、Noul、Score 和 Box，再回到马里奥。两个示例各自提交请求。",
    questions: [
      ["enemy", "前方有敌人吗？", "前方 4 格 · 身体高度"],
      ["obstacle", "前方有障碍吗？", "前方 4 格 · 管子、砖块或台阶"],
      ["gap", "前方地面有坑吗？", "前方 6 格 · 地面"],
    ],
    truthPending: "内存标签待定",
    truthPrefix: "内存 · ",
    labelYes: "有",
    labelNo: "无",
    labelUnknown: "未知",
    groundYes: "已落地",
    groundNo: "空中",
    resFlag: "到达旗杆",
    resDone: "本局结束",
    resPlaying: "进行中",
    logFlag: "旗杆",
    logDone: "结束",
    logCont: "继续",
    emptyLog: "等待第一次决策。概率旁的标记表示内存标签。",
    captureNote: (x) => `本次判断截图来自移动前 x=${x}；左侧为动作后的游戏画面。`,
    position: (x, f) => `x ${x} · 帧 ${f}`,
    usageLocal: (local, u) => `本地请求 ${local} 次 · 云端 API ${u.attempts ?? 0} / ${u.limit ?? 400} 次 · 输入 ${(u.input_tokens ?? 0).toLocaleString()} token · $${(u.cost_usd ?? 0).toFixed(6)}`,
    usageCloud: (u) => `API ${u.attempts ?? 0} / ${u.limit ?? 400} 次 · 输入 ${(u.input_tokens ?? 0).toLocaleString()} token · $${(u.cost_usd ?? 0).toFixed(6)}`,
    stStep: "正在判断并执行当前步骤…",
    stLoad: "正在读取游戏状态…",
    stFlag: "到达旗杆，本局结束。",
    stDone: (cause) => `本局结束 · ${cause || "原因见记录"}`,
    stAuto: "自动运行中…",
    stPaused: "已暂停，可以单步继续。",
    stPauseReq: "暂停已请求，等待当前步骤结束。",
    stPausedShort: "已暂停。",
    stSeedErr: "请输入 0 至 4294967295 的整数种子。",
    stPolicyHint: "点击重开后应用新策略。",
    stReqFail: "请求未完成。",
    backends: {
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
    },
  },
  en: {
    htmlLang: "en",
    toggleLabel: "中文",
    docTitle: "Super Mario · Three Vision Questions",
    pageTitle: "Super Mario · Three Vision Questions",
    pageSubtitle: "The model looks ahead; deterministic code handles landing, coordinates, and controls.",
    marioTab: "Mario",
    warmupTab: "Warm-up · Doodle Detective",
    lblPolicy: "Policy",
    lblSeed: "Seed",
    optPolicy: {
      jev: "Jev Vision (Cloud)",
      clef: "ApxInf Clef (Local)",
      truth: "RAM Ground Truth",
      run: "Run Only",
      random: "Random Jump",
    },
    reset: "Reset",
    step: "Step",
    auto: "Auto",
    pause: "Pause",
    lblDecisions: "Decisions",
    lblGameTime: "Game Time",
    lblGround: "Ground",
    lblResult: "Status",
    lblVisionHeading: "What the Model Sees",
    lblVisionRule: "Long jump if any probability > 0.5; otherwise run right for 6 frames.",
    lblLogHeading: "Decision Log",
    download: "Download JSON",
    priceNote: "Est. input $0.042 / 1M tokens",
    th: ["Step", "Position", "Action", "Enemy", "Obstacle", "Pit", "Latency", "In / Out Tokens", "Status"],
    warmupNote: "Explore Choice, Noul, Score, and Box with doodles before returning to Mario.",
    questions: [
      ["enemy", "Enemy ahead?", "4 tiles ahead · body height"],
      ["obstacle", "Obstacle ahead?", "4 tiles ahead · pipe, brick, or step"],
      ["gap", "Pit in the floor?", "6 tiles ahead · ground level"],
    ],
    truthPending: "RAM label pending",
    truthPrefix: "RAM · ",
    labelYes: "Yes",
    labelNo: "No",
    labelUnknown: "N/A",
    groundYes: "Grounded",
    groundNo: "Airborne",
    resFlag: "Flagpole!",
    resDone: "Game Over",
    resPlaying: "Running",
    logFlag: "Flag",
    logDone: "End",
    logCont: "OK",
    emptyLog: "Waiting for first decision. Badges next to probabilities show RAM ground truth.",
    captureNote: (x) => `Crops captured before moving at x=${x}; left panel shows the frame after the action.`,
    position: (x, f) => `x ${x} · frame ${f}`,
    usageLocal: (local, u) => `Local ${local} reqs · Cloud API ${u.attempts ?? 0}/${u.limit ?? 400} · ${(u.input_tokens ?? 0).toLocaleString()} tok · $${(u.cost_usd ?? 0).toFixed(6)}`,
    usageCloud: (u) => `API ${u.attempts ?? 0} / ${u.limit ?? 400} · ${(u.input_tokens ?? 0).toLocaleString()} in tokens · $${(u.cost_usd ?? 0).toFixed(6)}`,
    stStep: "Thinking and executing step…",
    stLoad: "Reading emulator state…",
    stFlag: "Reached flagpole! Episode complete.",
    stDone: (cause) => `Episode ended · ${cause || "see log"}`,
    stAuto: "Auto-playing…",
    stPaused: "Paused. Click Step or Auto to continue.",
    stPauseReq: "Pause requested; finishing current step.",
    stPausedShort: "Paused.",
    stSeedErr: "Enter an integer seed between 0 and 4294967295.",
    stPolicyHint: "Click Reset to apply the selected policy.",
    stReqFail: "Request failed.",
    backends: {
      clef: {
        title: "ApxInf Metal · Local · Zero Cloud Calls",
        detail: "Only ApxInf Clef steps invoke the local persistent decision worker. All 3 crops stay on-device with zero network calls or API fees. Auto waits for each step; Pause completes the active step.",
        local: "Uses a local JSONL worker (separate protocol: 1 crop per question, 3 requests/decision). Local requests do not consume the cloud budget; see the Latency column below.",
        footnote: "Probabilities come from local ApxInf Metal/ANE inference. RAM labels are for perception verification only and never steer Mario. All frames and logs stay local.",
        price: false,
      },
      jev: {
        title: "jev-1.14.0 · Cloud · Experimental Vision",
        detail: "Only Jev steps call the cloud API. Other policies and Reset make zero cloud requests. Auto waits for each step; Pause completes the active request.",
        local: "Switch Policy to ApxInf Clef (Local) for 100% offline Metal/ANE inference.",
        footnote: "Probabilities come from vision inference. RAM truth is for audit only. Frames stay local except when Jev sends 3 crops to the cloud endpoint.",
        price: true,
      },
    },
  },
};

function detectLang() {
  try {
    const saved = localStorage.getItem("mario_demo_lang");
    if (saved === "en" || saved === "zh") return saved;
  } catch {}
  return (navigator.language || "").toLowerCase().startsWith("zh") ? "zh" : "en";
}

let lang = detectLang();
const t = () => I18N[lang];
let snapshot = null;
let busy = false;
let automatic = false;
let activeTab = "mario";

function buildCrops() {
  $("crops").replaceChildren();
  for (const [key, title, description] of t().questions) {
    const article = document.createElement("article");
    article.className = "crop";
    const image = document.createElement("img");
    image.id = `crop-${key}`;
    image.className = "crop-image";
    image.alt = title;
    const detail = document.createElement("div");
    const heading = document.createElement("h3");
    heading.id = `heading-${key}`;
    heading.textContent = title;
    const caption = document.createElement("p");
    caption.id = `caption-${key}`;
    caption.textContent = description;
    const probability = document.createElement("div");
    probability.className = "probability";
    const value = document.createElement("span");
    value.id = `probability-${key}`;
    value.textContent = "—";
    const truth = document.createElement("span");
    truth.id = `truth-${key}`;
    truth.className = "truth unknown";
    truth.textContent = t().truthPending;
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
}

function applyStaticLang() {
  const s = t();
  document.documentElement.lang = s.htmlLang;
  document.title = s.docTitle;
  $("page-title").textContent = s.pageTitle;
  $("page-subtitle").textContent = s.pageSubtitle;
  $("mario-tab").textContent = s.marioTab;
  $("warmup-tab").textContent = s.warmupTab;
  $("lang-toggle").textContent = s.toggleLabel;
  $("lbl-policy").textContent = s.lblPolicy;
  $("lbl-seed").textContent = s.lblSeed;
  for (const opt of $("policy").options) {
    if (s.optPolicy[opt.value]) opt.textContent = s.optPolicy[opt.value];
  }
  $("reset").textContent = s.reset;
  $("step").textContent = s.step;
  $("auto").textContent = s.auto;
  $("pause").textContent = s.pause;
  $("lbl-decisions").textContent = s.lblDecisions;
  $("lbl-game-time").textContent = s.lblGameTime;
  $("lbl-ground").textContent = s.lblGround;
  $("lbl-result").textContent = s.lblResult;
  $("lbl-vision-heading").textContent = s.lblVisionHeading;
  $("lbl-vision-rule").textContent = s.lblVisionRule;
  $("lbl-log-heading").textContent = s.lblLogHeading;
  $("download").textContent = s.download;
  $("price-note").textContent = s.priceNote;
  $("lbl-warmup-note").textContent = s.warmupNote;
  const thIds = ["th-step", "th-pos", "th-act", "th-enemy", "th-obs", "th-gap", "th-lat", "th-tok", "th-res"];
  thIds.forEach((id, idx) => { $(id).textContent = s.th[idx]; });
  for (const [key, title, description] of s.questions) {
    if ($(`heading-${key}`)) $(`heading-${key}`).textContent = title;
    if ($(`caption-${key}`)) $(`caption-${key}`).textContent = description;
  }
  if (snapshot) render(snapshot);
  else updateBackendNote($("policy").value);
}

buildCrops();
applyStaticLang();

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

function backendNote(policy) {
  const notes = t().backends;
  return notes[policy] || notes.jev;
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
  const s = t();
  return value === true ? s.labelYes : value === false ? s.labelNo : s.labelUnknown;
}

function latency(value) {
  if (typeof value !== "number") return "—";
  return `${value < 1 ? value.toFixed(1) : Math.round(value)} ms`;
}

function render(data) {
  snapshot = data;
  const s = t();
  const meta = data.meta || {};
  if (data.frame) $("frame").src = data.frame;
  $("capture-note").textContent = s.captureNote(data.decision_x ?? meta.x ?? "—");
  $("position").textContent = s.position(meta.x ?? "—", meta.frames ?? "—");
  $("decisions").textContent = data.decisions ?? 0;
  $("game-time").textContent = meta.time ?? "—";
  $("ground").textContent = meta.on_ground === true ? s.groundYes : meta.on_ground === false ? s.groundNo : "—";
  $("result").textContent = meta.flag ? s.resFlag : meta.done ? s.resDone : s.resPlaying;
  $("result").title = meta.death_cause || "";
  $("policy").value = data.policy || "jev";
  for (const [key] of s.questions) {
    const crop = data.crops?.[key];
    if (crop?.image) $(`crop-${key}`).src = crop.image;
    else $(`crop-${key}`).removeAttribute("src");
    const probability = data.probabilities?.[key];
    $(`probability-${key}`).textContent = percent(probability);
    const truth = $(`truth-${key}`);
    truth.textContent = `${s.truthPrefix}${label(crop?.label)}`;
    truth.className = `truth${typeof crop?.label === "boolean" ? "" : " unknown"}`;
    $(`fill-${key}`).style.width = `${typeof probability === "number" ? probability * 100 : 0}%`;
    $(`fill-${key}`).className = `fill${probability > 0.5 ? " high" : ""}`;
  }
  const usage = data.usage || {};
  const entries = data.log || [];
  const policy = data.policy || "jev";
  const localRequests = entries.reduce((total, entry) => total + (entry.attempts || 0), 0);
  $("usage").textContent = policy === "clef" ? s.usageLocal(localRequests, usage) : s.usageCloud(usage);
  updateBackendNote(policy);
  $("log-count").textContent = entries.length;
  if (entries.length) {
    $("log").replaceChildren();
    for (const entry of entries.slice().reverse()) {
      const row = document.createElement("tr");
      const values = [entry.step, `${entry.x_before} → ${entry.x_after}`, entry.action,
        ...s.questions.map(([key]) => `${percent(entry.probabilities?.[key])} · ${label(entry.labels?.[key])}`),
        typeof entry.latency_ms === "number" ? latency(entry.latency_ms) : "—",
        `${entry.input_tokens ?? 0} / ${entry.output_tokens ?? 0}`, entry.flag ? s.logFlag : entry.done ? s.logDone : s.logCont];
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
    cell.textContent = s.emptyLog;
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
  if (!response.ok) throw new Error(data.error || t().stReqFail);
  return data;
}

async function operation(path, payload) {
  if (busy) return false;
  busy = true;
  controls();
  status(path.endsWith("step") ? t().stStep : t().stLoad);
  try {
    render(await request(path, payload));
    if (snapshot.meta?.done) automatic = false;
    status(snapshot.meta?.flag ? t().stFlag : snapshot.meta?.done ? t().stDone(snapshot.meta.death_cause) : automatic ? t().stAuto : t().stPaused);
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
  status(busy ? t().stPauseReq : t().stPausedShort);
  controls();
});
$("reset").addEventListener("click", () => {
  if (!$("seed").reportValidity()) return;
  const seed = Number($("seed").value);
  if (!Number.isInteger(seed) || seed < 0 || seed > 2 ** 32 - 1) {
    status(t().stSeedErr, true);
    return;
  }
  operation("/api/mario/reset", {policy: $("policy").value, seed});
});
$("policy").addEventListener("change", () => {
  updateBackendNote($("policy").value);
  status(t().stPolicyHint);
});
$("lang-toggle").addEventListener("click", () => {
  lang = lang === "zh" ? "en" : "zh";
  try { localStorage.setItem("mario_demo_lang", lang); } catch {}
  applyStaticLang();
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
