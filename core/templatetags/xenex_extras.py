from django import template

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
