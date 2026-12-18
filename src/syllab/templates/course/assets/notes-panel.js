// 课谱笔记面板（v2 模板）
// 保存优先 POST /api/notes 落盘 .notes/*.jsonl；连不上服务时进 localStorage 队列，
// 下次载入自动合并，也可「导出 JSONL」后在终端跑 `syllab notes import <文件>`。
// 选中课节里的任意一句话，会出现「记下这句」，把原文带进笔记，不用再复述问题。
(function () {
  const KEY = "syllab.notes.queue";
  const API = "/api/notes";
  const rawPage = location.pathname.split("/").pop() || "unknown";
  let page = rawPage;
  try { page = decodeURIComponent(rawPage); } catch { page = rawPage; }
  const lesson = (page.match(/^(\d{4})/) || [])[1] || "";
  const defaultPlaceholder = "哪里没看懂？先写你的话，不要等复习时再回忆。";
  const heading = (sel) => {
    const h = document.querySelector(sel);
    return h ? (h.textContent || "").trim().slice(0, 80) : "";
  };
  const load = () => {
    try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { return []; }
  };
  const save = (list) => localStorage.setItem(KEY, JSON.stringify(list.slice(-200)));
  const newId = () => {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    let hex = "";
    for (let i = 0; i < 16; i += 1) hex += Math.floor(Math.random() * 16).toString(16);
    return `n_${hex}`;
  };
  const postNotes = (notes) =>
    fetch(API, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ notes }),
    }).then((res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json();
    });
  const stamp = () => {
    const d = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}`;
  };

  document.addEventListener("DOMContentLoaded", () => {
    const orb = document.createElement("button");
    orb.className = "notes-orb";
    orb.type = "button";
    orb.textContent = "笔记";
    orb.title = "记下此刻的疑问";
    orb.setAttribute("aria-expanded", "false");

    const drawer = document.createElement("div");
    drawer.className = "notes-drawer";
    drawer.setAttribute("role", "dialog");
    drawer.setAttribute("aria-label", "记一条笔记");
    drawer.innerHTML = `
      <h3>记一条笔记</h3>
      <blockquote class="notes-quote" hidden></blockquote>
      <textarea placeholder="${defaultPlaceholder}" maxlength="2000"></textarea>
      <p class="notes-status" role="status" hidden></p>
      <div class="row">
        <button type="button" data-act="cancel">取消</button>
        <button type="button" class="primary" data-act="save">保存</button>
      </div>
      <div class="notes-queue" hidden>
        <span class="notes-queue-count"></span>
        <button type="button" data-act="export">导出 JSONL</button>
        <p class="notes-queue-hint">连上服务前先导出，再在终端运行 <code>syllab notes import &lt;文件&gt;</code></p>
      </div>`;
    const area = drawer.querySelector("textarea");
    const quoteEl = drawer.querySelector(".notes-quote");
    const statusEl = drawer.querySelector(".notes-status");
    const queueEl = drawer.querySelector(".notes-queue");
    const queueCountEl = drawer.querySelector(".notes-queue-count");

    const showStatus = (text) => {
      statusEl.textContent = text;
      statusEl.hidden = !text;
    };
    const renderQueue = () => {
      const count = load().length;
      queueEl.hidden = count === 0;
      queueCountEl.textContent = `有 ${count} 条暂存未同步`;
    };

    const selectBtn = document.createElement("button");
    selectBtn.className = "notes-select-btn";
    selectBtn.type = "button";
    selectBtn.textContent = "记下这句";
    selectBtn.hidden = true;
    selectBtn.setAttribute("aria-label", "把选中的句子记进笔记");

    let selectedQuote = "";
    const hideSelect = () => {
      selectBtn.hidden = true;
      selectedQuote = "";
    };
    const resetQuote = () => {
      quoteEl.hidden = true;
      quoteEl.textContent = "";
      delete quoteEl.dataset.quote;
      area.placeholder = defaultPlaceholder;
    };
    const setOpen = (open) => {
      drawer.classList.toggle("open", open);
      orb.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) area.focus();
    };

    orb.addEventListener("click", () => {
      resetQuote();
      showStatus("");
      setOpen(!drawer.classList.contains("open"));
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && drawer.classList.contains("open")) setOpen(false);
    });
    drawer.addEventListener("click", (e) => {
      const act = e.target.getAttribute("data-act");
      if (act === "cancel") setOpen(false);
      if (act === "export") {
        const list = load();
        if (!list.length) return;
        const text = list.map((item) => JSON.stringify(item)).join("\n") + "\n";
        const blob = new Blob([text], { type: "application/jsonl" });
        const link = document.createElement("a");
        const url = URL.createObjectURL(blob);
        link.href = url;
        link.download = `syllab-notes-${stamp()}.jsonl`;
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        return;
      }
      if (act === "save") {
        const text = area.value.trim();
        if (!text) return;
        const note = {
          v: 2,
          id: newId(),
          ts: new Date().toISOString(),
          lesson,
          page,
          anchor: heading("h2"),
          quote: quoteEl.dataset.quote || "",
          note: text,
          source: "page",
          synced: false,
        };
        const clear = () => {
          area.value = "";
          hideSelect();
          resetQuote();
          showStatus("");
        };
        const queueIt = () => {
          const list = load();
          list.push(note);
          save(list);
          renderQueue();
          area.value = "";
          hideSelect();
          resetQuote();
          showStatus("已暂存本机（未同步）");
        };
        postNotes([note])
          .then((data) => {
            if (data && (data.saved === 1 || data.skipped === 1)) {
              clear();
              setOpen(false);
            } else {
              queueIt();
            }
          })
          .catch(queueIt);
      }
    });

    document.body.appendChild(orb);
    document.body.appendChild(drawer);
    document.body.appendChild(selectBtn);

    // 选中课节里的句子 -> 浮出「记下这句」-> 笔记带上原文
    const onSelection = () => {
      if (drawer.classList.contains("open")) { hideSelect(); return; }
      const sel = window.getSelection();
      if (!sel || !sel.rangeCount || sel.isCollapsed) { hideSelect(); return; }
      const text = sel.toString().replace(/\s+/g, " ").trim();
      if (text.length < 2) { hideSelect(); return; }
      const anchor = sel.anchorNode;
      const el = anchor && (anchor.nodeType === 1 ? anchor : anchor.parentElement);
      if (!el || el.closest(".notes-drawer, textarea, input, button, .notes-select-btn")) {
        hideSelect();
        return;
      }
      const rect = sel.getRangeAt(0).getBoundingClientRect();
      if (!rect || (rect.width === 0 && rect.height === 0)) { hideSelect(); return; }
      selectedQuote = text.slice(0, 500);
      const left = Math.min(Math.max(rect.left + rect.width / 2, 84), window.innerWidth - 84);
      const top = Math.min(Math.max(rect.bottom + 8, 8), window.innerHeight - 48);
      selectBtn.style.left = `${left}px`;
      selectBtn.style.top = `${top}px`;
      selectBtn.hidden = false;
    };

    document.addEventListener("mouseup", () => setTimeout(onSelection, 0));
    document.addEventListener("keyup", (e) => {
      if (e.key === "Shift" || e.key.startsWith("Arrow")) setTimeout(onSelection, 0);
    });
    document.addEventListener("selectionchange", () => {
      if (!window.getSelection() || !window.getSelection().toString().trim()) hideSelect();
    });
    window.addEventListener("scroll", hideSelect, { passive: true });
    window.addEventListener("resize", hideSelect);
    selectBtn.addEventListener("mousedown", (e) => e.preventDefault());
    selectBtn.addEventListener("click", () => {
      if (!selectedQuote) return;
      const quote = selectedQuote;
      quoteEl.textContent = quote;
      quoteEl.dataset.quote = quote;
      quoteEl.hidden = false;
      area.placeholder = "针对这句话，你的问题是？";
      setOpen(true);
      hideSelect();
      area.setSelectionRange(area.value.length, area.value.length);
    });

    // 载入时把上次没同步的队列推给本地服务；失败静默，队列原样保留
    renderQueue();
    const pending = load();
    if (pending.length) {
      postNotes(pending)
        .then((data) => {
          const done = new Set(
            (data.results || [])
              .filter((item) => item.action === "saved" || item.action === "skipped")
              .map((item) => item.id)
          );
          if (done.size) {
            save(load().filter((item) => !done.has(item.id)));
            renderQueue();
          }
        })
        .catch(() => {});
    }

    // 方便截图/演示：?notes=open 时默认展开笔记面板
    if (new URLSearchParams(location.search).get("notes") === "open") {
      setOpen(true);
    }
  });
})();
