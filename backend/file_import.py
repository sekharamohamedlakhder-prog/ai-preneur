"""CSV / Excel upload with column matching. Turns any notebook-like file into the 7-column table.

Never crashes on a bad line: every refused line is reported with its line number and the reason.
"""
import csv
import io
import re
import unicodedata
from datetime import date, datetime, timedelta

import pandas as pd

ROLES = ["date", "what", "amount", "money_in", "money_out", "direction", "type", "status",
         "due_date", "paid_date", "category"]

SYNONYMS = {
    "date": ["date", "jour", "day", "date operation", "date de l operation", "date valeur", "التاريخ", "تاريخ"],
    "what": ["what", "libelle", "description", "designation", "label", "name", "nom", "objet", "details",
             "operation", "tiers", "البيان", "الوصف", "الاسم"],
    "amount": ["amount", "montant", "somme", "value", "valeur", "total", "المبلغ", "مبلغ"],
    "money_in": ["money_in", "in", "credit", "entree", "entrees", "recette", "recettes", "encaissement",
                 "income", "دخل", "مداخيل", "دائن"],
    "money_out": ["money_out", "out", "debit", "sortie", "sorties", "depense", "depenses", "decaissement",
                  "expense", "spending", "خرج", "مصاريف", "مدين"],
    "direction": ["direction", "sens", "d c", "dc", "in out", "nature", "الاتجاه"],
    "type": ["type", "kind", "genre", "النوع"],
    "status": ["status", "statut", "etat", "state", "الحالة"],
    "due_date": ["due_date", "due", "echeance", "date echeance", "date limite", "a payer avant", "تاريخ الاستحقاق", "الاستحقاق"],
    "paid_date": ["paid_date", "paid", "date paiement", "date de paiement", "payment date", "date reglement", "تاريخ الدفع"],
    "category": ["category", "categorie", "rubrique", "compte", "poste", "الفئة", "الصنف"],
}

TYPE_WORDS = {
    "start": ["start", "opening", "ouverture", "solde initial", "debut", "initial", "رصيد", "بداية"],
    "daily": ["daily", "jour", "journalier", "vente", "ventes", "caisse", "يومي"],
    "bill": ["bill", "facture", "fournisseur", "charge", "payer", "فاتورة"],
    "customer": ["customer", "client", "creance", "زبون", "دين"],
}
STATUS_WORDS = {
    "done": ["done", "paid", "paye", "payee", "regle", "reglee", "fait", "ok", "yes", "oui", "encaisse", "تم", "مدفوع"],
    "planned": ["planned", "prevu", "a payer", "en attente", "unpaid", "impaye", "pending", "todo", "non", "no",
                "مبرمج", "غير مدفوع"],
}
IN_WORDS = ["in", "c", "cr", "credit", "entree", "recette", "+", "دخل", "دائن"]
OUT_WORDS = ["out", "d", "db", "debit", "sortie", "depense", "-", "خرج", "مدين"]


def norm(s):
    s = unicodedata.normalize("NFKD", str(s).strip().lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[\s_\-/'.]+", " ", s).strip()


# ---------------------------------------------------------------- read the raw file
def read_raw(name, data):
    """Returns (header, rows) as strings, keeping the original line numbers."""
    low = name.lower()
    if low.endswith((".xlsx", ".xlsm", ".xls")):
        df = pd.read_excel(io.BytesIO(data), dtype=object, header=None)
        df = df.dropna(how="all")
        if df.empty:
            raise ValueError("The file is empty.")
        header = [str(x).strip() if x is not None and not (isinstance(x, float) and pd.isna(x)) else f"column {i + 1}"
                  for i, x in enumerate(df.iloc[0].tolist())]
        rows = []
        for line, (_, r) in enumerate(df.iloc[1:].iterrows(), start=2):
            rows.append([line] + [_cell(x) for x in r.tolist()])
        return header, rows
    text = None
    for enc in ("utf-8-sig", "cp1256", "latin-1"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    lines = text.replace("\r\n", "\n").replace("\r", "\n")
    sample = lines[:5000]
    first = sample.split("\n", 1)[0]
    counts = {d: first.count(d) for d in (",", ";", "\t", "|")}
    delim = max(counts, key=counts.get) if max(counts.values()) else ","
    reader = csv.reader(io.StringIO(lines), delimiter=delim)
    all_rows = [r for r in reader]
    all_rows = [(i + 1, r) for i, r in enumerate(all_rows) if any(c.strip() for c in r)]
    if not all_rows:
        raise ValueError("The file is empty.")
    header = [h.strip() or f"column {i + 1}" for i, h in enumerate(all_rows[0][1])]
    rows = [[ln] + [c.strip() for c in r] for ln, r in all_rows[1:]]
    return header, rows


def _cell(x):
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return ""
    if isinstance(x, (datetime, date, pd.Timestamp)):
        return pd.Timestamp(x).date().isoformat()
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x).strip()


def guess_mapping(header):
    m = {}
    used = set()
    nh = [norm(h) for h in header]
    for role in ROLES:
        for i, h in enumerate(nh):
            if i in used:
                continue
            if h in [norm(s) for s in SYNONYMS[role]]:
                m[role] = i; used.add(i); break
    for role in ROLES:                      # second pass: partial match
        if role in m:
            continue
        for i, h in enumerate(nh):
            if i in used:
                continue
            if any(norm(s) in h.split() or (len(norm(s)) > 4 and norm(s) in h) for s in SYNONYMS[role]):
                m[role] = i; used.add(i); break
    if "money_in" in m and "money_out" in m:
        m.pop("amount", None)
    return m


def is_native(header):
    need = {"date", "what", "money_in", "money_out", "type", "due_date", "status"}
    return need.issubset({h.strip().lower() for h in header})


# ---------------------------------------------------------------- values
def parse_amount(s):
    s = str(s).strip()
    if s == "":
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = re.sub(r"(?i)(da|dzd|dinars?|دج|mad|tnd|eur|€|\$)", "", s)
    s = s.replace(" ", "").replace(" ", "").replace(" ", "").strip("()")
    if s.endswith("-"):
        neg, s = True, s[:-1]
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        s = s.replace(",", "") if len(parts[-1]) == 3 and len(parts) > 1 else s.replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        v = float(s)
    except ValueError:
        raise ValueError(f'"{s}" is not a number')
    return -v if neg else v


DATE_FORMATS_DAY_FIRST = ["%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y/%m/%d", "%d/%m/%y", "%d-%m-%y",
                          "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M"]
DATE_FORMATS_MONTH_FIRST = ["%Y-%m-%d", "%m/%d/%Y", "%m-%d-%Y", "%Y/%m/%d", "%m/%d/%y", "%Y-%m-%d %H:%M:%S"]


def parse_date(s, order="day"):
    s = str(s).strip()
    if not s:
        return None
    if re.fullmatch(r"\d{5}(\.0)?", s):         # Excel serial number
        return (datetime(1899, 12, 30) + timedelta(days=int(float(s)))).date()
    for f in (DATE_FORMATS_MONTH_FIRST if order == "month" else DATE_FORMATS_DAY_FIRST):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            continue
    raise ValueError(f'the date "{s}" is not a date (expected year-month-day or day/month/year)')


def _word(value, table):
    v = norm(value)
    for key, words in table.items():
        if v in [norm(w) for w in words]:
            return key
    for key, words in table.items():
        if any(len(norm(w)) > 3 and norm(w) in v for w in words):
            return key
    return None


# ---------------------------------------------------------------- build the table
def build_table(header, rows, mapping, options):
    """mapping: role -> column index. options: date_order, opening_cash, planned_values (list), today.
    Returns (df, refused, report)."""
    m = {k: int(v) for k, v in mapping.items() if v not in (None, "", -1, "-1")}
    if "date" not in m:
        raise ValueError("Please choose which column holds the date.")
    if not ({"amount"} <= set(m) or {"money_in"} <= set(m) or {"money_out"} <= set(m)):
        raise ValueError("Please choose the amount column, or the money in / money out columns.")
    order = options.get("date_order", "day")
    planned_vals = {norm(v) for v in options.get("planned_values", [])}
    get = lambda r, k: (r[m[k] + 1] if k in m and m[k] + 1 < len(r) else "")  # noqa: E731
    out, refused = [], []
    for r in rows:
        line = r[0]
        try:
            d = parse_date(get(r, "date"), order)
            if d is None:
                raise ValueError("the date is empty")
            what = get(r, "what") or "(no name)"
            if "amount" in m:
                a = parse_amount(get(r, "amount"))
                if a is None:
                    raise ValueError("the amount is empty")
                if "direction" in m:
                    dirv = norm(get(r, "direction"))
                    if dirv in [norm(w) for w in OUT_WORDS]:
                        a = -abs(a)
                    elif dirv in [norm(w) for w in IN_WORDS]:
                        a = abs(a)
                mi, mo = (a, 0.0) if a >= 0 else (0.0, -a)
            else:
                vi = parse_amount(get(r, "money_in")) if "money_in" in m else None
                vo = parse_amount(get(r, "money_out")) if "money_out" in m else None
                if vi is None and vo is None:
                    raise ValueError("the amount is empty")
                mi, mo = abs(vi or 0.0), abs(vo or 0.0)
            due = parse_date(get(r, "due_date"), order) if "due_date" in m else None
            paid = parse_date(get(r, "paid_date"), order) if "paid_date" in m else None
            category = get(r, "category")
            # type
            typ = _word(get(r, "type"), TYPE_WORDS) if "type" in m else None
            key = norm(category) if category else norm(what)
            if typ is None:
                if key in planned_vals or due is not None:
                    typ = "customer" if mi > mo else "bill"
                else:
                    typ = "daily"
            # status and real date
            status = _word(get(r, "status"), STATUS_WORDS) if "status" in m else None
            if "paid_date" in m and typ in ("bill", "customer"):
                if paid:
                    status, d = "done", paid
                else:
                    status = "planned"
                    d = due or d
            if status is None:
                status = "done"
            if typ in ("bill", "customer") and due is None:
                due = d
            if typ == "start":
                status = "done"
            out.append({"line": line, "date": d, "what": what[:200], "money_in": mi, "money_out": mo, "type": typ,
                        "due_date": due if typ in ("bill", "customer") else None, "status": status,
                        "category": _category_value(category)})
        except ValueError as e:
            refused.append({"line": line, "reason": str(e)})
    df = pd.DataFrame(out, columns=["line", "date", "what", "money_in", "money_out", "type", "due_date", "status", "category"])
    report = {"read": len(rows), "kept": len(df), "refused": len(refused)}
    if df.empty:
        return df, refused, report
    # opening cash
    opening = options.get("opening_cash")
    if not (df["type"] == "start").any():
        first = min(df["date"])
        df = pd.concat([pd.DataFrame([{"line": 0, "date": first - timedelta(days=1), "what": "Cash at the start",
                                       "money_in": max(0.0, float(opening or 0)), "money_out": max(0.0, -float(opening or 0)),
                                       "type": "start", "due_date": None, "status": "done", "category": ""}]), df],
                       ignore_index=True)
        report["opening_added"] = float(opening or 0)
    # duplicates
    dup = df.duplicated(subset=["date", "what", "money_in", "money_out", "type", "status"], keep="first")
    report["duplicates"] = [int(x) for x in df[dup]["line"]]
    if options.get("drop_duplicates"):
        df = df[~dup]
    done = df[df["status"] == "done"]
    report["cash"] = float(done["money_in"].sum() - done["money_out"].sum())
    report["types"] = {k: int(v) for k, v in df["type"].value_counts().items()}
    report["planned"] = int((df["status"] == "planned").sum())
    report["first"] = str(min(df["date"])) if len(df) else ""
    report["last"] = str(max(done["date"])) if len(done) else ""
    if done.empty:
        refused.append({"line": "-", "reason": 'no line is "done": the assistant needs the past to learn from'})
    return df.reset_index(drop=True), refused, report


def _category_value(c):
    from extras.categories import CATEGORIES
    c = norm(c)
    return c if c in CATEGORIES else ""


def distinct_values(header, rows, mapping, limit=40):
    """Values the user can tick as "planned payments" (category column, else names)."""
    col = mapping.get("category")
    if col in (None, "", -1, "-1"):
        col = mapping.get("what")
    if col in (None, "", -1, "-1"):
        return []
    col = int(col)
    counts = {}
    for r in rows:
        v = r[col + 1] if col + 1 < len(r) else ""
        if v:
            counts[v] = counts.get(v, 0) + 1
    return sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
