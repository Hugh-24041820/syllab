/* seg7.js — 数码管教学组件（assets 组件 #6，配套 seg7.css）
   三个工具：
     1) 段码解码器 <div data-seg7="decode"></div>
        把一个 8 位十六进制数逐位摊开：位 → 段 → 电平 → 亮灭，并把结果画在数码管上。
     2) 动态扫描步进器 <div data-seg7="scan"></div>
        6 位数码管逐位扫描：任一步只亮一位，同时显示该步的 P0（段码）/ P2（位码）。
     3) 完整计数器效果模拟器 <div data-seg7="counter"></div>
        把一个"10ms 定时中断 + 6 位动态扫描"的完整效果跑起来：数值每 10ms 加 1、
        屏上看起来是 6 位同时亮；可慢放、可切"显示扫描过程"看每一帧只亮一位。

   ★ 三者都是「教学模型」：段码解码器只按"位与段的对应关系 + 你选的极性"画图，
     不模拟真实器件的电流、亮度、驱动器时序；扫描步进器与计数器模拟器也不做电气仿真，
     只把"任一时刻只有一位亮"和"数值按 10ms 递增"这两件事摆出来。真实效果以实验台为准。

   段码口径：位序 D7=dp D6=g D5=f D4=e D3=d D2=c D1=b D0=a
     TABLE_A：1 = 亮（同相/开漏驱动，如 74LS07）—— 本课程实验二按这一套
     TABLE_B：0 = 亮（反相驱动，如 74LS240）—— 实验书 3.2.1/3.2.4 那块模块用这一套
   两套互为按位取反，画出来的数字形状相同，只有字节值不同。           */
(function () {
  var SEGS = [
    { k: 'a',  d: 0, cn: '上横' },
    { k: 'b',  d: 1, cn: '右上竖' },
    { k: 'c',  d: 2, cn: '右下竖' },
    { k: 'd',  d: 3, cn: '下横' },
    { k: 'e',  d: 4, cn: '左下竖' },
    { k: 'f',  d: 5, cn: '左上竖' },
    { k: 'g',  d: 6, cn: '中横' },
    { k: 'dp', d: 7, cn: '小数点' }
  ];
  /* 七段几何：viewBox 0 0 64 106 */
  var GEO = {
    a:  'M12 12 H52', b: 'M52 12 V50', c: 'M52 56 V94', d: 'M12 94 H52',
    e: 'M12 56 V94', f: 'M12 12 V50', g: 'M12 53 H52'
  };

  /* A 套（1 = 亮）：同相/开漏驱动，如 74LS07 —— 实验二用这一套 */
  var TABLE_A = [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07,
                 0x7F, 0x6F, 0x77, 0x7C, 0x39, 0x5E, 0x79, 0x71];
  /* B 套（0 = 亮）：反相驱动，如 74LS240 */
  var TABLE_B = [0xC0, 0xF9, 0xA4, 0xB0, 0x99, 0x92, 0x82, 0xF8,
                 0x80, 0x90, 0x88, 0x83, 0xC6, 0xA1, 0x86, 0x8E];
  var CHARS = ['0','1','2','3','4','5','6','7','8','9','A','b','C','d','E','F'];

  function hx(v) { return '0x' + v.toString(16).toUpperCase().padStart(2, '0'); }
  function bin8(v) { return v.toString(2).padStart(8, '0'); }
  function tableOf(pol) { return pol === 'dir' ? TABLE_A : TABLE_B; }
  function litSet(value, polarity) {
    var s = {};
    SEGS.forEach(function (s0) {
      var bit = (value >> s0.d) & 1;
      s[s0.k] = polarity === 'dir' ? (bit === 1) : (bit === 0);
    });
    return s;
  }
  function digitSVG(lit, opt) {
    opt = opt || {};
    var w = opt.width || 78;
    var parts = SEGS.filter(function (s) { return s.k !== 'dp'; }).map(function (s) {
      return '<path class="seg-line ' + (lit[s.k] ? 'on' : 'off') + '" d="' + GEO[s.k] + '"/>';
    }).join('');
    parts += '<circle class="dp ' + (lit.dp ? 'on' : 'off') + '" cx="58" cy="97" r="4.5"/>';
    if (opt.tags) {
      parts += SEGS.map(function (s) {
        var p = { a: [32, 7], b: [58, 31], c: [58, 75], d: [32, 104],
                  e: [6, 75], f: [6, 31], g: [32, 53], dp: [58, 104] }[s.k];
        return '<text class="tag" x="' + p[0] + '" y="' + p[1] + '" text-anchor="middle">' + s.k + '</text>';
      }).join('');
    }
    return '<svg class="digit" viewBox="0 0 64 106" width="' + w + '" height="' + Math.round(w * 106 / 64) + '">' + parts + '</svg>';
  }
  /* 画一个数字（0~15）：只关心"哪些段亮"，与极性无关（用 A 套 + dir 表达） */
  function digitByChar(ch, width) {
    return digitSVG(litSet(TABLE_A[ch], 'dir'), { width: width });
  }

  /* ---------------- 工具 1：段码解码器 ---------------- */
  function initDecode(root) {
    var value = 0x3F, polarity = 'dir';          /* 默认按实验二的 A 套（1 = 亮） */
    root.classList.add('seg7');
    root.innerHTML =
      '<div class="seg7-body">' +
      '  <div class="seg7-fig" id="d-fig"></div>' +
      '  <div class="seg7-side">' +
      '    <div class="valrow"><span class="k">段码</span><span id="d-hex"></span>' +
      '      <span class="k">二进制(D7→D0)</span><span id="d-bin"></span>' +
      '      <span class="k">显示</span><span id="d-char"></span></div>' +
      '    <div class="btnrow" id="d-presets"></div>' +
      '    <div class="btnrow"><button type="button" id="d-pol"></button></div>' +
      '    <table class="seg-tab"><thead><tr><th>段</th><th>中文</th><th>位</th><th>该位</th><th>段端电平</th><th>结果</th></tr></thead>' +
      '    <tbody id="d-rows"></tbody></table>' +
      '    <p class="model-note">这是教学模型：它只按「位 ↔ 段」的对应关系和当前极性画图，不模拟亮度、电流与驱动器时序。真实的亮灭以实验台为准。</p>' +
      '  </div></div>';

    var presets = [
      ['0x3F → 0（A 套）', 0x3F], ['0xC0 → 0（B 套）', 0xC0], ['0x06 → 1', 0x06],
      ['0x80 → 8', 0x80], ['0x88 → A', 0x88], ['0x00（8 位全 0）', 0x00], ['0xFF（8 位全 1）', 0xFF]
    ];
    presets.forEach(function (p) {
      var b = document.createElement('button');
      b.type = 'button'; b.textContent = p[0];
      b.addEventListener('click', function () { value = p[1]; render(); });
      root.querySelector('#d-presets').appendChild(b);
    });
    root.querySelector('#d-pol').addEventListener('click', function () {
      polarity = polarity === 'dir' ? 'inv' : 'dir'; render();
    });

    function render() {
      var lit = litSet(value, polarity);
      root.querySelector('#d-fig').innerHTML = digitSVG(lit, { width: 104, tags: true });
      root.querySelector('#d-hex').textContent = hx(value);
      root.querySelector('#d-bin').textContent = bin8(value);
      var hit = tableOf(polarity).indexOf(value);
      root.querySelector('#d-char').textContent = hit >= 0 ? CHARS[hit] : '（不在字型表里）';
      root.querySelector('#d-pol').textContent = polarity === 'dir'
        ? '当前极性：1 = 亮（同相/开漏驱动，74LS07）——点此切到反相驱动'
        : '当前极性：0 = 亮（反相驱动，74LS240）——点此切回同相驱动';
      var rows = SEGS.map(function (s) {
        var bit = (value >> s.d) & 1;
        var on = lit[s.k];
        var lvl = polarity === 'dir' ? (bit === 1 ? '高电平' : '低电平') : (bit === 0 ? '高电平' : '低电平');
        return '<tr class="' + (on ? 'hot' : 'cold') + '"><td class="n">' + s.k + '</td><td>' + s.cn +
          '</td><td class="n">D' + s.d + '</td><td class="n">' + bit + '</td><td>' + lvl +
          '</td><td>' + (on ? '亮' : '灭') + '</td></tr>';
      }).join('');
      root.querySelector('#d-rows').innerHTML = rows;
    }
    render();
  }

  /* ---------------- 工具 2：动态扫描步进器 ---------------- */
  function initScan(root) {
    root.classList.add('seg7');
    var num = 123456, idx = 0, timer = null;
    /* 位码表按「P2.5 接最左位」填写，与实验书 3.2.4 的 0DFH 起步一致 */
    var DIGSEL = [0xDF, 0xEF, 0xF7, 0xFB, 0xFD, 0xFE];

    root.innerHTML =
      '<div class="valrow"><span class="k">要显示的 6 位十进制数值</span>' +
      '  <input id="s-num" type="number" min="0" max="999999" value="123456" style="width:8rem;font-family:var(--mono)">' +
      '  <span class="k">一轮 6.08ms ≈ 164Hz</span></div>' +
      '<div class="rack" id="s-rack"></div>' +
      '<div class="btnrow"><button type="button" id="s-prev">上一位</button>' +
      '  <button type="button" id="s-next">下一位</button>' +
      '  <button type="button" id="s-auto">自动连播</button>' +
      '  <button type="button" id="s-all">看全部（人眼的效果）</button></div>' +
      '<div class="valrow"><span class="k">此时</span><span id="s-p0"></span>' +
      '  <span class="k">／</span><span id="s-p2"></span>' +
      '  <span class="k">／</span><span id="s-who"></span></div>' +
      '<p class="model-note">这是教学模型：图中亮的只有一位，正是动态扫描在某一瞬间的真实画面（其余位此刻是灭的）。它不仿真亮度与余辉，只摆出「一位一位轮流亮」这个事实；"看全部"就是人眼因视觉暂留看到的结果。段码按实验二的 <b>A 套</b>显示（1 = 亮，配 74LS07）；若你的表用 B 套，数值按位取反即可。</p>';

    function digitsOf(v) {
      var d = [], s = String(v).padStart(6, '0').slice(-6);
      for (var i = 0; i < 6; i++) d.push(parseInt(s[i], 10));
      return d;
    }
    function render() {
      var ds = digitsOf(num);
      root.querySelector('#s-rack').innerHTML = ds.map(function (ch, i) {
        var lit = idx === -1 || idx === i;
        return '<div class="cell' + (lit ? ' lit' : '') + '">' +
          (lit ? digitByChar(ch, 62) : digitSVG({}, { width: 62 })) +
          '<div class="pos">第' + (i + 1) + '位</div></div>';
      }).join('');
      if (idx === -1) {
        root.querySelector('#s-p0').textContent = 'P0 = 各位段码轮流送（一轮 6 次都出现过）';
        root.querySelector('#s-p2').textContent = 'P2 = 位码轮流送 0xDF→0xFE';
        root.querySelector('#s-who').textContent = '6 位看起来同时亮';
      } else {
        root.querySelector('#s-p0').textContent = 'P0 = ' + hx(TABLE_A[ds[idx]]);
        root.querySelector('#s-p2').textContent = 'P2 = ' + hx(DIGSEL[idx]);
        root.querySelector('#s-who').textContent = '只有第 ' + (idx + 1) + ' 位亮（数字 ' + ds[idx] + '）';
      }
    }
    function stop() { if (timer) { clearInterval(timer); timer = null; root.querySelector('#s-auto').classList.remove('ok'); } }
    root.querySelector('#s-num').addEventListener('input', function (e) {
      num = Math.max(0, Math.min(999999, parseInt(e.target.value || '0', 10)));
      render();
    });
    root.querySelector('#s-prev').addEventListener('click', function () { stop(); idx = (idx + 5) % 6; render(); });
    root.querySelector('#s-next').addEventListener('click', function () { stop(); idx = (idx + 1) % 6; render(); });
    root.querySelector('#s-all').addEventListener('click', function () { stop(); idx = -1; render(); });
    root.querySelector('#s-auto').addEventListener('click', function () {
      if (timer) { stop(); return; }
      idx = 0; render();
      root.querySelector('#s-auto').classList.add('ok');
      timer = setInterval(function () { idx = (idx + 1) % 6; render(); }, 220);
    });
    render();
  }

  /* ---------------- 工具 3：完整计数器效果模拟器 ---------------- */
  var counters = [];
  function fmtTime(sec) {
    if (sec < 60) return sec.toFixed(2) + ' 秒';
    if (sec < 3600) return Math.floor(sec / 60) + ' 分 ' + (sec % 60).toFixed(2) + ' 秒';
    return Math.floor(sec / 3600) + ' 时 ' + Math.floor(sec % 3600 / 60) + ' 分 ' + Math.floor(sec % 60) + ' 秒';
  }
  function initCounter(root) {
    root.classList.add('seg7');
    var DIGSEL = [0xDF, 0xEF, 0xF7, 0xFB, 0xFD, 0xFE];
    var st = { count: 0, running: false, speed: 0.05, showScan: false, fmt: 'count', frame: 0, last: null, raf: null };

    root.innerHTML =
      '<div class="ctr-rack" id="c-rack"></div>' +
      '<div class="ctr-grid">' +
      '  <span>屏上显示的数<b id="c-val">000000</b></span>' +
      '  <span>已计时间<b id="c-time">0.00 秒</b></span>' +
      '  <span>10ms 中断次数<b id="c-tick">0</b></span>' +
      '  <span>当前倍速<b id="c-sp">0.05×</b></span>' +
      '</div>' +
      '<div class="btnrow">' +
      '  <button type="button" id="c-play">▶ 运行</button>' +
      '  <button type="button" id="c-reset">⟲ 复位到 000000</button>' +
      '  <button type="button" id="c-scan">切换：显示扫描过程（慢动作）</button>' +
      '  <button type="button" id="c-fmt">切换显示格式：计数值 ⇄ 时分秒</button>' +
      '</div>' +
      '<div class="btnrow" style="align-items:center">' +
      '  <span class="k" style="font-size:.84rem;color:var(--ink-soft)">倍速：</span>' +
      '  <button type="button" data-sp="1">1×（真实速度）</button>' +
      '  <button type="button" data-sp="0.2">0.2×</button>' +
      '  <button type="button" data-sp="0.05">0.05×（推荐）</button>' +
      '  <button type="button" data-sp="0.01">0.01×</button>' +
      '</div>' +
      '<div class="ctr-state" id="c-state"></div>' +
      '<p class="model-note">这是教学模型：它演示「程序跑起来屏幕上会出现什么」，不是电气仿真。真实扫描是<b>每位约 1ms、每秒扫约 162 圈</b>；浏览器的刷新率只有每秒 60 帧，所以"显示扫描过程"那一档是<b>刻意的慢动作</b>（每帧才换一位，比真实慢 6 倍以上）——真实速度下这一档人眼根本看不见。</p>';

    function digitsOf(v) {
      var s = String(v).padStart(6, '0').slice(-6), d = [];
      for (var i = 0; i < 6; i++) d.push(parseInt(s[i], 10));
      return d;
    }
    function pad2(n) { return [Math.floor(n / 10) % 10, n % 10]; }
    /* 同一个计数值的两种显示口径：① 直接显示计数（十进制，满十进一）
       ② 换算成 时.分.秒（60 进制进位，小数点当分隔符，与课件 p127 的时钟格式一致） */
    function view() {
      var c = Math.floor(st.count);
      if (st.fmt === 'count') {
        var d = digitsOf(c);
        return { ds: d, dp: [0, 0, 0, 0, 0, 0], text: d.join(''), mode: 'count' };
      }
      var t = Math.floor(c / 100);                                  /* 整秒数 = 计数 ÷ 100 */
      var ds = pad2(Math.floor(t / 3600) % 100).concat(pad2(Math.floor(t / 60) % 60), pad2(t % 60));
      return {
        ds: ds, dp: [0, 1, 0, 1, 0, 0], mode: 'clock',
        text: '' + ds[0] + ds[1] + '.' + ds[2] + ds[3] + '.' + ds[4] + ds[5]
      };
    }
    function digitWith(ch, dpOn, width) {
      var lit = litSet(TABLE_A[ch], 'dir');
      lit.dp = !!dpOn;                       /* 小数点单独控制（时钟格式用它当分隔符） */
      return digitSVG(lit, { width: width });
    }
    function render() {
      var v = view(), ds = v.ds;
      var one = (st.showScan && st.running) ? (st.frame % 6) : -1;
      root.querySelector('#c-rack').innerHTML = ds.map(function (ch, i) {
        var lit = (one === -1) || (one === i);
        return '<div class="cell' + (lit ? ' lit' : '') + '">' +
          (lit ? digitWith(ch, v.dp[i], 74) : digitSVG({}, { width: 74 })) + '</div>';
      }).join('');
      root.querySelector('#c-val').textContent = v.text;
      root.querySelector('#c-time').textContent = fmtTime(st.count * 0.01);
      root.querySelector('#c-tick').textContent = Math.floor(st.count) + ' 次';
      root.querySelector('#c-sp').textContent = st.speed + '×';
      var fmtLine = (v.mode === 'clock')
        ? '当前显示格式：<b>时.分.秒</b>（计数 ' + Math.floor(st.count) + ' ÷ 100 = 整秒，再按 60 进制进位分成 时/分/秒，小数点当分隔符——这就是"时钟"）'
        : '当前显示格式：<b>计数值</b>（6 位十进制，每 10ms 加 1，满十进一；没有 60 进制进位）';
      if (st.showScan && st.running) {
        var i = one;
        var code = TABLE_A[ds[i]] | (v.dp[i] ? 0x80 : 0);
        root.querySelector('#c-state').innerHTML = fmtLine + '<br>' +
          '扫描到第 ' + (i + 1) + ' 位：P2 = ' + hx(DIGSEL[i]) +
          '（该位公共阴极拉低）｜ P0 = ' + hx(code) +
          '（数字 ' + ds[i] + ' 的段码' + (v.dp[i] ? '，含小数点' : '') + '，A 套）｜ 其余 5 位此刻全灭';
      } else if (st.showScan) {
        root.querySelector('#c-state').innerHTML = fmtLine + '<br>（已暂停，点"运行"后才会看到扫描在走）';
      } else {
        root.querySelector('#c-state').innerHTML = fmtLine + '<br>' +
          '你现在看到的是<b>人眼合成</b>的效果：6 位同时亮。实际上每秒扫约 162 圈、每圈只有一位亮，' +
          '眼睛把 6 帧合成了一张图。想看"某一瞬间只有一位亮"，点"显示扫描过程"按钮。';
      }
    }
    function tick(ts) {
      if (!st.running) { st.raf = null; return; }
      if (st.last === null) st.last = ts;
      var dt = Math.min(0.25, (ts - st.last) / 1000);   /* 切走标签页时不要一次跳太多 */
      st.last = ts;
      st.count += dt * st.speed * 100;                  /* 每 10ms 加 1 → 每秒加 100 */
      if (st.count >= 1000000) st.count = 0;            /* 溢出归零（真程序里也是这样） */
      st.frame++;
      render();
      st.raf = requestAnimationFrame(tick);
    }
    function play() {
      st.running = true; st.last = null;
      root.querySelector('#c-play').textContent = '⏸ 暂停';
      if (!st.raf) st.raf = requestAnimationFrame(tick);
      render();
    }
    function pause() {
      st.running = false;
      root.querySelector('#c-play').textContent = '▶ 运行';
      render();
    }
    root.querySelector('#c-play').addEventListener('click', function () { st.running ? pause() : play(); });
    root.querySelector('#c-reset').addEventListener('click', function () { st.count = 0; render(); });
    root.querySelector('#c-scan').addEventListener('click', function () { st.showScan = !st.showScan; render(); });
    root.querySelector('#c-fmt').addEventListener('click', function () { st.fmt = (st.fmt === 'count' ? 'clock' : 'count'); render(); });
    root.querySelectorAll('[data-sp]').forEach(function (b) {
      if (parseFloat(b.getAttribute('data-sp')) === st.speed) b.classList.add('on');
      b.addEventListener('click', function () {
        st.speed = parseFloat(b.getAttribute('data-sp'));
        root.querySelectorAll('[data-sp]').forEach(function (o) { o.classList.remove('on'); });
        b.classList.add('on');
        render();
      });
    });
    render();

    /* 供自动验收/教学演示使用：按"模拟秒数"直接推进，不依赖动画 */
    counters.push({
      advance: function (simSec) {
        st.count += simSec * 100;
        if (st.count >= 1000000) st.count = 0;
        render();
        return Math.floor(st.count);
      },
      state: function () { return { count: Math.floor(st.count), running: st.running, speed: st.speed, showScan: st.showScan }; }
    });
  }

  function boot() {
    document.querySelectorAll('[data-seg7="decode"]').forEach(initDecode);
    document.querySelectorAll('[data-seg7="scan"]').forEach(initScan);
    document.querySelectorAll('[data-seg7="counter"]').forEach(initCounter);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
  window.HermesSeg7 = {
    litSet: litSet, digitSVG: digitSVG, digitByChar: digitByChar,
    TABLE_A: TABLE_A, TABLE_B: TABLE_B, TABLE: TABLE_B, SEGS: SEGS, counters: counters
  };
})();
