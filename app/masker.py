from app.detector import detect_pii


def mask_pii(text: str):

    findings = detect_pii(text)

    mappings = {}

    masked_text = text

    # Replace from right to left to preserve positions.
    findings.sort(
        key=lambda item: item["start"],
        reverse=True
    )

    counters = {}

    for item in findings:

        entity_type = item["type"]

        counters[entity_type] = counters.get(entity_type, 0) + 1

        token = f"<{entity_type}_{counters[entity_type]}>"

        original_value = item["value"]

        mappings[token] = original_value

        masked_text = (
            masked_text[:item["start"]]
            + token
            + masked_text[item["end"]:]
        )

    return masked_text, mappings


def restore_pii(text: str, mappings: dict):

    for token, original_value in mappings.items():
        text = text.replace(token, original_value)

    return text