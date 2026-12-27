import csv
import json
from collections import defaultdict
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.detector import detect_pii

DATASET = ROOT / "tests" / "tanglish_dataset.csv"

TYPES = [
    "AADHAAR",
    "PAN",
    "PHONE",
    "UPI",
    "BANK_ACCOUNT"
]

metrics = defaultdict(lambda: {
    "tp": 0,
    "fp": 0,
    "fn": 0
})

negative_messages = 0
negative_false_positives = 0
total_messages = 0

with DATASET.open(newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)

    for row in reader:
        total_messages += 1

        expected = {
            (item["type"], item["value"])
            for item in json.loads(row["expected_entities"])
        }

        detected = {
            (item["type"], item["value"])
            for item in detect_pii(row["message"])
        }

        true_positive = expected & detected
        false_positive = detected - expected
        false_negative = expected - detected

        for pii_type, value in true_positive:
            metrics[pii_type]["tp"] += 1

        for pii_type, value in false_positive:
            metrics[pii_type]["fp"] += 1

        for pii_type, value in false_negative:
            metrics[pii_type]["fn"] += 1

        if not expected:
            negative_messages += 1

            if detected:
                negative_false_positives += 1


print("\n========== DPDP SHIELD EVALUATION ==========")
print(f"Total messages: {total_messages}")

for pii_type in TYPES:
    tp = metrics[pii_type]["tp"]
    fp = metrics[pii_type]["fp"]
    fn = metrics[pii_type]["fn"]

    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0

    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0
    )

    print(f"\n{pii_type}")
    print(f"TP: {tp}")
    print(f"FP: {fp}")
    print(f"FN: {fn}")
    print(f"Precision: {precision:.2%}")
    print(f"Recall: {recall:.2%}")
    print(f"F1: {f1:.2%}")

total_tp = sum(metrics[t]["tp"] for t in TYPES)
total_fp = sum(metrics[t]["fp"] for t in TYPES)
total_fn = sum(metrics[t]["fn"] for t in TYPES)

precision = (
    total_tp / (total_tp + total_fp)
    if total_tp + total_fp else 0
)

recall = (
    total_tp / (total_tp + total_fn)
    if total_tp + total_fn else 0
)

f1 = (
    2 * precision * recall / (precision + recall)
    if precision + recall else 0
)

print("\n========== OVERALL ==========")
print(f"TP: {total_tp}")
print(f"FP: {total_fp}")
print(f"FN: {total_fn}")
print(f"Precision: {precision:.2%}")
print(f"Recall: {recall:.2%}")
print(f"F1: {f1:.2%}")

print("\n========== NEGATIVE MESSAGES ==========")
print(f"Negative messages: {negative_messages}")
print(f"Messages with false detections: {negative_false_positives}")

specificity = (
    (negative_messages - negative_false_positives) / negative_messages
    if negative_messages else 0
)

print(f"Message-level specificity: {specificity:.2%}")
print("\n================================")