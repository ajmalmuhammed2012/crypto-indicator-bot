const state = {
  side: "all",
  signals: [],
  activeSymbol: null,
  activeSignal: null,
  chartRequestId: 0,
  chart: null,
  profile: "medium",
  interval: "15m",
  intervalOptions: [],
  autoRefresh: false,
  autoSend: false,
  autoRefreshTimeout: null,
  autoRefreshCountdown: null,
  nextRefreshAt: null,
  hasReviewedScan: false,
  validityTimer: null,
};

const els = {
  scan: document.querySelector("#scanBtn"),
  send: document.querySelector("#sendBtn"),
  profileOptions: [...document.querySelectorAll(".profile-option")],
  intervalSelect: document.querySelector("#intervalSelect"),
  autoRefreshToggle: document.querySelector("#autoRefreshToggle"),
  autoSendToggle: document.querySelector("#autoSendToggle"),
  scanState: document.querySelector("#scanState"),
  refreshCountdown: document.querySelector("#refreshCountdown"),
  settingsText: document.querySelector("#settingsText"),
  signalList: document.querySelector("#signalList"),
  chartSignal: document.querySelector("#chartSignal"),
  chartTitle: document.querySelector("#chartTitle"),
  binanceLink: document.querySelector("#binanceLink"),
  stats: document.querySelector("#stats"),
  priceCanvas: document.querySelector("#priceCanvas"),
  indicatorCanvas: document.querySelector("#indicatorCanvas"),
  tabs: [...document.querySelectorAll(".tab")],
};

function money(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "-";
  const digits = Math.abs(value) >= 100 ? 2 : 5;
  return Number(value).toLocaleString(undefined, { maximumFractionDigits: digits });
}

function timeLabel(value) {
  const date = new Date(value);
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function compactTime(value) {
  const date = new Date(value);
  return date.toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function durationLabel(ms) {
  const total = Math.max(0, Math.floor(ms / 1000));
  const minutes = String(Math.floor(total / 60)).padStart(2, "0");
  const seconds = String(total % 60).padStart(2, "0");
  return `${minutes}:${seconds}`;
}

function setProfile(nextProfile) {
  state.profile = nextProfile;
  els.profileOptions.forEach((button) => {
    button.classList.toggle("active", button.dataset.profile === nextProfile);
  });
}

function setIntervalSelection(interval) {
  state.interval = interval;
  if (els.intervalSelect) {
    els.intervalSelect.value = interval;
  }
}

function getIntervalMs(interval = state.interval) {
  const unit = interval.slice(-1);
  const amount = Number(interval.slice(0, -1));
  const factors = {
    m: 60_000,
    h: 3_600_000,
    d: 86_400_000,
    w: 604_800_000,
  };
  return (factors[unit] || 60_000) * amount;
}

function updateScanStateLabel(label) {
  if (state.autoRefresh && !label) {
    if (state.nextRefreshAt) {
      const remaining = Math.max(0, state.nextRefreshAt - Date.now());
      label = `Auto refresh in ${durationLabel(remaining)}`;
    } else {
      label = "Auto refresh ready";
    }
  }
  els.scanState.textContent = label || "Idle";
  updateRefreshCountdown();
}

function updateRefreshCountdown() {
  if (!els.refreshCountdown) return;
  if (state.autoRefresh && state.nextRefreshAt) {
    const remaining = Math.max(0, state.nextRefreshAt - Date.now());
    els.refreshCountdown.textContent = `Next refresh in ${durationLabel(remaining)}`;
    els.refreshCountdown.classList.remove("hidden");
  } else {
    els.refreshCountdown.classList.add("hidden");
    els.refreshCountdown.textContent = "";
  }
}

function cancelAutoRefresh() {
  if (state.autoRefreshTimeout) {
    window.clearTimeout(state.autoRefreshTimeout);
    state.autoRefreshTimeout = null;
  }
  if (state.autoRefreshCountdown) {
    window.clearInterval(state.autoRefreshCountdown);
    state.autoRefreshCountdown = null;
  }
  state.nextRefreshAt = null;
  if (!state.chart) {
    updateScanStateLabel();
  }
}

function scheduleAutoRefresh() {
  cancelAutoRefresh();
  if (!state.autoRefresh) {
    updateScanStateLabel();
    return;
  }

  const intervalMs = getIntervalMs(state.interval);
  state.nextRefreshAt = Date.now() + intervalMs;
  updateScanStateLabel();

  state.autoRefreshCountdown = window.setInterval(() => {
    updateScanStateLabel();
  }, 1000);

  state.autoRefreshTimeout = window.setTimeout(async () => {
    if (!state.autoRefresh) return;
    await runScan();
    scheduleAutoRefresh();
  }, intervalMs);
  updateRefreshCountdown();
}

function binanceFuturesUrl(symbol) {
  return `https://www.binance.com/en/futures/${encodeURIComponent(symbol)}`;
}

function setBusy(isBusy, label = "Scanning") {
  els.scanState.textContent = isBusy ? label : "Ready";
  els.scan.disabled = isBusy;
  els.profileOptions.forEach((button) => {
    button.disabled = isBusy;
  });
  if (els.intervalSelect) els.intervalSelect.disabled = isBusy;
  if (els.autoRefreshToggle) els.autoRefreshToggle.disabled = isBusy;
  if (els.autoSendToggle) els.autoSendToggle.disabled = isBusy;
  els.scan.textContent = isBusy ? "Scanning..." : "Run Scan";
  els.send.disabled = isBusy || !state.hasReviewedScan || state.signals.length === 0;
}

async function fetchJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return response.json();
}

async function postJson(url, body = {}) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `${response.status} ${response.statusText}`);
  }
  return response.json();
}

async function loadSettings() {
  const settings = await fetchJson("/api/settings");
  const macd = settings.indicators.macd;
  els.settingsText.textContent = [
    `${settings.interval} candles`,
    `EMA ${settings.indicators.ema.join("/")}`,
    `MACD ${macd.fast}/${macd.slow}/${macd.signal}`,
    `ATR ${settings.indicators.atr}`,
    `Supertrend ${settings.indicators.supertrend.multiplier}x`,
    `RSI ${settings.indicators.rsi}`,
  ].join("  |  ");

  setIntervalSelection(settings.interval);
  state.intervalOptions = settings.intervalOptions || ["1m", "3m", "5m", "10m", "15m", "30m", "1h"];
  if (els.intervalSelect) {
    els.intervalSelect.innerHTML = state.intervalOptions
      .map((value) => `<option value="${value}">${value}</option>`)
      .join("");
    els.intervalSelect.value = state.interval;
  }

  settings.profiles.forEach((profile) => {
    const button = document.querySelector(`[data-profile="${profile.key}"]`);
    if (button) button.title = profile.description;
  });
  setProfile(state.profile);
}

function visibleSignals() {
  if (state.side === "longs") return state.signals.filter((row) => row.signal === "LONG");
  if (state.side === "shorts") return state.signals.filter((row) => row.signal === "SHORT");
  return state.signals;
}

function renderSignals() {
  const rows = visibleSignals();
  els.signalList.innerHTML = "";

  if (!rows.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = state.hasReviewedScan
      ? "No selected symbols for this side in the latest scan."
      : "Choose a projection level and run a scan.";
    els.signalList.appendChild(empty);
    return;
  }

  rows.forEach((row) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `signal-row ${row.pair === state.activeSymbol ? "active" : ""}`;
    btn.dataset.symbol = row.pair;
    btn.innerHTML = `
      <div>
        <div class="symbol">${row.pair}</div>
        <div class="price">${money(row.price)}</div>
      </div>
      <span class="badge ${row.signal.toLowerCase()}">${row.signal}</span>
    `;
    btn.addEventListener("click", () => loadChart(row.pair, row.signal));
    els.signalList.appendChild(btn);
  });
}

function setChartLoading(symbol, signal) {
  els.chartSignal.textContent = `${signal} setup`;
  els.chartTitle.textContent = `${symbol} projection`;
  els.binanceLink.href = binanceFuturesUrl(symbol);
  els.binanceLink.classList.remove("hidden");
  els.stats.innerHTML = `<div class="stat"><span>Status</span><strong>Loading candles</strong></div>`;
  const price = els.priceCanvas.getContext("2d");
  const indicator = els.indicatorCanvas.getContext("2d");
  price.clearRect(0, 0, els.priceCanvas.width, els.priceCanvas.height);
  indicator.clearRect(0, 0, els.indicatorCanvas.width, els.indicatorCanvas.height);
}

function resizeCanvas(canvas) {
  const rect = canvas.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(rect.width * ratio);
  canvas.height = Math.round(rect.height * ratio);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  return { width: rect.width, height: rect.height, ctx };
}

function drawGrid(ctx, width, height, padding) {
  ctx.strokeStyle = "#242b33";
  ctx.lineWidth = 1;
  ctx.font = "11px Inter, system-ui, sans-serif";
  ctx.fillStyle = "#71808c";

  for (let i = 0; i <= 4; i += 1) {
    const y = padding.top + ((height - padding.top - padding.bottom) * i) / 4;
    ctx.beginPath();
    ctx.moveTo(padding.left, y);
    ctx.lineTo(width - padding.right, y);
    ctx.stroke();
  }
}

function boundsFor(candles) {
  let min = Infinity;
  let max = -Infinity;
  candles.forEach((candle) => {
    min = Math.min(min, candle.low, candle.ema50 ?? Infinity, candle.ema200 ?? Infinity, candle.supertrend ?? Infinity);
    max = Math.max(max, candle.high, candle.ema50 ?? -Infinity, candle.ema200 ?? -Infinity, candle.supertrend ?? -Infinity);
  });
  const pad = Math.max((max - min) * 0.08, max * 0.001);
  return { min: min - pad, max: max + pad };
}

function drawLine(ctx, points, xFor, yFor, color, width = 1.6) {
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.beginPath();
  let started = false;
  points.forEach((point, index) => {
    if (point === null || point === undefined) {
      started = false;
      return;
    }
    const x = xFor(index);
    const y = yFor(point);
    if (!started) {
      ctx.moveTo(x, y);
      started = true;
    } else {
      ctx.lineTo(x, y);
    }
  });
  ctx.stroke();
}

function drawPriceChart(data) {
  const { width, height, ctx } = resizeCanvas(els.priceCanvas);
  ctx.clearRect(0, 0, width, height);

  const candles = [...data.candles, ...data.projection];
  const padding = { top: 22, right: 76, bottom: 52, left: 18 };
  const plotW = width - padding.left - padding.right;
  const plotH = height - padding.top - padding.bottom;
  const { min, max } = boundsFor(candles);
  const xStep = plotW / Math.max(candles.length - 1, 1);
  const bodyW = Math.max(3, Math.min(10, xStep * 0.62));
  const xFor = (index) => padding.left + index * xStep;
  const yFor = (value) => padding.top + ((max - value) / (max - min)) * plotH;

  drawGrid(ctx, width, height, padding);

  const splitX = xFor(data.candles.length - 0.5);
  ctx.fillStyle = "rgba(154, 163, 173, 0.06)";
  ctx.fillRect(splitX, padding.top, width - padding.right - splitX, plotH);
  ctx.strokeStyle = "rgba(154, 163, 173, 0.35)";
  ctx.setLineDash([4, 5]);
  ctx.beginPath();
  ctx.moveTo(splitX, padding.top);
  ctx.lineTo(splitX, height - padding.bottom);
  ctx.stroke();
  ctx.setLineDash([]);

  candles.forEach((candle, index) => {
    const projected = Boolean(candle.projected);
    const up = candle.close >= candle.open;
    const x = xFor(index);
    const openY = yFor(candle.open);
    const closeY = yFor(candle.close);
    const highY = yFor(candle.high);
    const lowY = yFor(candle.low);
    const color = projected ? "rgba(154, 163, 173, 0.48)" : up ? "#39b47c" : "#e06060";
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = projected ? 1 : 1.4;
    ctx.beginPath();
    ctx.moveTo(x, highY);
    ctx.lineTo(x, lowY);
    ctx.stroke();
    const top = Math.min(openY, closeY);
    const bodyH = Math.max(2, Math.abs(closeY - openY));
    ctx.globalAlpha = projected ? 0.55 : 1;
    ctx.fillRect(x - bodyW / 2, top, bodyW, bodyH);
    ctx.globalAlpha = 1;
  });

  drawLine(ctx, data.candles.map((c) => c.ema50), xFor, yFor, "#59a9ff", 1.5);
  drawLine(ctx, data.candles.map((c) => c.ema200), xFor, yFor, "#f2c94c", 1.5);
  drawLine(ctx, data.candles.map((c) => c.supertrend), xFor, yFor, "#d96df2", 1.4);

  ctx.fillStyle = "#71808c";
  ctx.font = "11px Inter, system-ui, sans-serif";
  for (let i = 0; i <= 4; i += 1) {
    const value = max - ((max - min) * i) / 4;
    ctx.fillText(money(value), width - padding.right + 10, yFor(value) + 4);
  }
  ctx.fillText("projection", splitX + 8, padding.top + 14);

  // Time labels are drawn on the same x scale as the candles. This makes the future
  // projection readable as time, not just as a floating extension of the price path.
  const labelCount = Math.min(6, candles.length);
  ctx.fillStyle = "#7c8994";
  for (let i = 0; i < labelCount; i += 1) {
    const index = Math.round((candles.length - 1) * (i / Math.max(labelCount - 1, 1)));
    const x = xFor(index);
    const y = height - 18;
    ctx.textAlign = i === 0 ? "left" : i === labelCount - 1 ? "right" : "center";
    ctx.beginPath();
    ctx.strokeStyle = "#242b33";
    ctx.moveTo(x, height - padding.bottom + 5);
    ctx.lineTo(x, height - padding.bottom + 12);
    ctx.stroke();
    ctx.fillText(timeLabel(candles[index].time), x, y);
  }
  ctx.textAlign = "left";
}

function drawIndicatorChart(data) {
  const { width, height, ctx } = resizeCanvas(els.indicatorCanvas);
  ctx.clearRect(0, 0, width, height);
  const padding = { top: 18, right: 76, bottom: 22, left: 18 };
  const plotW = width - padding.left - padding.right;
  const macdH = (height - padding.top - padding.bottom) * 0.56;
  const rsiTop = padding.top + macdH + 22;
  const rsiH = height - rsiTop - padding.bottom;
  const xStep = plotW / Math.max(data.candles.length - 1, 1);
  const xFor = (index) => padding.left + index * xStep;
  const hist = data.candles.map((c) => c.histogram).filter((v) => v !== null);
  const macds = data.candles.flatMap((c) => [c.macd, c.macdSignal]).filter((v) => v !== null);
  const macdAbs = Math.max(...hist.map(Math.abs), ...macds.map(Math.abs), 1e-9);
  const macdY = (value) => padding.top + macdH / 2 - (value / macdAbs) * (macdH * 0.42);
  const rsiY = (value) => rsiTop + ((100 - value) / 100) * rsiH;

  ctx.strokeStyle = "#242b33";
  ctx.lineWidth = 1;
  [padding.top + macdH / 2, rsiY(70), rsiY(30)].forEach((y) => {
    ctx.beginPath();
    ctx.moveTo(padding.left, y);
    ctx.lineTo(width - padding.right, y);
    ctx.stroke();
  });

  data.candles.forEach((candle, index) => {
    if (candle.histogram === null) return;
    const x = xFor(index);
    const zero = macdY(0);
    const y = macdY(candle.histogram);
    ctx.fillStyle = candle.histogram >= 0 ? "rgba(57, 180, 124, 0.55)" : "rgba(224, 96, 96, 0.55)";
    ctx.fillRect(x - 2, Math.min(y, zero), 4, Math.max(1, Math.abs(y - zero)));
  });

  drawLine(ctx, data.candles.map((c) => c.macd), xFor, macdY, "#59a9ff", 1.3);
  drawLine(ctx, data.candles.map((c) => c.macdSignal), xFor, macdY, "#f2c94c", 1.2);
  drawLine(ctx, data.candles.map((c) => c.rsi), xFor, rsiY, "#d96df2", 1.3);

  ctx.fillStyle = "#71808c";
  ctx.font = "11px Inter, system-ui, sans-serif";
  ctx.fillText("MACD", padding.left, padding.top + 10);
  ctx.fillText("RSI", padding.left, rsiTop + 10);
  ctx.fillText("70", width - padding.right + 10, rsiY(70) + 4);
  ctx.fillText("30", width - padding.right + 10, rsiY(30) + 4);
}

function startValidityTimer(validUntil) {
  if (state.validityTimer) {
    window.clearInterval(state.validityTimer);
  }

  const tick = () => {
    const node = document.querySelector("[data-validity]");
    if (!node) return;
    const remaining = new Date(validUntil).getTime() - Date.now();
    node.textContent = remaining > 0 ? durationLabel(remaining) : "Refresh";
    node.classList.toggle("expired", remaining <= 0);
  };

  tick();
  state.validityTimer = window.setInterval(tick, 1000);
}

function renderStats(latest) {
  const rows = [
    ["Profile", state.profile[0].toUpperCase() + state.profile.slice(1)],
    ["Price", money(latest.price)],
    ["EMA 50", money(latest.ema50)],
    ["EMA 200", money(latest.ema200)],
    ["ATR", money(latest.atr)],
    ["RSI", money(latest.rsi)],
    ["Supertrend", latest.supertrendDirection === 1 ? "Bullish" : "Bearish"],
    ["Candle", compactTime(latest.candleOpenTime)],
    ["Valid For", `<span data-validity>${durationLabel(new Date(latest.validUntil).getTime() - Date.now())}</span>`, "valid"],
  ];
  els.stats.innerHTML = rows.map(([label, value, className = ""]) => (
    `<div class="stat ${className}"><span>${label}</span><strong>${value}</strong></div>`
  )).join("");
  startValidityTimer(latest.validUntil);
}

async function loadChart(symbol, signal) {
  const requestId = state.chartRequestId + 1;
  state.chartRequestId = requestId;
  state.activeSymbol = symbol;
  state.activeSignal = signal;
  renderSignals();
  setChartLoading(symbol, signal);
  try {
    const params = new URLSearchParams({ signal, profile: state.profile, interval: state.interval });
    const data = await fetchJson(`/api/chart/${encodeURIComponent(symbol)}?${params}`);
    if (requestId !== state.chartRequestId) return;
    state.chart = data;
    renderStats(data.latest);
    drawPriceChart(data);
    drawIndicatorChart(data);
  } catch (error) {
    if (requestId !== state.chartRequestId) return;
    els.stats.innerHTML = `<div class="stat"><span>Error</span><strong>${error.message}</strong></div>`;
  }
}

function resetReviewedScan(message = "Choose projection and run scan") {
  if (state.validityTimer) {
    window.clearInterval(state.validityTimer);
    state.validityTimer = null;
  }
  state.signals = [];
  state.activeSymbol = null;
  state.activeSignal = null;
  state.chart = null;
  state.hasReviewedScan = false;
  els.send.disabled = true;
  els.scanState.textContent = "Idle";
  els.chartSignal.textContent = "Awaiting selection";
  els.chartTitle.textContent = message;
  els.binanceLink.classList.add("hidden");
  els.binanceLink.href = "#";
  els.stats.innerHTML = "";
  renderSignals();
}

async function runScan() {
  cancelAutoRefresh();
  setBusy(true);
  try {
    const payload = await postJson("/api/scan", {
      profile: state.profile,
      interval: state.interval,
    });
    state.signals = [...payload.longs, ...payload.shorts];
    state.hasReviewedScan = true;
    els.send.disabled = state.signals.length === 0;
    renderSignals();
    if (state.signals.length) {
      const next = state.signals.find((row) => row.pair === state.activeSymbol) || state.signals[0];
      await loadChart(next.pair, next.signal);
      if (state.autoSend) {
        await sendAlerts();
      }
    } else {
      els.chartSignal.textContent = "No active signal";
      els.chartTitle.textContent = "No symbols matched this projection level";
      els.stats.innerHTML = "";
    }
  } catch (error) {
    els.signalList.innerHTML = `<div class="empty">Could not load Binance data: ${error.message}</div>`;
    state.hasReviewedScan = false;
    els.send.disabled = true;
  } finally {
    setBusy(false);
    if (state.autoRefresh) {
      scheduleAutoRefresh();
    }
  }
}

async function sendAlerts() {
  els.send.disabled = true;
  els.send.textContent = "Sending...";
  els.scanState.textContent = "Sending";
  try {
    const payload = await postJson("/api/send-alerts");
    els.scanState.textContent = `Sent ${payload.longCount + payload.shortCount}`;
  } catch (error) {
    els.scanState.textContent = "Send failed";
    window.alert(`Telegram send failed: ${error.message}`);
  } finally {
    els.send.textContent = "Send Alerts";
    els.send.disabled = !state.hasReviewedScan || state.signals.length === 0;
  }
}

els.tabs.forEach((tab) => {
  tab.addEventListener("click", () => {
    state.side = tab.dataset.side;
    els.tabs.forEach((item) => item.classList.toggle("active", item === tab));
    renderSignals();
  });
});

els.scan.addEventListener("click", runScan);
els.send.addEventListener("click", sendAlerts);
els.profileOptions.forEach((button) => {
  button.addEventListener("click", () => {
    setProfile(button.dataset.profile);
    resetReviewedScan("Run scan for the selected projection level");
  });
});
if (els.intervalSelect) {
  els.intervalSelect.addEventListener("change", (event) => {
    setIntervalSelection(event.target.value);
    resetReviewedScan("Run scan for the selected interval");
    if (state.autoRefresh) {
      scheduleAutoRefresh();
    }
  });
}
if (els.autoRefreshToggle) {
  els.autoRefreshToggle.addEventListener("change", (event) => {
    state.autoRefresh = event.target.checked;
    if (state.autoRefresh) {
      scheduleAutoRefresh();
    } else {
      cancelAutoRefresh();
    }
  });
}
if (els.autoSendToggle) {
  els.autoSendToggle.addEventListener("change", (event) => {
    state.autoSend = event.target.checked;
  });
}
window.addEventListener("resize", () => {
  if (!state.chart) return;
  drawPriceChart(state.chart);
  drawIndicatorChart(state.chart);
});

loadSettings().catch(() => {
  els.settingsText.textContent = "Scanner settings unavailable";
});
resetReviewedScan();
