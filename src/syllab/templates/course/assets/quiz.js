// 课谱课节自测（v2 模板）：点选后即时反馈，不依赖外部库。
// 结构约定：
//   <div class="quiz">
//     <div class="q">
//       <div class="q-head"><span class="q-num">Q1</span><span class="q-text">题干</span></div>
//       <div class="opts">
//         <button type="button" class="opt" data-correct="true">选项</button>
//       </div>
//       <div class="feedback" hidden>
//         <p class="fb-ok">答对了：原因</p>
//         <p class="fb-no" hidden>答错了：错在哪</p>
//       </div>
//     </div>
//   </div>
(function () {
  function mark(group, picked) {
    var opts = group.querySelectorAll(".opt");
    var feedback = group.querySelector(".feedback");
    var right = picked.getAttribute("data-correct") === "true";
    var i;
    for (i = 0; i < opts.length; i++) {
      var opt = opts[i];
      var isRight = opt.getAttribute("data-correct") === "true";
      opt.classList.remove("correct", "wrong");
      opt.setAttribute("aria-pressed", opt === picked ? "true" : "false");
      if (isRight) {
        opt.classList.add("correct");
      }
    }
    if (!right) {
      picked.classList.add("wrong");
    }
    if (!feedback) {
      return;
    }
    feedback.hidden = false;
    feedback.setAttribute("data-state", right ? "ok" : "no");
    var ok = feedback.querySelector(".fb-ok");
    var no = feedback.querySelector(".fb-no");
    if (ok) {
      ok.hidden = !right;
    }
    if (no) {
      no.hidden = right;
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    var groups = document.querySelectorAll(".quiz .q");
    var g;
    for (g = 0; g < groups.length; g++) {
      (function (group) {
        var opts = group.querySelectorAll(".opt");
        var i;
        for (i = 0; i < opts.length; i++) {
          opts[i].addEventListener("click", function () {
            mark(group, this);
          });
        }
      })(groups[g]);
    }
  });
})();
