"""PII handling: strip contact details, replace people's names with stable pseudonyms."""

import re
import string

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)")


def strip_contacts(text: str) -> str:
    return PHONE.sub("[phone removed]", EMAIL.sub("[email removed]", text))


def pseudonym_map(names: list[str]) -> dict[str, str]:
    """'Sarah Chen', 'Tom' -> {'Sarah Chen': 'Customer A', 'Sarah': 'Customer A', 'Tom': 'Customer B'}."""
    mapping: dict[str, str] = {}
    letters = iter(string.ascii_uppercase)
    for name in dict.fromkeys(n.strip() for n in names if n and len(n.strip()) > 1):
        if name in mapping:
            continue
        label = f"Customer {next(letters, 'Z')}"
        mapping[name] = label
        for part in name.split():
            if len(part) > 2 and part[0].isupper():
                mapping.setdefault(part, label)
    return mapping


def apply_pseudonyms(text: str, mapping: dict[str, str]) -> str:
    # Longest names first so "Sarah Chen" wins over "Sarah".
    for name in sorted(mapping, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(name)}\b", mapping[name], text)
    return text


def redact(text: str, mapping: dict[str, str]) -> str:
    return strip_contacts(apply_pseudonyms(text, mapping))
