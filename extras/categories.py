"""F0 - guess a category from the "what" name. First match wins. The user can correct it."""
import re
import unicodedata

CATEGORIES = ["rent", "electricity", "water", "phone", "salaries", "taxes", "suppliers",
              "sales", "small_spending", "customers", "other"]
FIXED_COSTS = {"rent", "electricity", "water", "phone", "salaries", "taxes"}
NEVER_ASK = {"rent", "salaries", "taxes"}   # never suggested to move: penalties, trust, the law

KEYWORDS = [
    ("rent", ["rent", "loyer", "location", "كراء", "الكراء", "kra"]),
    ("electricity", ["sonelgaz", "electricite", "electricity", "gaz", "كهرباء", "غاز"]),
    ("water", ["ade", "eau", "water", "ماء", "مياه"]),
    ("phone", ["djezzy", "mobilis", "ooredoo", "algerie telecom", "internet", "telephone", "هاتف", "انترنت"]),
    ("salaries", ["salaire", "salaires", "salary", "salaries", "paie", "اجرة", "اجور", "راتب", "رواتب", "خلاص", "شهرية"]),
    ("taxes", ["ifu", "impot", "impots", "tax", "taxes", "cnas", "casnos", "ضريبة", "ضرائب", "الضمان الاجتماعي"]),
    ("suppliers", ["grossiste", "fournisseur", "fournisseurs", "suppliers", "wholesaler", "supplier", "distributeur", "جملة", "ممون"]),
]


def normalize(text):
    text = unicodedata.normalize("NFKD", str(text).lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).strip()


def _has(name, word):
    if re.fullmatch(r"[a-z ]+", word):
        return re.search(r"(?<![a-z])" + re.escape(word) + r"(?![a-z])", name) is not None
    return word in name


def guess_category(what, type_, money_in=0.0, money_out=0.0):
    if type_ == "daily":
        return "sales" if money_in > 0 else "small_spending"
    if type_ == "customer":
        return "customers"
    if type_ == "start":
        return "other"
    name = normalize(what)
    for cat, words in KEYWORDS:
        if any(_has(name, normalize(w)) for w in words):
            return cat
    return "other"


def category_of(row):
    c = row.get("category") if hasattr(row, "get") else None
    if isinstance(c, str) and c.strip() in CATEGORIES:
        return c.strip()
    return guess_category(row["what"], row["type"], row["money_in"], row["money_out"])


def add_categories(df):
    df = df.copy()
    df["cat"] = [category_of(r) for _, r in df.iterrows()]
    return df
