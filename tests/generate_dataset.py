import csv
import json
import random
from pathlib import Path

random.seed(42)

OUTPUT = Path(__file__).resolve().parent / "tanglish_dataset.csv"

VALUES = {
    "AADHAAR": [
        "4829 1736 5014",
        "6382-1947-2056",
        "729184635012",
    ],
    "PAN": [
        "ABCDE1234F",
        "FGHIJ5678K",
        "LMNOP9012Q",
    ],
    "PHONE": [
        "9876543210",
        "8765432109",
        "+91 9123456789",
    ],
    "UPI": [
        "arun123@okaxis",
        "meena.pay@ybl",
        "kumar@paytm",
    ],
    "BANK_ACCOUNT": [
        "123456789012",
        "987654321098",
        "456789123456",
    ],
}

TEMPLATES = {
    "AADHAAR": [
        "Enoda Aadhaar number {value}, please check pannunga.",
        "My Aadhaar ID {value} inga irukku.",
        "Verification ku {value} use pannunga.",
    ],
    "PAN": [
        "En PAN card number {value} dhaan.",
        "Tax purpose ku PAN {value} use pannunga.",
        "My PAN number is {value}.",
    ],
    "PHONE": [
        "Call me at {value} please.",
        "En mobile number {value}, contact pannunga.",
        "WhatsApp la {value} message pannunga.",
    ],
    "UPI": [
        "Payment {value} ku send pannunga.",
        "En UPI ID {value} dhaan.",
        "Transfer amount to {value}.",
    ],
    "BANK_ACCOUNT": [
        "My account number is {value}.",
        "Bank account number {value} use pannunga.",
        "Money transfer panna account no {value}.",
    ],
}

NEGATIVE_MESSAGES = [
    "Today is 24 December 2026.",
    "My order number is 123456.",
    "The product costs 1500 rupees.",
    "I scored 95 marks in mathematics.",
    "The meeting starts at 10:30 AM.",
    "My employee ID is 12345678.",
    "The temperature is 32 degrees.",
    "The invoice reference is INV20261224.",
    "Please email support@example.com for help.",
    "The tracking number is 202612241234.",
    "Room number 1204 is available.",
    "The bus number is 98765.",
    "My application reference is REF123456789.",
    "The exam registration code is 456789.",
    "The website is example.org.",
]

rows = []


def add_row(message, entities):
    rows.append({
        "message": message,
        "expected_entities": json.dumps(
            entities,
            ensure_ascii=False
        )
    })


# 300 single-PII examples
for _ in range(300):
    pii_type = random.choice(list(VALUES))
    value = random.choice(VALUES[pii_type])
    template = random.choice(TEMPLATES[pii_type])

    add_row(
        template.format(value=value),
        [{"type": pii_type, "value": value}]
    )


# 100 negative examples
for index in range(100):
    message = NEGATIVE_MESSAGES[index % len(NEGATIVE_MESSAGES)]
    add_row(message, [])


# 50 mixed-PII examples
for _ in range(50):
    selected_types = random.sample(list(VALUES), k=3)

    entities = []
    parts = []

    for pii_type in selected_types:
        value = random.choice(VALUES[pii_type])
        entities.append({
            "type": pii_type,
            "value": value
        })
        parts.append(
            random.choice(TEMPLATES[pii_type]).format(value=value)
        )

    add_row(" ".join(parts), entities)


random.shuffle(rows)

with OUTPUT.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["message", "expected_entities"]
    )
    writer.writeheader()
    writer.writerows(rows)

print(f"Dataset generated: {OUTPUT}")
print(f"Total messages: {len(rows)}")
print("Positive messages: 300")
print("Negative messages: 100")
print("Mixed messages: 50")