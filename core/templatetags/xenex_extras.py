from django import template
from django.utils.safestring import mark_safe

from core import seo

register = template.Library()


@register.filter
def index(sequence, i):
    """sequence[i], wrapping around (used to give each panel an accent colour)."""
    try:
        seq = list(sequence)
        return seq[int(i) % len(seq)] if seq else ""
    except (ValueError, TypeError):
        return ""


@register.filter
def lines(value):
    """Split a heading written as 'line one | line two' into its lines."""
    return [part.strip() for part in str(value or "").split("|") if part.strip()]


@register.filter
def hm(minutes):
    """95 -> '1h 35m'."""
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return ""
    h, m = divmod(m, 60)
    return f"{h}h {m}m" if h and m else (f"{h}h" if h else f"{m}m")


@register.simple_tag(takes_context=True)
def breadcrumb_ld(context, parent="", parent_url="", crumb=""):
    """BreadcrumbList JSON-LD for the page hero's Home > parent > crumb trail."""
    request = context.get("request")
    if request is None or not crumb:
        return ""
    trail = []
    if parent and parent_url:
        trail.append((parent, parent_url))
    trail.append((crumb, request.path))
    return mark_safe('<script type="application/ld+json">' + seo.dumps(seo.breadcrumbs(request, trail)) + "</script>")


@register.simple_tag(takes_context=True)
def schema(context, kind, obj=None):
    """JSON-LD for a service, blog post, course or the homepage FAQ."""
    request = context.get("request")
    builders = {"service": seo.service, "article": seo.article, "course": seo.course}
    if kind == "faq":
        data = seo.faq(seo.HOME_FAQ)
    elif kind in builders and obj is not None:
        data = builders[kind](request, obj)
    else:
        return ""
    return mark_safe('<script type="application/ld+json">' + seo.dumps(data) + "</script>")


@register.simple_tag
def home_faq():
    return seo.HOME_FAQ


@register.filter
def og_abs(url, root):
    """Make a static/media URL absolute for Open Graph and Twitter cards."""
    url = str(url or "").strip()
    return url if url.startswith(("http://", "https://")) else f"{root}{url}"
