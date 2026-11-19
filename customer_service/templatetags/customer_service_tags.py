"""Small template helpers for accessible form fields and dates."""
from django import template
from django.utils import timezone

register = template.Library()


@register.filter
def lv_widget(bound_field):
    """Render a widget with aria links to its hint and error, and error styling."""
    attrs = {}
    described = []
    if bound_field.help_text:
        described.append(f"{bound_field.auto_id}_hint")
    if bound_field.errors:
        described.append(f"{bound_field.auto_id}_error")
        attrs["aria-invalid"] = "true"
        css = bound_field.field.widget.attrs.get("class", "")
        attrs["class"] = f"{css} lv-input-error".strip()
    if described:
        attrs["aria-describedby"] = " ".join(described)
    return bound_field.as_widget(attrs=attrs)


@register.filter
def days_since(value):
    """'today', 'yesterday' or 'N days ago' (Toronto calendar days)."""
    if not value:
        return ""
    days = (timezone.localdate() - timezone.localtime(value).date()).days
    if days <= 0:
        return "today"
    if days == 1:
        return "yesterday"
    return f"{days} days ago"


@register.filter
def filesize(num):
    num = int(num or 0)
    if num < 1024 * 1024:
        return f"{max(1, num // 1024)} KB"
    return f"{num / (1024 * 1024):.1f} MB"
