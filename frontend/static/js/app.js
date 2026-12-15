/* Cash Assistant: no library, works offline */
(function () {
  "use strict";
  var CA = window.CA || { label: "DA", fmt: "comma", L: {} };
  var L = CA.L || {};

  function money(n) {
    if (n === null || n === undefined || isNaN(n)) return "-";
    var s = Math.abs(Math.round(n)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, CA.fmt === "space" ? " " : CA.fmt === "dot" ? "." : ",");
    return (n < 0 ? "-" : "") + s + " " + CA.label;
  }
  function k(n) { return Math.abs(n) >= 1e6 ? (n / 1e6).toFixed(1) + "M" : Math.round(n / 1000) + "k"; }
  var MN = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  function short(iso) { var p = iso.split("-"); return (+p[2]) + " " + (CA.months ? CA.months[+p[1] - 1] : MN[+p[1] - 1]); }
  var NS = "http://www.w3.org/2000/svg";
  function el(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    for (var a in attrs) e.setAttribute(a, attrs[a]);
    if (parent) parent.appendChild(e);
    return e;
  }

  /* ---------------- forecast chart ---------------- */
  function draw(box) {
    var d = JSON.parse(document.getElementById(box.getAttribute("data-src")).textContent);
    if (box._alt) d.alt = box._alt;
    var n = d.dates.length;
    var W = Math.max(320, box.clientWidth), H = W < 560 ? 260 : 330;
    var l = W < 560 ? 44 : 62, r = 14, t = 14, b = 40;
    var all = [].concat(d.bad, d.good, d.expected);
    if (d.cushion !== null && d.cushion !== undefined) all.push(d.cushion);
    if (d.cash !== null && d.cash !== undefined) all.push(d.cash);
    if (d.alt) all = all.concat(d.alt);
    if (d.real) all = all.concat(d.real.filter(function (x) { return x !== null; }));
    var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all), pad = (hi - lo) * 0.08 || 1000;
    lo -= pad; hi += pad;
    var X = function (j) { return l + (j + 1) / n * (W - l - r); };
    var Y = function (v) { return t + (hi - v) / (hi - lo) * (H - t - b); };
    var rtl = document.documentElement.dir === "rtl";
    box.innerHTML = "";
    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, role: "img" }, box);
    if (rtl) svg.style.direction = "ltr";
    for (var i = 0; i <= 4; i++) {
      var v = lo + (hi - lo) * i / 4;
      el("line", { x1: l, x2: W - r, y1: Y(v), y2: Y(v), stroke: "#393E41", "stroke-opacity": .08 }, svg);
      var tx = el("text", { x: l - 8, y: Y(v) + 4, "text-anchor": "end", "font-size": 11.5, fill: "#737B7D" }, svg);
      tx.textContent = k(v);
    }
    var step = n > 10 ? 7 : 1;
    for (var j = 0; j < n; j += step) {
      var tt = el("text", { x: X(j), y: H - 22, "text-anchor": "middle", "font-size": 11.5, fill: "#737B7D" }, svg);
      tt.textContent = short(d.dates[j]);
    }
    var x0 = d.cash !== null && d.cash !== undefined ? X(-1) + "," + Y(d.cash) + " " : "";
    var pts = function (a) { return a.map(function (v, j) { return v === null ? null : X(j) + "," + Y(v); }).filter(Boolean).join(" "); };
    // likely range
    var band = x0 + pts(d.good) + " " + d.bad.map(function (v, j) { return X(j) + "," + Y(v); }).reverse().join(" ");
    el("polygon", { points: band, fill: "rgba(21,127,31,.14)" }, svg);
    if (lo < 0 && hi > 0) el("line", { x1: l, x2: W - r, y1: Y(0), y2: Y(0), stroke: "#393E41", "stroke-opacity": .45 }, svg);
    if (d.cushion !== null && d.cushion !== undefined)
      el("line", { x1: l, x2: W - r, y1: Y(d.cushion), y2: Y(d.cushion), stroke: "#D00000", "stroke-width": 2, "stroke-dasharray": "7 5" }, svg);
    if (d.alt) el("polyline", { points: x0 + pts(d.alt), fill: "none", stroke: "#A66B18", "stroke-width": 3, "stroke-dasharray": "2 5", "stroke-linecap": "round" }, svg);
    el("polyline", { points: x0 + pts(d.expected), fill: "none", stroke: "#157F1F", "stroke-width": 3, "stroke-linejoin": "round" }, svg);
    if (d.real) el("polyline", { points: x0 + pts(d.real), fill: "none", stroke: "#2563eb", "stroke-width": 3, "stroke-linejoin": "round" }, svg);
    (d.events || []).forEach(function (e) {
      var c = el("circle", { cx: X(e.day), cy: H - b + 6, r: 5, fill: e.amount < 0 ? "#D00000" : "#00AF54" }, svg);
      var ti = el("title", {}, c); ti.textContent = e.what + " " + money(e.amount);
    });
    if (d.low !== null && d.low !== undefined) el("circle", { cx: X(d.low), cy: Y(d.expected[d.low]), r: 6.5, fill: "#D00000", stroke: "#fff", "stroke-width": 2 }, svg);
    // day-7 divider: where the 7-day view of the same run stops
    if (d.mark !== null && d.mark !== undefined && d.mark < n - 1) {
      el("line", { x1: X(d.mark), x2: X(d.mark), y1: t, y2: H - b, stroke: "#157F1F", "stroke-opacity": .45, "stroke-width": 1.5, "stroke-dasharray": "4 4" }, svg);
      var ml = el("text", { x: X(d.mark), y: t + 11, "text-anchor": "middle", "font-size": 11, fill: "#157F1F", "fill-opacity": .8 }, svg);
      ml.textContent = L.day7 || "Day 7";
    }
    // hover
    var guide = el("line", { y1: t, y2: H - b, stroke: "#393E41", "stroke-opacity": 0, "stroke-width": 1 }, svg);
    var tip = document.createElement("div"); tip.className = "ctip"; box.appendChild(tip);
    svg.addEventListener("mousemove", function (ev) {
      var rect = svg.getBoundingClientRect(), x = (ev.clientX - rect.left) * W / rect.width;
      var jj = Math.max(0, Math.min(n - 1, Math.round((x - l) / (W - l - r) * n - 1)));
      guide.setAttribute("x1", X(jj)); guide.setAttribute("x2", X(jj)); guide.setAttribute("stroke-opacity", .25);
      var h = "<b>" + short(d.dates[jj]) + "</b><br>" + (L.expected || "Expected") + ": " + money(d.expected[jj]) +
        "<br>" + (L.range || "Likely range") + ": " + money(d.bad[jj]) + " - " + money(d.good[jj]);
      if (d.alt) h += "<br>" + (L.alt || "What if") + ": " + money(d.alt[jj]);
      if (d.real && d.real[jj] !== null && d.real[jj] !== undefined) h += "<br>" + (L.real || "Really happened") + ": " + money(d.real[jj]);
      tip.innerHTML = h; tip.style.display = "block";
      tip.style.left = (X(jj) / W * rect.width) + "px"; tip.style.top = (Y(d.expected[jj]) / H * rect.height) + "px";
    });
    svg.addEventListener("mouseleave", function () { tip.style.display = "none"; guide.setAttribute("stroke-opacity", 0); });
  }

  /* ---------------- month plan chart (bars) ---------------- */
  function drawPlan(box) {
    var d = JSON.parse(document.getElementById(box.getAttribute("data-src")).textContent);
    var n = d.end.length, W = Math.max(320, box.clientWidth), H = 280, l = 62, r = 12, t = 14, b = 44;
    var all = d.end.concat(d.low.filter(function (x) { return x !== null; }), d.high.filter(function (x) { return x !== null; }), [0, d.cushion]);
    if (d.alt) all = all.concat(d.alt);
    var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all), pad = (hi - lo) * .08 || 1000; lo -= pad; hi += pad;
    var bw = (W - l - r) / n, Y = function (v) { return t + (hi - v) / (hi - lo) * (H - t - b); };
    box.innerHTML = "";
    var svg = el("svg", { viewBox: "0 0 " + W + " " + H }, box); svg.style.direction = "ltr";
    for (var i = 0; i <= 4; i++) {
      var v = lo + (hi - lo) * i / 4;
      el("line", { x1: l, x2: W - r, y1: Y(v), y2: Y(v), stroke: "#393E41", "stroke-opacity": .08 }, svg);
      el("text", { x: l - 8, y: Y(v) + 4, "text-anchor": "end", "font-size": 11.5, fill: "#737B7D" }, svg).textContent = k(v);
    }
    el("line", { x1: l, x2: W - r, y1: Y(0), y2: Y(0), stroke: "#393E41", "stroke-opacity": .4 }, svg);
    el("line", { x1: l, x2: W - r, y1: Y(d.cushion), y2: Y(d.cushion), stroke: "#D00000", "stroke-width": 2, "stroke-dasharray": "7 5" }, svg);
    d.end.forEach(function (v, j) {
      var x = l + j * bw + bw * .18, w = bw * (d.alt ? .32 : .64);
      el("rect", { x: x, y: Math.min(Y(v), Y(0)), width: w, height: Math.abs(Y(v) - Y(0)), rx: 3, fill: v < d.cushion ? "#D00000" : "#157F1F" }, svg)
        .appendChild(document.createElementNS(NS, "title")).textContent = d.months[j] + ": " + money(v);
      if (d.alt) el("rect", { x: x + w + 2, y: Math.min(Y(d.alt[j]), Y(0)), width: w, height: Math.abs(Y(d.alt[j]) - Y(0)), rx: 3, fill: "#A66B18" }, svg)
        .appendChild(document.createElementNS(NS, "title")).textContent = d.months[j] + ": " + money(d.alt[j]);
      if (d.low[j] !== null) el("line", { x1: l + j * bw + bw / 2, x2: l + j * bw + bw / 2, y1: Y(d.low[j]), y2: Y(d.high[j]), stroke: "#393E41", "stroke-opacity": .5, "stroke-width": 1.5 }, svg);
      var tx = el("text", { x: l + j * bw + bw / 2, y: H - 24, "text-anchor": "middle", "font-size": 10.5, fill: "#737B7D" }, svg);
      tx.textContent = d.months[j].split(" ")[0].slice(0, 5);
    });
  }

  function drawAll() {
    document.querySelectorAll("[data-chart]").forEach(draw);
    document.querySelectorAll("[data-plan]").forEach(drawPlan);
  }
  window.CAdraw = drawAll;
  var rt; window.addEventListener("resize", function () { clearTimeout(rt); rt = setTimeout(drawAll, 120); });
  document.addEventListener("DOMContentLoaded", drawAll);

  /* ---------------- "?" help ---------------- */
  var tipEl = null;
  function showTip(btn) {
    hideTip();
    tipEl = document.createElement("div"); tipEl.className = "tip"; tipEl.textContent = btn.getAttribute("data-tip");
    document.body.appendChild(tipEl);
    var r = btn.getBoundingClientRect(), tw = tipEl.offsetWidth;
    tipEl.style.left = Math.max(8, Math.min(window.innerWidth - tw - 8, r.left + r.width / 2 - tw / 2)) + "px";
    tipEl.style.top = (r.bottom + 8) + "px";
  }
  function hideTip() { if (tipEl) { tipEl.remove(); tipEl = null; } }
  document.addEventListener("mouseover", function (e) { var b = e.target.closest && e.target.closest(".q"); if (b) showTip(b); });
  document.addEventListener("mouseout", function (e) { if (e.target.closest && e.target.closest(".q")) hideTip(); });
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest(".q");
    if (b) { e.preventDefault(); tipEl ? hideTip() : showTip(b); } else hideTip();
  });

  /* ---------------- late-payment test: live update without reload ---------------- */
  document.addEventListener("DOMContentLoaded", function () {
    var f = document.getElementById("lateform");
    if (!f) return;
    var out = document.getElementById("lateout"), days = f.querySelector("[name=days]"), lab = document.getElementById("dayslab"), box = document.querySelector("[data-chart]");
    var timer;
    function go() {
      var row = f.querySelector("[name=row]").value;
      lab.textContent = days.value;
      if (!row) return;
      var q = new URLSearchParams(new FormData(f));
      if (!f.querySelector("[name=never]").checked) q.delete("never");
      /* the page uses the same JSON API as a Next.js front end would: GET /api/shops/<id>/extras/late-payment */
      fetch(f.getAttribute("data-api") + "?" + q.toString(), { credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (j) {
        if (!j.ok) return;  /* error answers are {"error": "..."} */
        out.style.display = "block";
        out.querySelector("[data-s]").textContent = j.sentence;
        out.querySelector("[data-p]").textContent = j.past;
        out.querySelector("[data-before]").textContent = j.lowest_before;
        out.querySelector("[data-after]").textContent = j.lowest_after;
        out.querySelector("[data-du-before]").textContent = j.compare.days_under_before;
        out.querySelector("[data-du-after]").textContent = j.compare.days_under_after;
        var st = out.querySelector("[data-status]"); st.textContent = j.status; st.className = "pill " + j.status_key;
        box._alt = j.alt; draw(box);
        history.replaceState(null, "", f.action + "?" + new URLSearchParams(new FormData(f)).toString());
      });
    }
    f.addEventListener("input", function () { clearTimeout(timer); lab.textContent = days.value; timer = setTimeout(go, 120); });
    f.addEventListener("change", go);
    f.addEventListener("submit", function (e) { e.preventDefault(); go(); });
  });

  /* ---------------- test lab: date slider ---------------- */
  document.addEventListener("DOMContentLoaded", function () {
    var s = document.getElementById("labslider");
    if (!s) return;
    var dates = JSON.parse(document.getElementById("labdates").textContent), hid = document.getElementById("labt"), lab = document.getElementById("labshow");
    s.addEventListener("input", function () { hid.value = dates[+s.value]; lab.textContent = dates[+s.value]; });
  });

  /* ---- topbar: scroll shadow ---- */
  document.addEventListener("DOMContentLoaded", function() {
    var top = document.querySelector(".top");
    if (!top) return;
    function sync() { top.classList.toggle("top--scrolled", window.scrollY > 8); }
    window.addEventListener("scroll", sync, {passive: true});
    sync();
  });

  /* ---- KPI / aCard count-up ---- */
  document.addEventListener("DOMContentLoaded", function() {
    if (window.matchMedia("(prefers-reduced-motion:reduce)").matches) return;
    document.querySelectorAll(".kpi b, .acard b").forEach(function(b) {
      var orig = b.textContent.trim();
      var neg = orig.startsWith("-") || orig.startsWith("−");
      /* only count up elements that contain a 3+ digit money-like number */
      var digits = orig.replace(/[^\d]/g, "");
      if (!digits || digits.length < 3) return;
      var abs = parseInt(digits, 10);
      if (isNaN(abs) || abs < 100) return;
      var t0 = null;
      var dur = Math.max(500, Math.min(900, 300 + abs / 1000));
      b.textContent = money(0);
      requestAnimationFrame(function tick(now) {
        if (!t0) t0 = now;
        var p = Math.min(1, (now - t0) / dur);
        var eased = 1 - Math.pow(1 - p, 3);
        b.textContent = money((neg ? -1 : 1) * Math.round(eased * abs));
        if (p < 1) requestAnimationFrame(tick); else b.textContent = orig;
      });
    });
  });

  /* jury page: same sales on every past day */
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-fill-past]");
    if (b) document.querySelectorAll(".past input").forEach(function (i) { i.value = document.getElementById("fillpast").value; });
  });

  /* bills: show / hide the edit row of one line */
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-edit]");
    if (!b) return;
    var row = document.getElementById(b.getAttribute("data-edit"));
    if (!row) return;
    var opening = row.hidden;
    /* only one line open at a time */
    document.querySelectorAll(".editrow").forEach(function (r) { r.hidden = true; });
    row.hidden = !opening;
    if (opening) {
      var first = row.querySelector("input[name=what]");
      if (first) { first.focus(); first.select(); }
    }
  });

  /* bills: name the file the owner picked, so they see it was taken */
  document.addEventListener("change", function (e) {
    if (!e.target.matches || !e.target.matches(".scanrow input[type=file]")) return;
    var row = e.target.closest(".scanrow");
    var out = row.querySelector(".filename") || Object.assign(document.createElement("small"), {className: "filename"});
    var f = e.target.files && e.target.files[0];
    out.textContent = f ? f.name : "";
    if (!out.parentNode) row.appendChild(out);
  });

  /* auto-submit */
  document.addEventListener("change", function (e) { if (e.target.matches && e.target.matches("[data-autosubmit]")) e.target.form.submit(); });
})();
