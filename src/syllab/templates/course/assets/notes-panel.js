// 课谱笔记面板（v2 模板）
// 真实项目里由本地笔记服务落盘；这里先做 localStorage 队列，避免课程页失去记录能力。
// 选中课节里的任意一句话，会出现「记下这句」，把原文带进笔记，不用再复述问题。
(function () {
  const KEY = "syllab.notes.queue";
  const page = location.pathname.split("/").pop() || "unknown";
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
      <textarea placeholder="${defaultPlaceholder}"></textarea>
      <div class="row">
        <button type="button" data-act="cancel">取消</button>
        <button type="button" class="primary" data-act="save">保存</button>
      </div>`;
    const area = drawer.querySelector("textarea");
    const quoteEl = drawer.querySelector(".notes-quote");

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
      setOpen(!drawer.classList.contains("open"));
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && drawer.classList.contains("open")) setOpen(false);
    });
    drawer.addEventListener("click", (e) => {
      const act = e.target.getAttribute("data-act");
      if (act === "cancel") setOpen(false);
      if (act === "save") {
        const text = area.value.trim();
        if (!text) return;
        const list = load();
        list.push({
          ts: new Date().toISOString(),
          lesson,
          page,
          anchor: heading("h2"),
          quote: quoteEl.dataset.quote || undefined,
          note: text,
        });
        save(list);
        area.value = "";
        hideSelect();
        resetQuote();
        setOpen(false);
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

    // 方便截图/演示：?notes=open 时默认展开笔记面板
    if (new URLSearchParams(location.search).get("notes") === "open") {
      setOpen(true);
    }
  });
})();
