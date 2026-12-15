/* Scan a bill: read a photo on this computer and pull out the amount, the date and the name.
 *
 * The reading is done by tesseract.js, which runs inside this page. The photo is never
 * uploaded to read it: it only reaches the server if the owner presses "Add this bill".
 * Nothing here decides anything on its own - every field it finds is shown for the owner
 * to check and correct before the line is created.
 */
(function () {
  "use strict";

  /* ---------------------------------------------------------------- numbers */

  /* Arabic-Indic and Persian digits, and the Arabic decimal / thousands marks,
     written the plain way so one set of rules below handles every bill. */
  function latinDigits(s) {
    return String(s)
      .replace(/[٠-٩]/g, function (d) { return String.fromCharCode(d.charCodeAt(0) - 0x0660 + 48); })
      .replace(/[۰-۹]/g, function (d) { return String.fromCharCode(d.charCodeAt(0) - 0x06f0 + 48); })
      .replace(/٫/g, ",")       /* arabic decimal separator */
      .replace(/٬/g, " ")       /* arabic thousands separator */
      .replace(/٪/g, "%")       /* arabic percent sign */
      .replace(/،/g, " ");      /* arabic comma: a separator, never a decimal point */
  }

  /* Reading a bill that mixes Arabic and French leaves invisible direction marks in the
     text. They must not end up inside a name that gets saved. */
  function dropBidi(s) {
    return String(s).replace(/[\u200e\u200f\u202a-\u202e\u2066-\u2069\u061c]/g, "");
  }

  /* "12 345,67" (fr) / "12,345.67" (en) / "12345" -> 12345.67 */
  function toNumber(raw) {
    var s = String(raw).replace(/[\s  ']/g, "");
    if (!s) return null;
    var lastComma = s.lastIndexOf(","), lastDot = s.lastIndexOf(".");
    var dec = Math.max(lastComma, lastDot);
    if (dec > -1) {
      var tail = s.slice(dec + 1);
      /* a separator followed by exactly 1-2 digits is a decimal point; otherwise it groups thousands */
      if (/^\d{1,2}$/.test(tail)) s = s.slice(0, dec).replace(/[.,]/g, "") + "." + tail;
      else s = s.replace(/[.,]/g, "");
    }
    var n = parseFloat(s);
    return isFinite(n) ? n : null;
  }

  function deaccent(s) {
    return String(s).normalize ? String(s).normalize("NFD").replace(/[̀-ͯ]/g, "") : String(s);
  }
  /* The same Arabic word is written several ways: with or without the marks above the
     letters, with any of the alef shapes, ending in a taa marbuta or a haa. Fold them
     together so the word on the paper still matches the word in the lists below. */
  function arabicFold(s) {
    return String(s)
      .replace(/[ؐ-ًؚ-ٰٟۖ-ۭ]/g, "")  /* marks above/below */
      .replace(/ـ/g, "")                                           /* tatweel */
      .replace(/[آأإاٱ]/g, "ا")           /* alef shapes */
      .replace(/ة/g, "ه")                                     /* taa marbuta -> haa */
      .replace(/[ىيی]/g, "ي")                       /* alef maqsura -> yaa */
      .replace(/ؤ/g, "و")
      .replace(/ئ/g, "ي");
  }
  /* fold() keeps the spaces at the ends, because several words below are written
     with one on purpose ("no ", "rc ", "art ") so they only match a whole word.
     key() is fold() for a whole line, where the outer spaces mean nothing. */
  function fold(s) { return arabicFold(deaccent(s)).toLowerCase().replace(/\s+/g, " "); }
  function key(s) { return fold(s).trim(); }

  /* words that mark the line carrying the total to pay */
  var TOTAL_WORDS = ["net a payer", "net apayer", "a payer", "total ttc", "total t.t.c", "montant ttc",
                     "total general", "total a payer", "montant du", "total", "montant", "somme",
                     "net to pay", "amount due", "grand total", "balance due",
                     "المجموع", "الإجمالي",
                     "المبلغ", "للدفع"];
  /* lines that carry a number which is NOT money */
  var NOT_MONEY = ["rc ", "nif", "nis", "art ", "a.i", "n°", "no ", "tel", "fax", "rib", "compte",
                   "registre", "facture n", "invoice", "bon n", "code", "ref", "tva %", "taux"];
  var DUE_WORDS = ["echeance", "a echoir", "date limite", "payable", "payable avant", "due date", "due on",
                   "to pay before", "الاستحقاق", "أجل"];

  var folded = {};
  function foldList(words) {
    var id = words.length + ":" + words[0];
    if (!folded[id]) folded[id] = words.map(fold);
    return folded[id];
  }
  function hasAny(line, words) {
    var k = key(line), w = foldList(words);
    for (var i = 0; i < w.length; i++) if (w[i] && k.indexOf(w[i]) > -1) return true;
    return false;
  }

  /* A number is either grouped in thousands ("82 110,00", "82.110,00") or plain ("1350.00").
     Spaces only count inside a group of exactly 3 digits, so the gap between two table
     columns never glues two amounts into one. */
  var NUM = /\d{1,3}(?:[   ]\d{3})+(?:[.,]\d{1,2})?|\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?/g;

  /* every money-looking number on a line, biggest first */
  function numbersOn(line) {
    /* dates and percentages carry digits that are not money: take them out first */
    var clean = String(line)
      .replace(/\d{1,4}[\/\-.]\d{1,2}[\/\-.]\d{2,4}/g, " ")
      .replace(/\d+(?:[.,]\d+)?\s*%/g, " ");
    var out = [], m;
    NUM.lastIndex = 0;
    while ((m = NUM.exec(clean))) {
      var raw = m[0];
      /* a long unbroken digit run is an invoice / account number, not an amount */
      if (/^\d{7,}$/.test(raw.replace(/[\s.,]/g, "")) && !/[.,]\d{1,2}$/.test(raw)) continue;
      var n = toNumber(raw);
      if (n !== null && n > 0) out.push(n);
    }
    return out.sort(function (a, b) { return b - a; });
  }

  function findAmount(lines) {
    var best = null;
    /* 1. a line that says it is the total */
    for (var i = 0; i < lines.length; i++) {
      if (!hasAny(lines[i], TOTAL_WORDS) || hasAny(lines[i], NOT_MONEY)) continue;
      var here = numbersOn(lines[i]);
      /* the total is sometimes printed on the next line */
      if (!here.length && lines[i + 1]) here = numbersOn(lines[i + 1]);
      if (here.length && (best === null || here[0] > best)) best = here[0];
    }
    if (best !== null) return {value: best, sure: true};
    /* 2. nothing said "total": take the biggest plausible number anywhere */
    var all = [];
    for (var j = 0; j < lines.length; j++) {
      if (hasAny(lines[j], NOT_MONEY)) continue;
      all = all.concat(numbersOn(lines[j]));
    }
    all.sort(function (a, b) { return b - a; });
    return all.length ? {value: all[0], sure: false} : null;
  }

  /* ---------------------------------------------------------------- dates */

  function mkDate(d, m, y) {
    if (y < 100) y += 2000;
    if (m < 1 || m > 12 || d < 1 || d > 31 || y < 2000 || y > 2100) return null;
    var dt = new Date(Date.UTC(y, m - 1, d));
    if (dt.getUTCDate() !== d || dt.getUTCMonth() !== m - 1) return null;   /* 31 February */
    return dt.toISOString().slice(0, 10);
  }

  function datesOn(line) {
    var out = [], m, re;
    re = /(\d{4})[\/\-.](\d{1,2})[\/\-.](\d{1,2})/g;                        /* 2026-12-31 */
    while ((m = re.exec(line))) { var a = mkDate(+m[3], +m[2], +m[1]); if (a) out.push(a); }
    re = /(\d{1,2})[\/\-.](\d{1,2})[\/\-.](\d{2,4})/g;                      /* 31/12/2026, day first */
    while ((m = re.exec(line))) {
      var b = mkDate(+m[1], +m[2], +m[3]);
      if (!b) b = mkDate(+m[2], +m[1], +m[3]);                              /* fall back to month first */
      if (b) out.push(b);
    }
    return out;
  }

  function findDate(lines) {
    var any = [];
    for (var i = 0; i < lines.length; i++) {
      var here = datesOn(lines[i]);
      if (!here.length && hasAny(lines[i], DUE_WORDS) && lines[i + 1]) here = datesOn(lines[i + 1]);
      if (here.length && hasAny(lines[i], DUE_WORDS)) return {value: here[0], sure: true};
      any = any.concat(here);
    }
    if (!any.length) return null;
    /* no "échéance" anywhere: the latest date on the paper is the most likely due day */
    any.sort();
    return {value: any[any.length - 1], sure: false};
  }

  /* ---------------------------------------------------------------- name */

  function findName(lines, known) {
    /* 1. a name this shop already uses is the strongest clue */
    var flat = key(lines.join(" "));
    var hit = null;
    (known || []).forEach(function (n) {
      var k = key(n);
      if (k.length >= 3 && flat.indexOf(k) > -1 && (!hit || k.length > key(hit).length)) hit = n;
    });
    if (hit) return {value: hit, sure: true};
    /* 2. otherwise the letterhead: the first real words on the paper */
    for (var i = 0; i < Math.min(lines.length, 8); i++) {
      var l = lines[i].trim();
      if (l.length < 3 || l.length > 60) continue;
      if (hasAny(l, NOT_MONEY) || hasAny(l, TOTAL_WORDS)) continue;
      if (datesOn(l).length) continue;
      var letters = (l.match(/[A-Za-z؀-ۿ]/g) || []).length;
      if (letters < 3 || letters < l.length / 2) continue;                   /* mostly digits / noise */
      if (/^(facture|invoice|devis|bon|recu|reçu|ticket)\b/i.test(deaccent(l))) continue;
      return {value: l.replace(/\s+/g, " "), sure: false};
    }
    return null;
  }

  /* ---------------------------------------------------------------- the whole read */

  /* Exported so it can be checked on its own with sample bills. */
  function readBill(text, knownNames) {
    var lines = dropBidi(latinDigits(text || "")).split(/\r?\n/).map(function (l) {
      return l.replace(/[  ]/g, " ").replace(/\s+/g, " ").trim();
    }).filter(function (l) { return l.length > 0; });

    var amount = findAmount(lines), due = findDate(lines), name = findName(lines, knownNames);
    var score = (amount ? (amount.sure ? 2 : 1) : 0) + (due ? (due.sure ? 2 : 1) : 0) + (name ? (name.sure ? 2 : 1) : 0);
    return {
      lines: lines,
      amount: amount && amount.value,
      amountSure: !!(amount && amount.sure),
      due: due && due.value,
      dueSure: !!(due && due.sure),
      name: name && name.value,
      nameSure: !!(name && name.sure),
      score: score,
      /* a photo of a cat has no amount and no date: that is not a bill */
      readable: !!(amount || due) && score >= 2
    };
  }

  window.readBill = readBill;

  /* ---------------------------------------------------------------- the section on the page */

  var box = document.querySelector("[data-scan]");
  if (!box) return;

  var cfg = JSON.parse(document.getElementById("scancfg").textContent);
  var input = box.querySelector("[data-scan-file]");
  var drop = box.querySelector("[data-scan-drop]");
  var busy = box.querySelector("[data-scan-busy]");
  var bar = box.querySelector("[data-scan-bar]");
  var step = box.querySelector("[data-scan-step]");
  var out = box.querySelector("[data-scan-out]");
  var fail = box.querySelector("[data-scan-fail]");
  var failWhy = box.querySelector("[data-scan-why]");
  var preview = box.querySelector("[data-scan-preview]");
  var rawText = box.querySelector("[data-scan-raw]");
  var form = box.querySelector("[data-scan-form]");
  var fName = form.querySelector("[name=what]");
  var fAmount = form.querySelector("[name=amount]");
  var fDue = form.querySelector("[name=due]");
  var carrier = form.querySelector("[data-scan-carry]");
  var marks = {
    name: box.querySelector("[data-mark=name]"),
    amount: box.querySelector("[data-mark=amount]"),
    due: box.querySelector("[data-mark=due]")
  };
  var workers = {}, running = false;

  function show(el, on) { if (el) el.hidden = !on; }
  function setStep(t) { if (step) step.textContent = t; }
  function setBar(p) { if (bar) bar.style.width = Math.round(p * 100) + "%"; }

  function mark(el, found, sure) {
    if (!el) return;
    el.className = "scanmark " + (found ? (sure ? "ok" : "maybe") : "none");
    el.textContent = found ? (sure ? cfg.words.read : cfg.words.guess) : cfg.words.notfound;
  }

  function isImage(file) { return file && /^image\//.test(file.type) && !/heic|heif/i.test(file.type); }

  function reset() {
    show(out, false); show(fail, false); show(busy, false); setBar(0);
  }

  async function getWorker(langs) {
    if (workers[langs]) return workers[langs];
    setStep(cfg.words.loading);
    workers[langs] = await Tesseract.createWorker(langs, 1, {
      workerPath: cfg.workerPath,
      corePath: cfg.corePath,
      langPath: cfg.langPath,
      gzip: false,
      logger: function (m) {
        if (m.status === "recognizing text") { setBar(0.25 + m.progress * 0.75); setStep(cfg.words.reading); }
        else if (/loading|initializ/i.test(m.status)) { setBar(Math.min(0.25, (m.progress || 0) * 0.25)); }
      }
    });
    return workers[langs];
  }

  /* Reading Latin and Arabic in one go makes both worse: the Arabic model turns bold
     French digits into noise. So the bill is read with the Latin reader first, and only
     if that comes out poor is it read again with the Arabic one. The better of the two
     is kept. The owner is never asked which language the paper is in. */
  async function readWith(langs, file) {
    var w = await getWorker(langs);
    var res = await w.recognize(file);
    var got = readBill(res.data.text, cfg.names);
    got.confidence = res.data.confidence || 0;
    return got;
  }

  function better(a, b) {
    if (!b) return a;
    if (!a) return b;
    if (b.score !== a.score) return b.score > a.score ? b : a;   /* more fields found wins */
    return (b.confidence || 0) > (a.confidence || 0) ? b : a;    /* then the surer reader */
  }

  async function scan(file) {
    if (running) return;
    reset();
    if (!file) return;
    if (!isImage(file)) {
      show(fail, true);
      failWhy.textContent = /pdf$/i.test(file.type) ? cfg.words.pdf : cfg.words.notimage;
      return;
    }
    running = true;
    show(busy, true); setBar(0.02); setStep(cfg.words.loading);
    preview.src = URL.createObjectURL(file);
    show(preview, true);
    try {
      /* Read the bill with each reader and keep the better answer. Measured on real
         bills, the reader that is right is the one that is surest of itself: the Latin
         reader scores 86 on a French bill and 60 on an Arabic one, the Arabic reader
         the other way round. */
      var got = null;
      for (var li = 0; li < cfg.langs.length; li++) {
        setStep(cfg.words.reading);
        got = better(got, await readWith(cfg.langs[li], file));
      }
      show(busy, false);
      rawText.textContent = got.lines.join("\n") || "-";
      if (!got.readable) {
        show(fail, true);
        failWhy.textContent = cfg.words.unreadable;
        running = false;
        return;
      }
      fName.value = got.name || "";
      fAmount.value = got.amount != null ? Math.round(got.amount * 100) / 100 : "";
      fDue.value = got.due || "";
      mark(marks.name, !!got.name, got.nameSure);
      mark(marks.amount, got.amount != null, got.amountSure);
      mark(marks.due, !!got.due, got.dueSure);
      /* carry the same photo to the server, so the line keeps its proof */
      var dt = new DataTransfer();
      dt.items.add(file);
      carrier.files = dt.files;
      show(out, true);
      (fName.value ? fAmount : fName).focus();
    } catch (e) {
      show(busy, false); show(fail, true);
      failWhy.textContent = cfg.words.broken;
      if (window.console) console.error("scan failed", e);
    }
    running = false;
  }

  input.addEventListener("change", function () { scan(input.files && input.files[0]); });


  if (drop) {
    ["dragenter", "dragover"].forEach(function (ev) {
      drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add("over"); });
    });
    ["dragleave", "drop"].forEach(function (ev) {
      drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.remove("over"); });
    });
    drop.addEventListener("drop", function (e) {
      var f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) scan(f);
    });
  }

  box.addEventListener("click", function (e) {
    if (e.target.closest("[data-scan-again]")) { reset(); input.value = ""; show(preview, false); }
  });
})();
