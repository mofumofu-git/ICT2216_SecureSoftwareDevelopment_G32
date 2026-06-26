import re


_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SPACES = re.compile(r"[ \t\r\n]+")


def normalize_text(value, field_name, max_length, *, multiline=False, required=True):
    text = "" if value is None else str(value)
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if _CONTROL_CHARS.search(text):
        raise ValueError(f"{field_name} contains unsupported characters.")
    if not multiline:
        text = _SPACES.sub(" ", text)
    if required and not text:
        raise ValueError(f"{field_name} is required.")
    if len(text) > max_length:
        raise ValueError(f"{field_name} must be {max_length} characters or fewer.")
    return text


def normalize_search_query(value, max_length=100):
    text = normalize_text(value, "Search query", max_length, required=False)
    return text or None
