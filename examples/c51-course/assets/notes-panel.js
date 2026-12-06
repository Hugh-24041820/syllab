// 课谱笔记面板（v0.1 模板）
// 真实项目里由本地笔记服务落盘；这里先做 localStorage 队列，避免课程页失去记录能力。
(function () {
  const KEY = "syllab.notes.queue";
  const page = location.pathname.split("/").pop() || "unknown";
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

    const drawer = document.createElement("div");
    drawer.className = "notes-drawer";
    drawer.innerHTML = `
      <h3>记一条笔记</h3>
      <textarea placeholder="哪里没看懂？先写你的话，不要等复习时再回忆。"></textarea>
      <div class="row">
        <button type="button" data-act="cancel">取消</button>
        <button type="button" class="primary" data-act="save">保存</button>
      </div>`;
    const area = drawer.querySelector("textarea");

    orb.addEventListener("click", () => {
      drawer.classList.toggle("open");
      if (drawer.classList.contains("open")) area.focus();
    });
    drawer.addEventListener("click", (e) => {
      const act = e.target.getAttribute("data-act");
      if (act === "cancel") drawer.classList.remove("open");
      if (act === "save") {
        const text = area.value.trim();
        if (!text) return;
        const list = load();
        list.push({ ts: new Date().toISOString(), page, anchor: heading("h2"), note: text });
        save(list);
        area.value = "";
        drawer.classList.remove("open");
      }
    });

    const mount = document.querySelector(".notes-panel") || document.body;
    mount.appendChild(orb);
    mount.appendChild(drawer);

    // 方便截图/演示：?notes=open 时默认展开笔记面板
    if (new URLSearchParams(location.search).get("notes") === "open") {
      drawer.classList.add("open");
    }
  });
})();
