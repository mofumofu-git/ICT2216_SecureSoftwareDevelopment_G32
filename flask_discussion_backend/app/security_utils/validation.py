import re


_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SPACES = re.compile(r"[ \t\r\n]+")
_PASSWORD_COMPLEXITY = re.compile(
    r"(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9\s])[^\x00-\x1f\x7f]+"
)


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


def sql_like_contains(value):
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def normalize_email(value, max_length=120):
    email = normalize_text(value, "Email", max_length).lower()
    if "@" not in email or email.startswith("@") or email.endswith("@"):
        raise ValueError("Please enter a valid email address.")
    return email


def validate_password(password, *, min_length=8, max_length=64):
    if not password:
        raise ValueError("Password is required.")
    if len(password) < min_length:
        raise ValueError(f"Password must be at least {min_length} characters.")
    if len(password) > max_length:
        raise ValueError(f"Password must be {max_length} characters or fewer.")
    if _CONTROL_CHARS.search(password):
        raise ValueError("Password contains unsupported characters.")
    if _PASSWORD_COMPLEXITY.fullmatch(password) is None:
        raise ValueError(
            "Password must include at least one uppercase letter, one lowercase letter, "
            "one number, and one special character."
        )
