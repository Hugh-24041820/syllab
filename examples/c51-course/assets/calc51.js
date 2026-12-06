/* calc51.js — 单片机参数计算器（assets 组件 #8，配套 calc51.css）
   两个计算器：
     <div data-calc51="timer"></div>  定时器初值计算器（T0 方式 1）
     <div data-calc51="scan"></div>   动态扫描延时计算器（每位点亮时间 → 循环上限）

   ★ 说明口径（写进页面文案里，避免误读）：
     · 定时器初值计算是**精确公式**，结果就是标准答案（与晶振、机器周期有关，无近似）。
     · 延时计算器是**按 Keil C51 v9.60 实际生成的代码建模**的近似值：循环变量用
       unsigned char 时，内层是 INC + CJNE = 3 个机器周期/次；这个模型经过实测校准
       （for(i<6) for(k<50) → 934 周期 ≈ 1.014ms @11.0592MHz）。真实值以编译后
       反汇编/清单为准（可用 99-临时与脚本/8051周期核算.py 核算）。
*/
(function () {
  var MC_RATIO = 12;                     /* 一个机器周期 = 12 个振荡周期 */

  function hx(v, n) { return '0x' + v.toString(16).toUpperCase().padStart(n || 4, '0'); }
  function fixed(x, d) { return Number(x).toFixed(d === undefined ? 3 : d); }

  /* ---------- 计算：定时器（方式 1，16 位） ---------- */
  function calcTimer(fosc, seconds) {
    var mc = MC_RATIO / fosc;                       /* 机器周期（秒） */
    var n = Math.round(seconds / mc);               /* 需要的计数个数 */
    var max = 65536;
    var r = { fosc: fosc, mc_us: mc * 1e6, seconds: seconds, n: n, max: max, fits: n <= max };
    if (r.fits) {
      r.init = max - n;
      r.th = r.init >> 8; r.tl = r.init & 0xFF;
      r.actual = n * mc;
      r.err = (r.actual - seconds) / seconds * 100;
    } else {
      /* 超过方式 1 的上限 → 必须"基础定时 × 分频次数"，选一个能整除目标的最大基础定时 */
      var cand = [1000, 500, 200, 100, 50, 20, 10, 5, 2, 1];   /* 单位 ms */
      var best = null;
      for (var i = 0; i < cand.length; i++) {
        var t = cand[i], nn = Math.round(t / (mc * 1000));
        if (nn > max) continue;
        var ticks = seconds * 1000 / t;
        var tt = Math.round(ticks);
        if (tt < 2) continue;
        if (best === null || Math.abs(ticks - tt) < Math.abs(best.ticksRaw - best.ticks)) {
          best = { tick_ms: t, n: nn, ticksRaw: ticks, ticks: tt };
          break;                                            /* 从大到小，取第一个可整除的 */
        }
      }
      if (!best) { best = { tick_ms: 1, n: Math.round(1 / (mc * 1000)), ticks: Math.round(seconds * 1000), ticksRaw: seconds * 1000 }; }
      best.init = max - best.n;
      best.th = best.init >> 8; best.tl = best.init & 0xFF;
      best.tick_actual_ms = best.n * mc * 1000;
      best.actual = best.ticks * best.n * mc;
      best.err = (best.actual - seconds) / seconds * 100;
      r.div = best;
    }
    return r;
  }

  /* ---------- 计算：动态扫描延时 ---------- */
  /* 延时函数模型（实测校准）：总周期 = 4 + 155 × 外层次数
       外层初始化 2 + 每次[内层初始化 2 + 内层 50×3 + INC 1 + CJNE 2 = 155] + RET 2 */
  var MODEL = { outer_unit: 155, fixed: 4, inner: 50, inner_cycles: 3 };
  function calcScan(fosc, per_digit_ms, digits) {
    var mc_us = MC_RATIO / fosc * 1e6;
    var need = per_digit_ms * 1000 / mc_us;                 /* 目标周期数 */
    var outer = Math.max(1, Math.round((need - MODEL.fixed) / MODEL.outer_unit));
    var cyc = MODEL.fixed + MODEL.outer_unit * outer;
    var delay_ms = cyc * mc_us / 1000;
    var per = delay_ms + 16 * mc_us / 1000;                 /* 加送码/查表的十几条指令 */
    var round_ms = per * digits;
    return {
      mc_us: mc_us, need: need, outer: outer, cycles: cyc, delay_ms: delay_ms,
      per_ms: per, digits: digits, round_ms: round_ms, refresh: 1000 / round_ms,
      duty: per / round_ms * 100
    };
  }

  /* ---------- 渲染：定时器计算器 ---------- */
  function initTimer(root) {
    root.classList.add('calc51');
    root.innerHTML =
      '<div class="row"><label>晶振频率</label>' +
      '<select id="t-fosc">' +
      '<option value="11059200">11.0592 MHz（实验台常用）</option>' +
      '<option value="12000000">12 MHz</option>' +
      '<option value="6000000">6 MHz</option>' +
      '<option value="24000000">24 MHz</option>' +
      '</select>' +
      '<label style="min-width:auto">自定义</label><input type="number" id="t-fosc-c" class="wide" placeholder="Hz" step="1">' +
      '</div>' +
      '<div class="row"><label>想要的定时周期</label>' +
      '<input type="number" id="t-time" value="10" step="0.1" min="0.001">' +
      '<select id="t-unit"><option value="0.001">ms</option><option value="0.000001">μs</option><option value="1">s</option></select>' +
      '</div>' +
      '<div class="btnrow" id="t-presets"></div>' +
      '<div class="out" id="t-out"></div>';

    [['10ms', 10, 0.001], ['20ms', 20, 0.001], ['50ms', 50, 0.001], ['100ms', 100, 0.001], ['1s', 1, 1]].forEach(function (p) {
      var b = document.createElement('button');
      b.type = 'button'; b.textContent = p[0];
      b.addEventListener('click', function () {
        root.querySelector('#t-time').value = p[1];
        root.querySelector('#t-unit').value = String(p[2]);
        render();
      });
      root.querySelector('#t-presets').appendChild(b);
    });

    function foscNow() {
      var c = parseFloat(root.querySelector('#t-fosc-c').value);
      return c > 0 ? c : parseFloat(root.querySelector('#t-fosc').value);
    }
    function render() {
      var fosc = foscNow();
      var t = parseFloat(root.querySelector('#t-time').value) * parseFloat(root.querySelector('#t-unit').value);
      var o = root.querySelector('#t-out');
      if (!(fosc > 0) || !(t > 0)) { o.innerHTML = '<p class="bad">请输入正的晶振频率与定时周期。</p>'; return; }
      var r = calcTimer(fosc, t);
      var s = '';
      s += '<table class="tight"><tbody>';
      s += '<tr><td>机器周期</td><td class="big">' + fixed(r.mc_us, 4) + ' μs</td><td class="hint">12 ÷ ' + (fosc / 1e6) + 'MHz</td></tr>';
      s += '<tr><td>需要的计数个数</td><td class="big">' + r.n + '</td><td class="hint">目标时间 ÷ 机器周期</td></tr>';
      if (r.fits) {
        s += '<tr><td><strong>定时初值</strong></td><td class="big">' + hx(r.init) + '</td><td class="hint">65536 − ' + r.n + ' = ' + r.init + '</td></tr>';
        s += '<tr><td>寄存器写法</td><td class="big">TH0 = ' + hx(r.th, 2) + '；TL0 = ' + hx(r.tl, 2) + '</td><td class="hint">实际定时 ' + fixed(r.actual * 1000, 4) + ' ms，误差 ' + fixed(r.err, 4) + '%</td></tr>';
        s += '</tbody></table>';
        s += '<p class="hintline">方式 1 单次定时上限 = 65536 个机器周期 = <strong>' + fixed(65536 * r.mc_us / 1000, 2) + ' ms</strong>（本晶振）。要更长只能"基础定时 × 分频次数"。</p>';
        s += '<p><strong>要改的地方（两处必须一致）</strong>：</p>' +
          '<pre><code>' +
          'void main(void)\n{\n    TMOD = 0x01;\n' +
          '    TH0 = ' + hx(r.th, 2) + ';  TL0 = ' + hx(r.tl, 2) + ';      /* ← 改这里（' + fixed(r.actual * 1000, 3) + 'ms @ ' + (fosc / 1e6) + 'MHz） */\n' +
          '    ET0 = 1;  EA = 1;  TR0 = 1;\n}\n\n' +
          'void T0_ISR(void) interrupt 1\n{\n' +
          '    TH0 = ' + hx(r.th, 2) + ';  TL0 = ' + hx(r.tl, 2) + ';      /* ← 和上面写成一样（方式 1 不自动重装） */\n' +
          '    Cnt++;                       /* ← 计数变量，名字按"一个数代表多久"来取 */\n' +
          '}' +
          '</code></pre>';
      } else {
        var d = r.div;
        s += '<tr><td>结果</td><td class="bad">超范围，不能直接装初值</td><td class="hint">方式 1 一次最多 ' + r.max + ' 个计数（' + fixed(65536 * r.mc_us / 1000, 2) + ' ms）</td></tr>';
        s += '</tbody></table>';
        s += '<p class="hintline"><strong>正确做法：基础定时 × 分频次数</strong>——定时器仍按一个较短的周期中断，中断里再用一个变量数够次数才算"一个真正的周期"。</p>';
        s += '<table class="tight"><tbody>' +
          '<tr><td>基础定时</td><td class="big">' + d.tick_ms + ' ms</td><td class="hint">初值 ' + hx(d.init) + '（TH0=' + hx(d.th, 2) + ', TL0=' + hx(d.tl, 2) + '），实际 ' + fixed(d.tick_actual_ms, 4) + ' ms</td></tr>' +
          '<tr><td><strong>分频次数</strong></td><td class="big">' + d.ticks + '</td><td class="hint">' + d.ticks + ' × ' + fixed(d.tick_actual_ms, 3) + 'ms = ' + fixed(d.actual * 1000, 2) + ' ms（误差 ' + fixed(d.err, 4) + '%）</td></tr>' +
          '</tbody></table>';
        s += '<p><strong>要改的地方（三处）</strong>：基础定时的初值（同样是 main 与中断两处）+ 分频次数：</p>' +
          '<pre><code>' +
          'unsigned int cnt_div;                 /* 分频计数单元 */\n' +
          '#define DIV_NUM   ' + d.ticks + '                  /* ← 改这里：数够 ' + d.ticks + ' 次 = ' + fixed(d.actual, 3) + ' 秒 */\n\n' +
          'void T0_ISR(void) interrupt 1\n{\n' +
          '    TH0 = ' + hx(d.th, 2) + ';  TL0 = ' + hx(d.tl, 2) + ';      /* ← 基础定时 ' + d.tick_ms + 'ms 的初值（两处一致） */\n' +
          '    if (++cnt_div >= DIV_NUM) {     /* 够 ' + d.ticks + ' 次了 */\n' +
          '        cnt_div = 0;\n' +
          '        /* 这里写"每 ' + fixed(d.actual, 3) + ' 秒做一次"的事：如 CntTime++ */\n' +
          '    }\n' +
          '}' +
          '</code></pre>';
        s += '<p class="hintline">注意变量命名：基础定时不再是 10ms 以后，<code>Cnt10ms</code> 这种名字会误导自己和老师，改成 <code>CntTime</code> / <code>Cnt1s</code> 之类，注释也一起改。</p>';
      }
      o.innerHTML = s;
    }
    root.querySelector('#t-fosc').addEventListener('change', render);
    root.querySelector('#t-fosc-c').addEventListener('input', render);
    root.querySelector('#t-time').addEventListener('input', render);
    root.querySelector('#t-unit').addEventListener('change', render);
    render();
  }

  /* ---------- 渲染：扫描延时计算器 ---------- */
  function initScanCalc(root) {
    root.classList.add('calc51');
    root.innerHTML =
      '<div class="row"><label>晶振频率</label><select id="s-fosc">' +
      '<option value="11059200">11.0592 MHz</option><option value="12000000">12 MHz</option>' +
      '<option value="6000000">6 MHz</option></select></div>' +
      '<div class="row"><label>想要的每位点亮时间</label>' +
      '<input type="number" id="s-ms" value="1" step="0.1" min="0.1"> ms' +
      '<label style="min-width:auto">位数</label><input type="number" id="s-digits" value="6" min="1" max="8" step="1"></div>' +
      '<div class="btnrow" id="s-presets"></div>' +
      '<div class="out" id="s-out"></div>';

    [['1ms（默认）', 1], ['2ms', 2], ['3ms', 3], ['0.5ms', 0.5]].forEach(function (p) {
      var b = document.createElement('button');
      b.type = 'button'; b.textContent = p[0];
      b.addEventListener('click', function () { root.querySelector('#s-ms').value = p[1]; render(); });
      root.querySelector('#s-presets').appendChild(b);
    });

    function render() {
      var fosc = parseFloat(root.querySelector('#s-fosc').value);
      var ms = parseFloat(root.querySelector('#s-ms').value);
      var digits = Math.max(1, parseInt(root.querySelector('#s-digits').value || '6', 10));
      var o = root.querySelector('#s-out');
      if (!(ms > 0)) { o.innerHTML = '<p class="bad">请输入正的延时时间。</p>'; return; }
      var r = calcScan(fosc, ms, digits);
      var warn = r.refresh < 50 ? '<span class="bad">低于 50Hz，肉眼会看到闪烁</span>'
                                : '<span class="ok">高于 50Hz，看起来是连续亮着的</span>';
      /* 亮度提示的口径：占空比 = 每位时间 ÷ 一轮时间 = 1/位数，与每位点亮时间无关。
         所以改延时只改刷新率，不改亮度。 */
      var dim = '<span class="hint">占空比 = 每位时间 ÷ 一轮时间 = 1/位数，<strong>与你填的每位点亮时间无关</strong>——改这个值只改刷新率，<strong>不会变亮</strong></span>';
      o.innerHTML =
        '<table class="tight"><tbody>' +
        '<tr><td>需要多少机器周期</td><td class="big">' + Math.round(r.need) + ' 个</td><td class="hint">' + fixed(ms, 3) + 'ms ÷ ' + fixed(r.mc_us, 4) + 'μs</td></tr>' +
        '<tr><td><strong>外层循环次数</strong></td><td class="big">' + r.outer + '</td><td class="hint">内层固定 50 次（每次 3 个机器周期 = 150 周期）</td></tr>' +
        '<tr><td>延时函数实际耗时</td><td class="big">' + fixed(r.delay_ms, 3) + ' ms</td><td class="hint">共 ' + r.cycles + ' 个机器周期</td></tr>' +
        '<tr><td>每位实际点亮时间</td><td class="big">' + fixed(r.per_ms, 3) + ' ms</td><td class="hint">再加送码/查表的十几条指令</td></tr>' +
        '<tr><td>一轮 ' + digits + ' 位</td><td class="big">' + fixed(r.round_ms, 3) + ' ms</td><td class="hint">刷新率 ' + fixed(r.refresh, 1) + ' Hz —— ' + warn + '</td></tr>' +
        '<tr><td>占空比</td><td class="big">' + fixed(r.duty, 1) + ' %</td><td>' + dim + '</td></tr>' +
        '</tbody></table>' +
        '<p><strong>要改的地方</strong>（<span class="var">Delay1ms()</span> 里那两个循环上限，改一个就行）：</p>' +
        '<pre><code>' +
        'void Delay1ms(void)          /* 名字也可以改成 Delay1ms_' + String(ms).replace('.', '_') + ' 之类，或把注释里的时间改掉 */\n' +
        '{\n    unsigned char i, k;\n' +
        '    for (i = 0; i < ' + r.outer + '; i++)        /* ← 改这里：外层次数 */\n' +
        '        for (k = 0; k < ' + MODEL.inner + '; k++);   /* ← 或改这里：内层次数（每次 3 个机器周期） */\n' +
        '}' +
        '</code></pre>' +
        '<p class="hintline">计算模型：内层是 <code>INC</code> + <code>CJNE</code> = 3 个机器周期/次（Keil C51 v9.60 实测生成的代码），总周期 = 4 + 155 × 外层次数，已用 <code>for(i&lt;6) for(k&lt;50)</code> → 934 周期校准过。真实值请以编译后清单为准。</p>' +
        '<p class="hintline">注意：<strong>改这里只影响"显示"这条线</strong>——刷新率会变（亮度基本不变，因为占空比 = 1/位数 没变），计时（T0 中断）一点不受影响。这正是"计时与显示解耦"的实验验证点。</p>' +
        '<p class="hintline"><strong>真想调亮怎么办</strong>：亮度 ∝ 占空比 × 段脉冲电流。占空比 = 1/位数（改延时改不动它），所以只有两条路——① <strong>减小段限流电阻</strong>（把脉冲电流调大，注意平均电流别超数码管额定值，通常 5~10mA）；② <strong>减少扫描位数或改静态显示</strong>（占空比升到 1）。只把每位时间从 1ms 加到 2ms，效果是把刷新率从约 162Hz 降到约 81Hz，亮度几乎不变。</p>';
    }
    root.querySelector('#s-fosc').addEventListener('change', render);
    root.querySelector('#s-ms').addEventListener('input', render);
    root.querySelector('#s-digits').addEventListener('input', render);
    render();
  }

  function boot() {
    document.querySelectorAll('[data-calc51="timer"]').forEach(initTimer);
    document.querySelectorAll('[data-calc51="scan"]').forEach(initScanCalc);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
  window.HermesCalc51 = { calcTimer: calcTimer, calcScan: calcScan, MODEL: MODEL };
})();
