import html
import re

BLOCK_TAGS = re.compile(r"</?(?:p|div|br|li|ul|ol|h[1-6]|tr|table)\b[^>]*>", re.IGNORECASE)
ANY_TAG = re.compile(r"<[^>]+>")


def html_to_text(value: str | None) -> str:
    """Plain text from job HTML (Greenhouse sends it HTML-escaped)."""

    if not value:
        return ""

    # unescape first, escaped html (&lt;p&gt;) only shows its tags after this
    text = html.unescape(value)
    text = BLOCK_TAGS.sub("\n", text)
    text = ANY_TAG.sub("", text)
    text = html.unescape(text)

    lines = [" ".join(line.split()) for line in text.splitlines()]

    return "\n".join(line for line in lines if line)


def matches_query(query: str, *texts: str | None) -> bool:
    """Every word of the query must appear somewhere in the texts."""

    words = query.lower().split()

    if not words:
        return True

    haystack = " ".join(text for text in texts if text).lower()

    return all(word in haystack for word in words)
