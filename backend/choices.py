"""Names offered in the dropdowns: every usual bill to pay, and every usual money expected.
key -> (en, fr, ar). "Other" lets the user type a name."""
from .models import Transaction

OTHER = "__other__"

BILLS = {
    "rent": ("Shop rent", "Loyer du magasin", "كراء المحل"),
    "supplier": ("Supplier", "Fournisseur", "الممون"),
    "wholesaler": ("Wholesaler", "Grossiste", "تاجر الجملة"),
    "salaries": ("Salaries", "Salaires", "الأجور"),
    "electricity": ("Electricity and gas", "Électricité et gaz", "الكهرباء والغاز"),
    "water": ("Water", "Eau", "الماء"),
    "phone": ("Phone and internet", "Téléphone et internet", "الهاتف والانترنت"),
    "tax": ("Taxes (IFU)", "Impôts (IFU)", "الضرائب (IFU)"),
    "social": ("Social security (CNAS / CASNOS)", "Sécurité sociale (CNAS / CASNOS)", "الضمان الاجتماعي (CNAS / CASNOS)"),
    "loan": ("Loan repayment", "Remboursement de crédit", "تسديد قرض"),
    "insurance": ("Insurance", "Assurance", "التأمين"),
    "transport": ("Transport and delivery", "Transport et livraison", "النقل والتوصيل"),
    "repair": ("Repairs and maintenance", "Réparations et entretien", "التصليح والصيانة"),
    "equipment": ("Equipment", "Équipement", "التجهيزات"),
    "packaging": ("Bags and packaging", "Sacs et emballages", "الأكياس والتغليف"),
    "accountant": ("Accountant", "Comptable", "المحاسب"),
    "advertising": ("Advertising", "Publicité", "الإشهار"),
    "owner": ("Owner withdrawal", "Retrait du propriétaire", "سحب صاحب المحل"),
}
INCOME = {
    "credit": ("Customer on credit", "Client à crédit", "زبون بالدين"),
    "order": ("Customer order", "Commande client", "طلبية زبون"),
    "canteen": ("School or company order", "Commande école ou entreprise", "طلبية مدرسة أو شركة"),
    "refund": ("Supplier refund", "Remboursement fournisseur", "استرجاع من الممون"),
    "loan_in": ("Loan received", "Crédit reçu", "قرض مستلم"),
    "owner_in": ("Money added by the owner", "Apport du propriétaire", "مال يضيفه صاحب المحل"),
}


def label(names, key, lang="en"):
    return names[key][{"en": 0, "fr": 1, "ar": 2}.get(lang, 0)]


def options(names, lang="en"):
    """[(key, name in the language)] for a dropdown."""
    return [(k, label(names, k, lang)) for k in names]


def shop_names(shop, type_):
    """Names this shop already used. Choosing the same name lets the model use its past delays."""
    return sorted(set(Transaction.objects.filter(shop=shop, type=type_).values_list("what", flat=True)))
