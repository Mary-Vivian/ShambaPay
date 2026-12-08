"""SMS wording in each farmer's language. Swahili wording should be checked by a
native speaker before production; keep messages short (one or two SMS parts)."""

LANGUAGES = [("en", "English"), ("sw", "Kiswahili")]

TEMPLATES = {
    "delivery_receipt": {
        "en": "{sig} receipt {no} {when}: {produce}, {kg} kg x {price} = {amount}. Payable after approval.",
        "sw": "{sig} risiti {no} {when}: {produce}, kilo {kg} x {price} = {amount}. Italipwa baada ya kuidhinishwa.",
    },
    "delivery_void": {
        "en": "{sig}: receipt {no} was cancelled. Reason: {reason}",
        "sw": "{sig}: risiti {no} imefutwa. Sababu: {reason}",
    },
    "delivery_adjustment": {
        "en": "{sig}: correction on {no}: {kg} kg, {amount}. Reason: {reason}",
        "sw": "{sig}: marekebisho ya risiti {no}: kilo {kg}, {amount}. Sababu: {reason}",
    },
    "payment_statement": {
        "en": "{sig}: {amount} paid to M-Pesa {phone}, ref {ref}. To {date}: produce {credits}, deductions {deductions}. Balance now {balance}.",
        "sw": "{sig}: {amount} zimetumwa M-Pesa {phone}, kumb. {ref}. Hadi {date}: mazao {credits}, makato {deductions}. Salio sasa {balance}.",
    },
    "portal_otp": {
        "en": "{sig} statement code: {code}. Valid {minutes} minutes. Do not share it.",
        "sw": "{sig} nambari ya kuona taarifa: {code}. Inafanya kazi dakika {minutes}. Usimpe mtu yeyote.",
    },
}


def render(key, farmer=None, language=None, **ctx):
    lang = language or getattr(farmer, "language", None) or "en"
    by_lang = TEMPLATES[key]
    return by_lang.get(lang, by_lang["en"]).format(**ctx)
