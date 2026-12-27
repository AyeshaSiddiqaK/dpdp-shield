import re

PATTERNS = {
    "AADHAAR": re.compile(
        r"(?<!\d)(?:\d{4}[\s-]?){2}\d{4}(?!\d)"
    ),

    "PAN": re.compile(
        r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
        re.IGNORECASE
    ),

    "PHONE": re.compile(
        r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"
    ),

    "UPI": re.compile(
        r"\b[a-zA-Z0-9._-]+@[a-zA-Z]{2,}\b"
    ),

    "BANK_ACCOUNT": re.compile(
        r"\b(?:account|a/c)\s*(?:number|no\.?)?\s*"
        r"(?:is|:|=|-)?\s*(\d{9,18})\b",
        re.IGNORECASE
    )
}

# Standard email pattern.
EMAIL_PATTERN = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    re.IGNORECASE
)

# Contexts where a 12-digit number is more likely
# to be a reference number than an Aadhaar candidate.
NON_AADHAAR_CONTEXT = re.compile(
    r"\b(?:tracking|track|reference|ref|order|invoice|"
    r"ticket|transaction|application)\s*"
    r"(?:number|no\.?|id|#)?\s*(?:is|:|=|-)?\s*$",
    re.IGNORECASE
)


def detect_pii(text: str):
    findings = []

    # Identify email ranges so they are not mistaken for UPI IDs.
    email_ranges = [
        match.span()
        for match in EMAIL_PATTERN.finditer(text)
    ]

    # Detect bank accounts first.
    bank_ranges = []

    for match in PATTERNS["BANK_ACCOUNT"].finditer(text):
        start, end = match.span(1)

        findings.append({
            "type": "BANK_ACCOUNT",
            "start": start,
            "end": end,
            "value": text[start:end]
        })

        bank_ranges.append((start, end))

    for entity_type, pattern in PATTERNS.items():

        if entity_type == "BANK_ACCOUNT":
            continue

        for match in pattern.finditer(text):
            start, end = match.span()

            # Prevent Aadhaar/bank account overlap.
            if entity_type == "AADHAAR":
                overlaps_bank = any(
                    start < bank_end and end > bank_start
                    for bank_start, bank_end in bank_ranges
                )

                if overlaps_bank:
                    continue

                # Avoid numbers explicitly labelled as
                # tracking, order or reference numbers.
                context = text[max(0, start - 50):start]

                if NON_AADHAAR_CONTEXT.search(context):
                    continue

            # Prevent ordinary email addresses from
            # being classified as UPI IDs.
            if entity_type == "UPI":
                overlaps_email = any(
                    start < email_end and end > email_start
                    for email_start, email_end in email_ranges
                )

                if overlaps_email:
                    continue

            findings.append({
                "type": entity_type,
                "start": start,
                "end": end,
                "value": text[start:end]
            })

    findings.sort(key=lambda item: item["start"])

    return findings