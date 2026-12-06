/* 课谱 C51 三课的轻量交互。仅使用浏览器原生 API。 */
(function () {
  "use strict";

  const normalize = (root, selector) => {
    if (typeof root !== "string") return [root, selector];
    return selector && typeof selector !== "string" ? [selector, root] : [document, root];
  };
  const $ = (root, selector) => {
    const [scope, query] = normalize(root, selector);
    return scope.querySelector(query);
  };
  const $$ = (root, selector) => {
    const [scope, query] = normalize(root, selector);
    return Array.from(scope.querySelectorAll(query));
  };
  const hex = (value, width = 2) => "0x" + value.toString(16).toUpperCase().padStart(width, "0");
  const lesson = document.body.dataset.lesson;

  function initQuizzes() {
    $$(document, ".quiz").forEach((quiz) => {
      const buttons = $$("button[data-correct]", quiz);
      const feedback = $(".feedback", quiz);
      buttons.forEach((button) => {
        button.addEventListener("click", () => {
          buttons.forEach((item) => item.classList.remove("correct", "wrong"));
          const correct = button.dataset.correct === "true";
          button.classList.add(correct ? "correct" : "wrong");
          if (!correct) {
            const answer = buttons.find((item) => item.dataset.correct === "true");
            if (answer) answer.classList.add("correct");
          }
          feedback.textContent = correct
            ? "回答正确。" + (quiz.dataset.explain || "")
            : "再想一步。" + (quiz.dataset.explain || "");
        });
      });
    });
  }

  function initLesson1() {
    const root = $(document, "#timer-lab");
    if (!root) return;
    const range = $("#delay-range", root);
    const output = $("#delay-output", root);
    const play = $("#delay-play", root);
    const stage = $("#timeline-stage", root);
    const cursor = $("#time-cursor", root);
    const p2 = $("#p2-value", root);
    const leds = $$(".led-cell", root);
    const codeLines = $$(".code-line", root);
    let raf = null;
    let started = 0;

    function render(value) {
      const ms = Number(range.value);
      output.textContent = ms + " ms / 步";
      const phase = ms < 5 ? "setup" : ms < 15 ? "reload" : "move";
      stage.textContent = phase === "setup" ? "初始化：TMOD / TH0 / TL0 / EA / ET0 / TR0" :
        phase === "reload" ? "中断入口：方式 1 不自动重装，先恢复 TH0 / TL0" :
        "计数满 25 次：查表，把下一盏灯的位码送到 P2";
      cursor.style.left = Math.min(99, value / ms * 100) + "%";
      const index = Math.floor(value / ms) % 8;
      const pattern = ~(1 << index) & 0xff;
      p2.textContent = "P2 = " + hex(pattern) + "（低电平点亮 L" + (index + 1) + "）";
      leds.forEach((led, i) => led.classList.toggle("on", i === index));
      codeLines.forEach((line) => line.classList.toggle("active", line.dataset.phase === phase));
    }

    function stop() {
      if (raf !== null) cancelAnimationFrame(raf);
      raf = null;
      play.textContent = "自动演示";
    }
    function tick(now) {
      if (!started) started = now;
      const value = (now - started) % 3000;
      const scaled = value / 3000 * Number(range.value) * 3;
      render(scaled);
      raf = requestAnimationFrame(tick);
    }
    range.addEventListener("input", () => render(Math.min(Number(range.value) * .75, Number(range.value))));
    play.addEventListener("click", () => {
      if (raf !== null) return stop();
      started = 0;
      play.textContent = "暂停演示";
      raf = requestAnimationFrame(tick);
    });
    render(Number(range.value) * .75);
  }

  const SEGMENTS = {
    "0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg",
    "5": "acdfg", "6": "acdefg", "7": "abc", "8": "abcdefg", "9": "abcdfg"
  };
  function digitSVG(char) {
    const on = SEGMENTS[char] || "";
    const paths = {
      a: "M8 4 H32", b: "M36 8 V28", c: "M36 34 V54", d: "M8 58 H32",
      e: "M4 34 V54", f: "M4 8 V28", g: "M8 31 H32"
    };
    return '<svg viewBox="0 0 40 64" role="img" aria-label="数字 ' + char + '">' +
      Object.keys(paths).map((key) => '<path d="' + paths[key] + '" class="' +
        (on.includes(key) ? "seg-on" : "seg-off") + '" fill="none" stroke-width="5" stroke-linecap="round"/>').join("") +
      "</svg>";
  }

  function initLesson2() {
    const root = $(document, "#scan-lab").closest("section");
    if (!root) return;
    const rack = $("#scan-display", root);
    const stepOutput = $("#scan-step", root);
    const p0 = $("#scan-p0", root);
    const p2 = $("#scan-p2", root);
    const range = $("#scan-range", root);
    const status = $("#scan-status", root);
    const prev = $("#scan-prev", root);
    const next = $("#scan-next", root);
    const all = $("#scan-all", root);
    const auto = $("#scan-auto", root);
    const counter = $("#counter-value", root);
    const counterPlay = $("#counter-play", root);
    const counterStep = $("#counter-step", root);
    const counterReset = $("#counter-reset", root);
    const counterTick = $("#counter-tick", root);
    const tableA = [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F];
    const select = [0xFE, 0xFD, 0xFB, 0xF7, 0xEF, 0xDF];
    let index = 0;
    let timer = null;
    let count = 0;
    let tick = 0;
    let countTimer = null;

    function digits(value) { return String(value).padStart(6, "0").slice(-6).split(""); }
    function renderScan() {
      const chars = digits(123456);
      rack.innerHTML = chars.map((char, i) =>
        '<div class="seven-cell' + (index === i ? " active" : "") + '">' + digitSVG(char) +
        "<small>D" + i + "</small></div>").join("");
      if (index < 0) {
        stepOutput.textContent = "视觉暂留：六位看起来同时亮";
        p0.textContent = "P0：六个段码在 6 ms 内轮流出现";
        p2.textContent = "P2：FE → FD → FB → F7 → EF → DF";
      } else {
        stepOutput.textContent = "当前只点亮第 " + (index + 1) + " 位";
        p0.textContent = "P0 = " + hex(tableA[Number(chars[index])]);
        p2.textContent = "P2 = " + hex(select[index]);
      }
    }
    function stopScan() {
      if (timer !== null) clearInterval(timer);
      timer = null;
      auto.textContent = "自动扫描";
    }
    prev.addEventListener("click", () => { stopScan(); index = index < 0 ? 5 : (index + 5) % 6; renderScan(); });
    next.addEventListener("click", () => { stopScan(); index = (index + 1) % 6; renderScan(); });
    all.addEventListener("click", () => { stopScan(); index = -1; renderScan(); });
    auto.addEventListener("click", () => {
      if (timer !== null) return stopScan();
      index = 0;
      renderScan();
      auto.textContent = "暂停扫描";
      timer = setInterval(() => { index = (index + 1) % 6; renderScan(); }, 220);
    });
    range.addEventListener("input", () => {
      const per = Number(range.value);
      const round = per * 6;
      const hz = 1000 / round;
      status.textContent = "每位 " + per + " ms：一轮 " + round.toFixed(1) + " ms，刷新 " + hz.toFixed(1) + " Hz，占空比 16.7%。" +
        (hz < 50 ? "低于约 50 Hz，慢扫会闪烁，位间残影更明显。" : "高于约 50 Hz，视觉暂留让六位看起来稳定。");
    });
    function renderCounter() {
      counter.textContent = String(count).padStart(6, "0");
      counterTick.textContent = tick;
    }
    function stopCounter() {
      if (countTimer !== null) clearInterval(countTimer);
      countTimer = null;
      counterPlay.textContent = "开始计数";
    }
    counterPlay.addEventListener("click", () => {
      if (countTimer !== null) return stopCounter();
      counterPlay.textContent = "暂停计数";
      countTimer = setInterval(() => { count = (count + 1) % 1000000; tick++; renderCounter(); }, 100);
    });
    counterStep.addEventListener("click", () => { stopCounter(); count = (count + 1) % 10; tick++; renderCounter(); });
    counterReset.addEventListener("click", () => { stopCounter(); count = 0; tick = 0; renderCounter(); });
    renderScan();
    renderCounter();
    range.dispatchEvent(new Event("input"));
  }

  function timerByte(fosc, baud) {
    const divisor = fosc / (32 * 12 * baud);
    const reload = 256 - divisor;
    const candidates = [Math.floor(reload), Math.ceil(reload)];
    let best = null;
    candidates.forEach((value) => {
      if (value < 0 || value > 255) return;
      const actual = fosc / (32 * 12 * (256 - value));
      const error = (actual - baud) / baud * 100;
      if (!best || Math.abs(error) < Math.abs(best.error)) best = { value, actual, error };
    });
    return best;
  }

  function initLesson3() {
    const root = $(document, "#uart-lab");
    if (!root) return;
    const frame = document.querySelector("#uart-frame");
    const data = document.querySelector("#uart-data");
    const send = document.querySelector("#uart-send");
    const range = document.querySelector("#baud-range");
    const baudOutput = document.querySelector("#baud-output");
    const reload = document.querySelector("#th1-value");
    const actual = document.querySelector("#actual-baud");
    const bitTime = document.querySelector("#bit-time");
    const error11 = document.querySelector("#error-11");
    const error12 = document.querySelector("#error-12");
    const log = document.querySelector("#uart-log");
    let animation = null;
    let bytes = "A";

    function drawFrame(char, active = -1) {
      const code = char.charCodeAt(0) & 0xff;
      const bits = [];
      for (let i = 0; i < 8; i++) bits.push(String((code >> i) & 1));
      const cells = [{ bit: "0", label: "起始", kind: "start" }]
        .concat(bits.map((bit, i) => ({ bit, label: "D" + i, kind: "" })))
        .concat([{ bit: "1", label: "停止", kind: "stop" }]);
      frame.innerHTML = cells.map((cell, i) =>
        '<div class="bit ' + cell.kind + (i === active ? " active" : "") + '">' + cell.bit +
        "<small>" + cell.label + "</small></div>").join("");
    }
    function updateBaud() {
      const baud = Number(range.value);
      const r11 = timerByte(11059200, baud);
      const r12 = timerByte(12000000, baud);
      baudOutput.textContent = baud.toLocaleString("zh-CN") + " bit/s";
      reload.textContent = hex(r11.value);
      actual.textContent = r11.actual.toFixed(1) + " bit/s";
      bitTime.textContent = (1e6 / r11.actual).toFixed(2) + " μs / 位";
      error11.textContent = (r11.error >= 0 ? "+" : "") + r11.error.toFixed(2) + "%";
      error12.textContent = (r12.error >= 0 ? "+" : "") + r12.error.toFixed(2) + "%（TH1=" + hex(r12.value) + "）";
      document.querySelector("#compare-11-actual").textContent = r11.actual.toFixed(1) + " bit/s";
      document.querySelector("#compare-12-th1").textContent = hex(r12.value);
      document.querySelector("#compare-12-actual").textContent = r12.actual.toFixed(1) + " bit/s";
    }
    send.addEventListener("click", () => {
      const text = (data.value || "A").trim().charAt(0) || "A";
      bytes = text;
      drawFrame(text);
      log.textContent = "发送 " + hex(text.charCodeAt(0) & 0xff) + "（字符 " + text + "）。SBUF 写入后 TI=1；接收端按当前波特率采样。";
      if (animation !== null) clearInterval(animation);
      let active = 0;
      animation = setInterval(() => {
        drawFrame(text, active);
        active++;
        if (active > 9) {
          clearInterval(animation);
          animation = null;
          drawFrame(text);
          log.textContent += "\n一帧接收完成：RI=1。ISR 必须软件清零 TI / RI，否则下一帧无法正常触发。";
        }
      }, 130);
    });
    range.addEventListener("input", updateBaud);
    drawFrame(bytes);
    updateBaud();
  }

  document.addEventListener("DOMContentLoaded", () => {
    initQuizzes();
    if (lesson === "0001") initLesson1();
    if (lesson === "0002") initLesson2();
    if (lesson === "0003") initLesson3();
  });
})();
