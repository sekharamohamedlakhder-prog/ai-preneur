"""Every sentence about money shown by the app. Fixed templates, filled with numbers computed by code.
No AI writes a number or a sentence (rule 1). Three languages: en, fr, ar (Algerian month names)."""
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
    # ---- status box
    "status_danger": {"en": "Danger", "fr": "Danger", "ar": "خطر"},
    "status_careful": {"en": "Be careful", "fr": "Attention", "ar": "انتبه"},
    "status_safe": {"en": "Safe", "fr": "Tout va bien", "ar": "لا خطر"},
    "main_danger": {
        "en": "On {day} your cash may drop to {low}, which is {missing} below the {cushion} you want to keep.",
        "fr": "Le {day}, votre caisse peut descendre à {low}, soit {missing} sous les {cushion} que vous voulez garder.",
        "ar": "يوم {day} قد تنزل السيولة إلى {low}، أي أقل بـ {missing} من {cushion} التي تريد الاحتفاظ بها.",
    },
    "reason_bill": {
        "en": "Main reason: {what} ({amount}, expected {day}).",
        "fr": "Raison principale : {what} ({amount}, prévu le {day}).",
        "ar": "السبب الرئيسي: {what} ({amount}، متوقع يوم {day}).",
    },
    "reason_daily": {
        "en": "Main reason: daily spending is bigger than daily sales.",
        "fr": "Raison principale : les dépenses du jour dépassent les ventes du jour.",
        "ar": "السبب الرئيسي: المصاريف اليومية أكبر من المبيعات اليومية.",
    },
    "main_careful": {
        "en": "Your cash should stay above {cushion}, but if payments come late it could drop to {bad}. Lowest expected: {low} on {day}.",
        "fr": "Votre caisse devrait rester au-dessus de {cushion}, mais si des paiements arrivent en retard elle peut descendre à {bad}. Point le plus bas prévu : {low} le {day}.",
        "ar": "من المتوقع أن تبقى السيولة فوق {cushion}، لكن إذا تأخرت بعض الدفعات قد تنزل إلى {bad}. أدنى مستوى متوقع: {low} يوم {day}.",
    },
    "main_safe": {
        "en": "Your cash should stay above {cushion} for the next {h} days. Lowest point: {low} on {day}.",
        "fr": "Votre caisse devrait rester au-dessus de {cushion} pendant les {h} prochains jours. Point le plus bas : {low} le {day}.",
        "ar": "من المتوقع أن تبقى السيولة فوق {cushion} خلال {h} يوما القادمة. أدنى مستوى: {low} يوم {day}.",
    },
    "action_help": {
        "en": "What you can do: {what} owes you {amount} (due {due}). They usually pay {late} days late. If they pay before {day}, your lowest cash becomes about {new}.",
        "fr": "Ce que vous pouvez faire : {what} vous doit {amount} (échéance {due}). Il paie en général {late} jours en retard. S'il paie avant le {day}, votre point le plus bas devient environ {new}.",
        "ar": "ما يمكنك فعله: {what} عليه لك {amount} (موعده {due}). عادة يدفع متأخرا بـ {late} أيام. إذا دفع قبل {day} يصبح أدنى مستوى للسيولة حوالي {new}.",
    },
    "action_cut": {
        "en": "What you can do: keep {missing} aside before {day}, or ask a supplier to wait (see \"Who to chase, who to ask\").",
        "fr": "Ce que vous pouvez faire : mettre {missing} de côté avant le {day}, ou demander à un fournisseur d'attendre (voir « Qui relancer, à qui demander »).",
        "ar": "ما يمكنك فعله: احتفظ بـ {missing} قبل {day}، أو اطلب من أحد الممونين أن ينتظر (انظر «من تطالب، ومن تطلب منه»).",
    },
    "action_safe": {
        "en": "Nothing to do. You can spend up to {safe} this month without going under your cushion, even in the bad case.",
        "fr": "Rien à faire. Vous pouvez dépenser jusqu'à {safe} ce mois-ci sans passer sous votre réserve, même dans le mauvais cas.",
        "ar": "لا شيء لتفعله. يمكنك صرف حتى {safe} هذا الشهر دون النزول تحت احتياطك، حتى في الحالة السيئة.",
    },
    "cash_tonight": {"en": "Cash tonight: {cash}.", "fr": "Caisse ce soir : {cash}.", "ar": "السيولة هذا المساء: {cash}."},
    "cushion_used": {"en": "cushion used: {cushion}", "fr": "réserve utilisée : {cushion}", "ar": "الاحتياط المستعمل: {cushion}"},
    "advice_only": {
        "en": "Advice only: the app never pays, calls or sends anything. You decide.",
        "fr": "Conseil seulement : l'application ne paie, n'appelle et n'envoie rien. C'est vous qui décidez.",
        "ar": "مجرد نصيحة: التطبيق لا يدفع ولا يتصل ولا يرسل أي شيء. القرار لك.",
    },
    "whatsapp": {
        "en": "Cash Assistant - {shop} - {today}\n{title}: {main}\nCash tonight: {cash}. Cushion: {cushion}.\n{week}\n(Advice only. The app never pays anyone.)",
        "fr": "Assistant de caisse - {shop} - {today}\n{title} : {main}\nCaisse ce soir : {cash}. Réserve : {cushion}.\n{week}\n(Conseil seulement. L'application ne paie personne.)",
        "ar": "مساعد السيولة - {shop} - {today}\n{title}: {main}\nالسيولة هذا المساء: {cash}. الاحتياط: {cushion}.\n{week}\n(مجرد نصيحة. التطبيق لا يدفع لأحد.)",
    },
    "wa_week": {"en": "This week: {items}", "fr": "Cette semaine : {items}", "ar": "هذا الأسبوع: {items}"},
    "wa_pay": {"en": "pay {what} {amount} ({day})", "fr": "payer {what} {amount} ({day})", "ar": "دفع {what} {amount} ({day})"},
    "wa_collect": {"en": "collect {what} {amount} ({day})", "fr": "encaisser {what} {amount} ({day})", "ar": "تحصيل {what} {amount} ({day})"},
    "wa_nothing": {"en": "Nothing planned this week.", "fr": "Rien de prévu cette semaine.", "ar": "لا شيء مبرمج هذا الأسبوع."},

    # ---- usual delays (bills table)
    "usual_on_time": {"en": "on time", "fr": "à l'heure", "ar": "في الوقت"},
    "usual_late": {"en": "{n} days late", "fr": "{n} jours de retard", "ar": "متأخر بـ {n} أيام"},
    "usual_never": {"en": "often never pays", "fr": "souvent ne paie pas", "ar": "غالبا لا يدفع"},
    "like_others": {"en": "like others: {x}", "fr": "comme les autres : {x}", "ar": "مثل الآخرين: {x}"},
    "no_history": {"en": "no history, on time", "fr": "pas d'historique, à l'heure", "ar": "بدون سوابق، في الوقت"},
    "may_never": {"en": "may never pay (45+ days late)", "fr": "risque de ne jamais payer (45 jours+)", "ar": "قد لا يدفع أبدا (أكثر من 45 يوما)"},

    # ---- late-payment test
    "whatif_on": {
        "en": "If {what} pays on {day}, your lowest cash is {low} on {lowday} (normal outlook: {before}). Days below your cushion: {after_n} instead of {before_n}.",
        "fr": "Si {what} paie le {day}, votre point le plus bas est {low} le {lowday} (prévision normale : {before}). Jours sous la réserve : {after_n} au lieu de {before_n}.",
        "ar": "إذا دفع {what} يوم {day}، يصبح أدنى مستوى {low} يوم {lowday} (التوقع العادي: {before}). أيام تحت الاحتياط: {after_n} بدل {before_n}.",
    },
    "whatif_never": {
        "en": "If {what} does not pay in this period, your lowest cash is {low} on {lowday} (normal outlook: {before}). Days below your cushion: {after_n} instead of {before_n}.",
        "fr": "Si {what} ne paie pas sur cette période, votre point le plus bas est {low} le {lowday} (prévision normale : {before}). Jours sous la réserve : {after_n} au lieu de {before_n}.",
        "ar": "إذا لم يدفع {what} في هذه الفترة، يصبح أدنى مستوى {low} يوم {lowday} (التوقع العادي: {before}). أيام تحت الاحتياط: {after_n} بدل {before_n}.",
    },
    "whatif_past": {"en": "Past delays of this name: {d} days.", "fr": "Retards passés de ce nom : {d} jours.", "ar": "التأخيرات السابقة لهذا الاسم: {d} أيام."},

    # ---- chase / ask
    "chase": {
        "en": "Collect from {what} ({amount}) by {day}: your lowest cash goes from {l0} to {l1}, {back} fewer days under the cushion.",
        "fr": "Encaisser {what} ({amount}) avant le {day} : votre point le plus bas passe de {l0} à {l1}, {back} jours de moins sous la réserve.",
        "ar": "حصّل من {what} ({amount}) قبل {day}: يرتفع أدنى مستوى من {l0} إلى {l1}، و{back} أيام أقل تحت الاحتياط.",
    },
    "chase_late": {"en": "{what} usually pays {n} days late.", "fr": "{what} paie en général {n} jours en retard.", "ar": "{what} يدفع عادة متأخرا بـ {n} أيام."},
    "ask": {
        "en": "Ask {what} to accept payment on {new} instead of {old}: your lowest cash goes from {l0} to {l1}.",
        "fr": "Demander à {what} d'accepter le paiement le {new} au lieu du {old} : votre point le plus bas passe de {l0} à {l1}.",
        "ar": "اطلب من {what} قبول الدفع يوم {new} بدل {old}: يرتفع أدنى مستوى من {l0} إلى {l1}.",
    },
    "chase_none": {"en": "No customer payment would raise your lowest cash.", "fr": "Aucun encaissement client ne relèverait votre point le plus bas.", "ar": "لا توجد دفعة زبون ترفع أدنى مستوى للسيولة."},
    "ask_none": {"en": "No bill is worth moving (rent, salaries and taxes are never suggested).", "fr": "Aucune facture ne vaut la peine d'être décalée (loyer, salaires et impôts ne sont jamais proposés).", "ar": "لا توجد فاتورة تستحق التأجيل (الكراء والأجور والضرائب لا تقترح أبدا)."},

    # ---- safe to spend / big purchase
    "safe_yes": {
        "en": "You can spend up to {safe} this month on stock or equipment: even in the bad case, your cash stays above your cushion ({cushion}).",
        "fr": "Vous pouvez dépenser jusqu'à {safe} ce mois-ci en stock ou en matériel : même dans le mauvais cas, votre caisse reste au-dessus de votre réserve ({cushion}).",
        "ar": "يمكنك صرف حتى {safe} هذا الشهر على السلعة أو المعدات: حتى في الحالة السيئة تبقى السيولة فوق احتياطك ({cushion}).",
    },
    "safe_no": {
        "en": "This month there is no extra money. Keep it for {day}, when your cash may drop to {low}.",
        "fr": "Ce mois-ci il n'y a pas d'argent en plus. Gardez-le pour le {day}, quand votre caisse peut descendre à {low}.",
        "ar": "هذا الشهر لا يوجد مال زائد. احتفظ به ليوم {day}، حين قد تنزل السيولة إلى {low}.",
    },
    "purchase": {
        "en": "If you spend {amount} on {day}: lowest expected cash {l1} instead of {l0}, days under the cushion {d1} instead of {d0}. Status: {status}.",
        "fr": "Si vous dépensez {amount} le {day} : point le plus bas prévu {l1} au lieu de {l0}, jours sous la réserve {d1} au lieu de {d0}. État : {status}.",
        "ar": "إذا صرفت {amount} يوم {day}: أدنى مستوى متوقع {l1} بدل {l0}، أيام تحت الاحتياط {d1} بدل {d0}. الحالة: {status}.",
    },

    # ---- long term
    "kept_line": {
        "en": "Last full month ({month}): you kept {kept} out of {money_in} ({pct}%).",
        "fr": "Dernier mois complet ({month}) : vous avez gardé {kept} sur {money_in} ({pct} %).",
        "ar": "آخر شهر كامل ({month}): احتفظت بـ {kept} من أصل {money_in} ({pct}%).",
    },
    "growth_line": {"en": "{cat} went from {x} to {y} ({change}%).", "fr": "{cat} est passé de {x} à {y} ({change} %).", "ar": "{cat} انتقل من {x} إلى {y} ({change}%)."},
    "need_year": {"en": "Comparison with last year needs 12 months of history.", "fr": "La comparaison avec l'an dernier demande 12 mois d'historique.", "ar": "المقارنة مع السنة الماضية تحتاج 12 شهرا من السوابق."},
    "R1": {
        "en": "In {month} you kept {pct}% of your money in, against {pct_prev}% in {prev_month}. The biggest increase: {cat} (+{x}).",
        "fr": "En {month} vous avez gardé {pct} % de vos entrées, contre {pct_prev} % en {prev_month}. La plus forte hausse : {cat} (+{x}).",
        "ar": "في {month} احتفظت بـ {pct}% من مداخيلك، مقابل {pct_prev}% في {prev_month}. أكبر زيادة: {cat} (+{x}).",
    },
    "R1b": {
        "en": "In {month} you kept {pct}% of your money in, against {pct_prev}% in {prev_month}.",
        "fr": "En {month} vous avez gardé {pct} % de vos entrées, contre {pct_prev} % en {prev_month}.",
        "ar": "في {month} احتفظت بـ {pct}% من مداخيلك، مقابل {pct_prev}% في {prev_month}.",
    },
    "R3b": {
        "en": "Customers owe you {total} already late (late payments: {n}). Ask them to pay now.",
        "fr": "Des clients vous doivent {total} déjà en retard (paiements en retard : {n}). Demandez-leur de payer maintenant.",
        "ar": "الزبائن عليهم لك {total} متأخرة (عدد الدفعات المتأخرة: {n}). اطلب منهم الدفع الآن.",
    },
    "R2": {
        "en": "Supplier payments grew {s}% while sales grew {v}%. Compare prices with a second supplier.",
        "fr": "Les paiements fournisseurs ont augmenté de {s} % alors que les ventes ont augmenté de {v} %. Comparez les prix avec un deuxième fournisseur.",
        "ar": "مدفوعات الممونين ارتفعت بـ {s}% بينما المبيعات ارتفعت بـ {v}%. قارن الأسعار مع ممون ثان.",
    },
    "R3": {
        "en": "Customers owe you {total} already late (late payments: {n}). Collecting them before {day} brings back {back} days above your cushion.",
        "fr": "Des clients vous doivent {total} déjà en retard (paiements en retard : {n}). Les encaisser avant le {day} vous redonne {back} jours au-dessus de votre réserve.",
        "ar": "الزبائن عليهم لك {total} متأخرة (عدد الدفعات المتأخرة: {n}). تحصيلها قبل {day} يعيد {back} أيام فوق الاحتياط.",
    },
    "R4": {
        "en": "{name} pays on average {d} days late (last {n} times). Ask for payment on delivery or a smaller order.",
        "fr": "{name} paie en moyenne {d} jours en retard (les {n} dernières fois). Demandez un paiement à la livraison ou une commande plus petite.",
        "ar": "{name} يدفع في المتوسط متأخرا بـ {d} يوما (آخر {n} مرات). اطلب الدفع عند التسليم أو طلبية أصغر.",
    },
    "R5": {
        "en": "{name} ({amount}) is expected on {day}. Putting aside {per_week} per week from now covers it.",
        "fr": "{name} ({amount}) est prévu le {day}. Mettre de côté {per_week} par semaine dès maintenant le couvre.",
        "ar": "{name} ({amount}) متوقع يوم {day}. ادخار {per_week} كل أسبوع من الآن يغطيه.",
    },
    "R6": {
        "en": "Fixed costs (rent, electricity, salaries, taxes) took {pct}% of your money in last month.",
        "fr": "Les charges fixes (loyer, électricité, salaires, impôts) ont pris {pct} % de vos entrées le mois dernier.",
        "ar": "المصاريف الثابتة (الكراء، الكهرباء، الأجور، الضرائب) أخذت {pct}% من مداخيلك الشهر الماضي.",
    },
    "R_none": {"en": "Nothing special this month. Your cash plan is on track.", "fr": "Rien de particulier ce mois-ci. Votre plan de caisse est sur la bonne voie.", "ar": "لا شيء خاص هذا الشهر. خطة السيولة تسير بشكل جيد."},
    "rent_box": {
        "en": "Paying rent every month ({monthly}) instead of {amount} every 6 months keeps your lowest month {diff} higher. Rent is {pct}% of your money in. This is something to discuss with the owner of the shop; the app does not negotiate.",
        "fr": "Payer le loyer chaque mois ({monthly}) au lieu de {amount} tous les 6 mois garde votre mois le plus bas {diff} plus haut. Le loyer représente {pct} % de vos entrées. C'est à discuter avec le propriétaire du local ; l'application ne négocie pas.",
        "ar": "دفع الكراء كل شهر ({monthly}) بدل {amount} كل 6 أشهر يرفع أدنى شهر لديك بـ {diff}. الكراء يمثل {pct}% من مداخيلك. هذا أمر للنقاش مع صاحب المحل؛ التطبيق لا يتفاوض.",
    },
    "plan_label": {
        "en": "Planning view, month by month. Much less precise than the 30-day forecast. Use it to prepare, not to decide a date.",
        "fr": "Vue de préparation, mois par mois. Beaucoup moins précise que la prévision à 30 jours. Pour se préparer, pas pour choisir une date.",
        "ar": "نظرة للتحضير، شهرا بشهر. أقل دقة بكثير من توقع 30 يوما. استعملها للتحضير، لا لتحديد تاريخ.",
    },
    "no_range": {"en": "Not enough history for a range.", "fr": "Pas assez d'historique pour un intervalle.", "ar": "لا توجد سوابق كافية لتحديد مجال."},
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
    """Status title, main sentence, reason, action sentence, WhatsApp text."""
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
        main = tr("main_careful", lang, cushion=M(cush), bad=M(low["bad"]), low=M(low["expected"]),
                  day=day(low["date"], lang))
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
    week = week_items(result)
    items = [tr("wa_pay" if p["amount"] < 0 else "wa_collect", lang, what=p["what"], amount=M(abs(p["amount"])),
                day=day(p["expected_date"], lang)) for p in week]
    week_txt = tr("wa_week", lang, items="; ".join(items)) if items else tr("wa_nothing", lang)
    wa = tr("whatsapp", lang, shop=shop, today=day(result["today"], lang), title=title,
            main=(main + " " + reason).strip(), cash=M(result["cash_tonight"]), cushion=M(cush), week=week_txt)
    return {"title": title, "main": main, "reason": reason, "action": action, "whatsapp": wa}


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
