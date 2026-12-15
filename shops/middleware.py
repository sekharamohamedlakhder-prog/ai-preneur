from .words import LANGS


class LanguageMiddleware:
    """Language chosen by the user (session), else the shop's language, else English."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        lang = request.GET.get("lang")
        if lang in LANGS:
            request.session["lang"] = lang
        request.chosen_lang = request.session.get("lang")
        request.lang = request.chosen_lang or "en"
        return self.get_response(request)
