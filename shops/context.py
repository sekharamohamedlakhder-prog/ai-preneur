def ui(request):
    lang = getattr(request, "lang", "en")
    return {"lang": lang, "dir": "rtl" if lang == "ar" else "ltr"}
