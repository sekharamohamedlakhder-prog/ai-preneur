from django import template
from django.utils.safestring import mark_safe

from model import sentences as texts
from backend.words import HELP, word

register = template.Library()


def _lang(context):
    return context.get("lang", "en")


@register.simple_tag(takes_context=True)
def w(context, text):
    """Interface word in the page language: {% w "Bills and payments" %}"""
    return word(text, _lang(context))


@register.simple_tag(takes_context=True)
def da(context, value, sign=False):
    shop = context.get("shop")
    s = texts.money(value, shop.currency if shop else "DA")
    if sign and value is not None and float(value) > 0:
        s = "+" + s
    return s


@register.simple_tag(takes_context=True)
def day(context, iso):
    return texts.day(iso, _lang(context))


@register.simple_tag(takes_context=True)
def monthname(context, key):
    return texts.month(key, _lang(context))


@register.simple_tag(takes_context=True)
def cat(context, c):
    return texts.cat(c, _lang(context))


@register.simple_tag(takes_context=True)
def usual(context, p):
    return texts.usual_text(p, _lang(context))


@register.simple_tag(takes_context=True)
def every(context, r):
    return texts.interval_text(r, _lang(context))


@register.simple_tag(takes_context=True)
def help(context, key):
    """A small "?" that shows the meaning of a word."""
    lang = _lang(context)
    h = HELP.get(key)
    if not h:
        return ""
    txt = h.get(lang) or h["en"]
    return mark_safe(f'<button type="button" class="q" aria-label="{_esc(txt)}" data-tip="{_esc(txt)}">?</button>')


@register.simple_tag
def widthpct(v, rows):
    """Bar width in % of the biggest value of rows (list of {"v": ...})."""
    mx = max([abs(float(r["v"] or 0)) for r in rows] + [1])
    return max(2, round(abs(float(v or 0)) / mx * 100))


def _esc(s):
    return (str(s).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;"))


@register.filter
def pct(x, digits=0):
    if x is None:
        return "-"
    v = float(x) * 100
    return f"{v:.{int(digits)}f}%"


@register.filter
def pct100(x, digits=0):
    if x is None:
        return "-"
    return f"{float(x):.{int(digits)}f}%"


@register.filter
def absval(x):
    return abs(float(x)) if x is not None else x


@register.filter
def get(d, k):
    try:
        return d.get(k) if hasattr(d, "get") else d[k]
    except (KeyError, IndexError, TypeError):
        return None
