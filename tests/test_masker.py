from app.masker import mask_pii, restore_pii


def test_phone_masking():
    text = "My phone number is 9876543210"

    masked, mappings = mask_pii(text)

    assert "9876543210" not in masked
    assert "<PHONE_1>" in masked
    assert mappings["<PHONE_1>"] == "9876543210"


def test_multiple_pii_masking():
    text = "My PAN is ABCDE1234F and phone is 9876543210"

    masked, mappings = mask_pii(text)

    assert "ABCDE1234F" not in masked
    assert "9876543210" not in masked
    assert len(mappings) == 2


def test_restore_pii():
    original = "My phone number is 9876543210"

    masked, mappings = mask_pii(original)
    restored = restore_pii(masked, mappings)

    assert restored == original


def test_no_pii():
    text = "Hello, how are you?"

    masked, mappings = mask_pii(text)

    assert masked == text
    assert mappings == {}