"""Every sentence about money shown by the app: short fixed templates, filled with numbers from the model.
No AI writes a number or a sentence. Three languages: en, fr, ar (Algerian month names)."""
from datetime import date

LANGS = ("en", "fr", "ar")

DAYS = {
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "fr": ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."],
    "ar": ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"],
}
DAYS_FULL = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
    "ar": DAYS["ar"],
}
MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "fr": ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
    "ar": ["جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"],
}
MONTHS_FULL = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
           "novembre", "décembre"],
    "ar": MONTHS["ar"],
}


def money(x, label="DA", fmt="comma"):
    """75,000 DA. Numbers stay in Latin digits in every language."""
    if x is None:
        return "-"
    n = int(round(float(x)))
    s = f"{abs(n):,}"
    if fmt == "space":
        s = s.replace(",", " ")
    elif fmt == "dot":
        s = s.replace(",", ".")
    # \u2066...\u2069 keeps "-41,700 DA" in this order inside Arabic (right-to-left) sentences
    return "\u2066" + ("-" if n < 0 else "") + s + (" " + label if label else "") + "\u2069"


def _d(iso):
    return iso if isinstance(iso, date) else date.fromisoformat(str(iso)[:10])


def day(iso, lang="en"):
    """Fri 1 Jan / ven. 1 janv. / الجمعة 1 جانفي"""
    if not iso:
        return "-"
    d = _d(iso)
    return f"{DAYS[lang][d.weekday()]} {d.day} {MONTHS[lang][d.month - 1]}"


def month(key, lang="en"):
    y, m = map(int, str(key).split("-")[:2])
    return f"{MONTHS_FULL[lang][m - 1]} {y}"




CAT = {
    "rent": {"en": "Rent", "fr": "Loyer", "ar": "الكراء"},
    "electricity": {"en": "Electricity and gas", "fr": "Électricité et gaz", "ar": "الكهرباء والغاز"},
    "water": {"en": "Water", "fr": "Eau", "ar": "الماء"},
    "phone": {"en": "Phone and internet", "fr": "Téléphone et internet", "ar": "الهاتف والانترنت"},
    "salaries": {"en": "Salaries", "fr": "Salaires", "ar": "الأجور"},
    "taxes": {"en": "Taxes and social", "fr": "Impôts et charges sociales", "ar": "الضرائب والضمان الاجتماعي"},
    "suppliers": {"en": "Suppliers", "fr": "Fournisseurs", "ar": "الممونين"},
    "sales": {"en": "Sales", "fr": "Ventes", "ar": "المبيعات"},
    "small_spending": {"en": "Small spending", "fr": "Petites dépenses", "ar": "المصاريف الصغيرة"},
    "customers": {"en": "Customers", "fr": "Clients", "ar": "الزبائن"},
    "other": {"en": "Other", "fr": "Autre", "ar": "أخرى"},
}


def cat(c, lang="en"):
    return CAT.get(c or "other", CAT["other"])[lang]


INTERVAL = {
    "week": {"en": "every week", "fr": "chaque semaine", "ar": "كل أسبوع"},
    "2weeks": {"en": "every 2 weeks", "fr": "toutes les 2 semaines", "ar": "كل أسبوعين"},
    "month": {"en": "every month", "fr": "chaque mois", "ar": "كل شهر"},
    "3months": {"en": "every 3 months", "fr": "tous les 3 mois", "ar": "كل 3 أشهر"},
    "6months": {"en": "every 6 months", "fr": "tous les 6 mois", "ar": "كل 6 أشهر"},
    "year": {"en": "every year", "fr": "chaque année", "ar": "كل سنة"},
    "days": {"en": "every {n} days", "fr": "tous les {n} jours", "ar": "كل {n} يوم"},
}


T = {
    # ---- main answer (forecast page)
    "status_danger": {"en": "Danger", "fr": "Danger", "ar": "خطر"},
    "status_careful": {"en": "Careful", "fr": "Attention", "ar": "انتبه"},
    "status_safe": {"en": "Safe", "fr": "Tout va bien", "ar": "آمن"},
    "main_danger": {
        "en": "{day}: cash may drop to {low}, {missing} under your cushion.",
        "fr": "{day} : la caisse peut tomber à {low}, {missing} sous votre réserve.",
        "ar": "{day}: قد تنزل السيولة إلى {low}، أي {missing} تحت الاحتياط.",
    },
    "reason_bill": {"en": "Cause: {what}, {amount} on {day}.", "fr": "Cause : {what}, {amount} le {day}.", "ar": "السبب: {what}، {amount} يوم {day}."},
    "reason_daily": {"en": "Cause: bills are bigger than sales.", "fr": "Cause : les factures dépassent les ventes.", "ar": "السبب: الفواتير أكبر من المبيعات."},
    "main_careful": {
        "en": "Expected above your cushion. If payments come late: {bad} on {day}.",
        "fr": "Prévue au-dessus de la réserve. Si des paiements tardent : {bad} le {day}.",
        "ar": "متوقعة فوق الاحتياط. إذا تأخرت الدفعات: {bad} يوم {day}.",
    },
    "main_safe": {
        "en": "Above your cushion for {h} days. Lowest: {low} on {day}.",
        "fr": "Au-dessus de la réserve pendant {h} jours. Point bas : {low} le {day}.",
        "ar": "فوق الاحتياط لمدة {h} يوما. الأدنى: {low} يوم {day}.",
    },
    "action_help": {
        "en": "{what} owes you {amount}. Paid before {day}, your lowest becomes {new}.",
        "fr": "{what} vous doit {amount}. Payé avant le {day}, votre point bas devient {new}.",
        "ar": "{what} عليه لك {amount}. إذا دفع قبل {day} يصبح الأدنى {new}.",
    },
    "action_cut": {
        "en": "Keep {missing} aside before {day}, or move a bill.",
        "fr": "Gardez {missing} de côté avant le {day}, ou décalez une facture.",
        "ar": "احتفظ بـ {missing} قبل {day}، أو أجّل فاتورة.",
    },
    "action_safe": {
        "en": "You can spend up to {safe} and stay above your cushion.",
        "fr": "Vous pouvez dépenser jusqu'à {safe} sans passer sous la réserve.",
        "ar": "يمكنك صرف حتى {safe} مع البقاء فوق الاحتياط.",
    },

    # ---- usual delays (bills table)
    "usual_on_time": {"en": "on time", "fr": "à l'heure", "ar": "في الوقت"},
    "usual_late": {"en": "{n} days late", "fr": "{n} j de retard", "ar": "متأخر {n} أيام"},
    "usual_never": {"en": "often never pays", "fr": "souvent impayé", "ar": "غالبا لا يدفع"},
    "like_others": {"en": "like others: {x}", "fr": "comme les autres : {x}", "ar": "مثل الآخرين: {x}"},
    "no_history": {"en": "no history: on time", "fr": "pas d'historique : à l'heure", "ar": "بدون سوابق: في الوقت"},
    "may_never": {"en": "may never pay (45+ days late)", "fr": "risque d'impayé (45 j+)", "ar": "قد لا يدفع (أكثر من 45 يوما)"},

    # ---- extras: late payment test
    "whatif_on": {
        "en": "Paid {day}: lowest {low} ({lowday}), was {before}. Days under cushion: {after_n} (was {before_n}).",
        "fr": "Payé le {day} : point bas {low} ({lowday}), avant {before}. Jours sous la réserve : {after_n} (avant {before_n}).",
        "ar": "إذا دفع {day}: الأدنى {low} ({lowday})، كان {before}. أيام تحت الاحتياط: {after_n} (كانت {before_n}).",
    },
    "whatif_never": {
        "en": "Never paid: lowest {low} ({lowday}), was {before}. Days under cushion: {after_n} (was {before_n}).",
        "fr": "Jamais payé : point bas {low} ({lowday}), avant {before}. Jours sous la réserve : {after_n} (avant {before_n}).",
        "ar": "إذا لم يدفع: الأدنى {low} ({lowday})، كان {before}. أيام تحت الاحتياط: {after_n} (كانت {before_n}).",
    },
    "whatif_past": {"en": "Past delays: {d} days.", "fr": "Retards passés : {d} jours.", "ar": "التأخيرات السابقة: {d} أيام."},

    # ---- extras: who to chase / who to ask
    "chase": {
        "en": "Collect {amount} from {what} by {day}: lowest {l0} → {l1}.",
        "fr": "Encaisser {amount} de {what} avant le {day} : point bas {l0} → {l1}.",
        "ar": "حصّل {amount} من {what} قبل {day}: الأدنى {l0} ← {l1}.",
    },
    "chase_late": {"en": "Usually pays {n} days late.", "fr": "Paie en général {n} jours en retard.", "ar": "يدفع عادة متأخرا {n} أيام."},
    "ask": {
        "en": "Ask {what} to wait until {new} (not {old}): lowest {l0} → {l1}.",
        "fr": "Demander à {what} d'attendre le {new} (au lieu du {old}) : point bas {l0} → {l1}.",
        "ar": "اطلب من {what} الانتظار حتى {new} (بدل {old}): الأدنى {l0} ← {l1}.",
    },

    # ---- extras: safe to spend
    "safe_yes": {
        "en": "Safe to spend: {safe}. Even in a bad case you stay above {cushion}.",
        "fr": "Dépense possible : {safe}. Même dans le mauvais cas vous restez au-dessus de {cushion}.",
        "ar": "يمكن صرف: {safe}. حتى في الحالة السيئة تبقى فوق {cushion}.",
    },
    "safe_no": {
        "en": "Nothing extra to spend. Keep it for {day} (lowest {low}).",
        "fr": "Rien en plus à dépenser. Gardez-le pour le {day} (point bas {low}).",
        "ar": "لا يوجد مال زائد. احتفظ به ليوم {day} (الأدنى {low}).",
    },
    "purchase": {
        "en": "Spend {amount} on {day}: lowest {l1} (was {l0}), {d1} days under cushion (was {d0}). {status}.",
        "fr": "Dépenser {amount} le {day} : point bas {l1} (avant {l0}), {d1} jours sous la réserve (avant {d0}). {status}.",
        "ar": "صرف {amount} يوم {day}: الأدنى {l1} (كان {l0})، {d1} أيام تحت الاحتياط (كانت {d0}). {status}.",
    },

    # ---- extras: long term
    "kept_line": {
        "en": "{month}: kept {kept} of {money_in} ({pct}%).",
        "fr": "{month} : gardé {kept} sur {money_in} ({pct} %).",
        "ar": "{month}: بقي {kept} من {money_in} ({pct}%).",
    },
    "growth_line": {"en": "{cat}: {x} → {y} ({change}%).", "fr": "{cat} : {x} → {y} ({change} %).", "ar": "{cat}: {x} ← {y} ({change}%)."},
    "R1": {
        "en": "{month}: kept {pct}% (was {pct_prev}%). Biggest rise: {cat} (+{x}).",
        "fr": "{month} : gardé {pct} % (avant {pct_prev} %). Plus forte hausse : {cat} (+{x}).",
        "ar": "{month}: بقي {pct}% (كان {pct_prev}%). أكبر زيادة: {cat} (+{x}).",
    },
    "R1b": {"en": "{month}: kept {pct}% (was {pct_prev}%).", "fr": "{month} : gardé {pct} % (avant {pct_prev} %).", "ar": "{month}: بقي {pct}% (كان {pct_prev}%)."},
    "R2": {
        "en": "Suppliers +{s}%, sales +{v}%. Compare with a second supplier.",
        "fr": "Fournisseurs +{s} %, ventes +{v} %. Comparez avec un deuxième fournisseur.",
        "ar": "الممونون +{s}%، المبيعات +{v}%. قارن مع ممون ثان.",
    },
    "R3": {
        "en": "Late customers owe you {total} ({n}). Collected before {day}: {back} more days above cushion.",
        "fr": "Clients en retard : {total} ({n}). Encaissé avant le {day} : {back} jours de plus au-dessus de la réserve.",
        "ar": "زبائن متأخرون: {total} ({n}). إذا حصّلت قبل {day}: {back} أيام إضافية فوق الاحتياط.",
    },
    "R3b": {"en": "Late customers owe you {total} ({n}). Ask them to pay.", "fr": "Clients en retard : {total} ({n}). Demandez le paiement.", "ar": "زبائن متأخرون: {total} ({n}). اطلب الدفع."},
    "R4": {
        "en": "{name}: {d} days late on average (last {n}). Ask for payment on delivery.",
        "fr": "{name} : {d} jours de retard en moyenne ({n} dernières fois). Demandez le paiement à la livraison.",
        "ar": "{name}: متأخر {d} يوما في المتوسط (آخر {n} مرات). اطلب الدفع عند التسليم.",
    },
    "R5": {
        "en": "{name} ({amount}) on {day}: put aside {per_week} per week.",
        "fr": "{name} ({amount}) le {day} : mettez {per_week} de côté par semaine.",
        "ar": "{name} ({amount}) يوم {day}: ادخر {per_week} كل أسبوع.",
    },
    "R6": {"en": "Fixed costs took {pct}% of money in last month.", "fr": "Les charges fixes ont pris {pct} % des entrées le mois dernier.", "ar": "المصاريف الثابتة أخذت {pct}% من المداخيل الشهر الماضي."},
    "rent_box": {
        "en": "Rent monthly ({monthly}) instead of {amount} every 6 months: lowest month +{diff}. Rent = {pct}% of money in.",
        "fr": "Loyer mensuel ({monthly}) au lieu de {amount} tous les 6 mois : mois le plus bas +{diff}. Loyer = {pct} % des entrées.",
        "ar": "كراء شهري ({monthly}) بدل {amount} كل 6 أشهر: أدنى شهر +{diff}. الكراء = {pct}% من المداخيل.",
    },
}


def tr(key, lang="en", **kw):
    lang = lang if lang in LANGS else "en"
    s = T[key][lang]
    return s.format(**kw) if kw else s


def usual_text(p, lang="en"):
    if p.get("lost"):
        return tr("may_never", lang)
    if p["source"] == "none":
        return tr("no_history", lang)
    if p["usually_late"] is None:
        x = tr("usual_never", lang)
    elif p["usually_late"] <= 0:
        x = tr("usual_on_time", lang)
    else:
        x = tr("usual_late", lang, n=p["usually_late"])
    return tr("like_others", lang, x=x) if p["source"] == "type" else x


def interval_text(r, lang="en"):
    return INTERVAL[r["label"]][lang].format(n=r["interval"])


def owner_sentences(result, lang="en", label="DA", fmt="comma", shop=""):
    """Status title, main sentence, reason, action sentence."""
    M = lambda x: money(x, label, fmt)  # noqa: E731
    cush = result["cushion"]
    low = result["lowest"]
    st = result["status"]
    title = tr("status_" + st, lang)
    if st == "danger":
        main = tr("main_danger", lang, day=day(low["date"], lang), low=M(low["expected"]),
                  missing=M(max(0, cush - low["expected"])), cushion=M(cush))
        r = result.get("reason")
        reason = (tr("reason_bill", lang, what=r["what"], amount=M(r["amount"]), day=day(r["expected_date"], lang))
                  if r else tr("reason_daily", lang))
    elif st == "careful":
        main = tr("main_careful", lang, bad=M(low["bad"]), day=day(low["bad_date"], lang))
        reason = ""
    else:
        main = tr("main_safe", lang, cushion=M(cush), h=result["horizon"], low=M(low["expected"]),
                  day=day(low["date"], lang))
        reason = ""
    hp = result.get("help")
    if st == "safe":
        action = tr("action_safe", lang, safe=M(result["safe_to_spend"]))
    elif hp and hp["new_lowest"] > low["expected"]:
        action = tr("action_help", lang, what=hp["what"], amount=M(hp["amount"]), due=day(hp["due"], lang),
                    late=hp["usually_late"] if hp["usually_late"] is not None else "?",
                    day=day(hp["pay_before"], lang), new=M(hp["new_lowest"]))
    else:
        action = tr("action_cut", lang, missing=M(max(result["missing"]["likely"], result["missing"]["bad"])),
                    day=day(low["date"], lang))
    return {"title": title, "main": main, "reason": reason, "action": action}


def week_items(result, days=7):
    t = date.fromisoformat(result["today"])
    out = [p for p in result["planned"] if p["expected_date"]
           and 1 <= (date.fromisoformat(p["expected_date"]) - t).days <= days]
    return sorted(out, key=lambda p: p["expected_date"])


def advice_sentence(a, lang="en", label="DA", fmt="comma"):
    M = lambda x: money(x, label, fmt)  # noqa: E731
    r = a["rule"]
    if r == "R1" and not a["cat"]:
        return tr("R1b", lang, month=month(a["month"], lang), pct=round(a["pct"]), pct_prev=round(a["pct_prev"]),
                  prev_month=month(a["prev_month"], lang))
    if r == "R3" and a["days_back"] <= 0:
        return tr("R3b", lang, total=M(a["total"]), n=a["n"])
    if r == "R1":
        return tr("R1", lang, month=month(a["month"], lang), pct=round(a["pct"]), pct_prev=round(a["pct_prev"]),
                  prev_month=month(a["prev_month"], lang), cat=cat(a["cat"], lang) if a["cat"] else "-", x=M(a["x"]))
    if r == "R2":
        return tr("R2", lang, s=round(a["s"]), v=round(a["v"]))
    if r == "R3":
        return tr("R3", lang, total=M(a["total"]), n=a["n"], day=day(a["worst_day"], lang), back=a["days_back"])
    if r == "R4":
        return tr("R4", lang, name=a["name"], d=int(a["d"]), n=a["n"])
    if r == "R5":
        return tr("R5", lang, name=a["name"], amount=M(a["amount"]), day=day(a["date"], lang), per_week=M(a["per_week"]))
    if r == "R6":
        return tr("R6", lang, pct=round(a["pct"]))
    return ""
