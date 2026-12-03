import re

from rest_framework import serializers

PHONE_RE = re.compile(r"^254[17]\d{8}$")


def normalize_phone(raw):
    """Accept 07XX/01XX, +2547XX, 2547XX or 7XX and return 2547XXXXXXXX / 2541XXXXXXXX."""
    digits = re.sub(r"[\s\-()+]", "", str(raw or ""))
    if digits.startswith("0") and len(digits) == 10:
        digits = "254" + digits[1:]
    elif len(digits) == 9 and digits[0] in "17":
        digits = "254" + digits
    if not PHONE_RE.match(digits):
        raise serializers.ValidationError("Enter a Kenyan mobile number in the form 2547XXXXXXXX or 2541XXXXXXXX.")
    return digits


def mask_phone(phone):
    return f"{phone[:6]}***{phone[-3:]}" if phone and len(phone) >= 9 else phone
