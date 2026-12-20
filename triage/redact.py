"""Mask personal numbers before anything else reads the text.

Runs first in the pipeline. Classification, outputs and logs only ever see the
masked text.
- Aadhaar numbers are fully masked.
- Phone numbers keep only their last 4 digits ("[PHONE ••••••1223]"), so an agent can
  match the number in the original email or ticket without the full number being copied around.
"""

import re

# 12 digits, optionally grouped 4-4-4 by single spaces (Aadhaar).
AADHAAR = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")
# Indian mobile: optional +91, then 10 digits starting 6-9, optionally split 5-5.
PHONE = re.compile(r"(?:\+91[\s-]?)?\b[6-9]\d{4}[\s-]?\d{5}\b")
# How a masked phone looks in the output, to read the last 4 digits back.
MASKED_PHONE = re.compile(r"\[PHONE •+(\d{4})\]")


def _mask_phone(match):
    digits = re.sub(r"\D", "", match.group(0))[-10:]
    return "[PHONE ••••••" + digits[-4:] + "]"


def redact(text):
    """Return (clean_text, found_types). found_types is a sorted list like ['aadhaar', 'phone']."""
    found = set()

    def aadhaar(_match):
        found.add("aadhaar")
        return "[AADHAAR REDACTED]"

    def phone(match):
        found.add("phone")
        return _mask_phone(match)

    # Aadhaar first: a 12-digit number must not be half-eaten by the phone pattern.
    text = AADHAAR.sub(aadhaar, text)
    text = PHONE.sub(phone, text)
    return text, sorted(found)


def phone_endings(text):
    """Last 4 digits of every masked phone in already-redacted text: ['1223']."""
    return MASKED_PHONE.findall(text)
