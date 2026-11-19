"""Server-side validators shared by forms."""
import re

from django.core.exceptions import ValidationError

# Rejects anything that looks like an HTML tag, e.g. "<b>", "</p>", "<!--", "<script".
_HTML_TAG = re.compile(r"<\s*[a-zA-Z!/?]")
_PHONE = re.compile(r"^[0-9+()\-.\s]{7,30}$")


def no_html(value):
    if value and _HTML_TAG.search(value):
        raise ValidationError("Please remove HTML tags (text in < >).", code="html")


def phone_number(value):
    if value and not _PHONE.match(value):
        raise ValidationError(
            "Use digits, spaces and + ( ) - only, at least 7 characters.", code="phone"
        )
