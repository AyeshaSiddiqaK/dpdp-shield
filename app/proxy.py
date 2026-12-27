import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException

from app.masker import mask_pii

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def mock_llm(message: str):
    lower_message = message.lower()

    if "pan card" in lower_message:
        return (
            "A PAN card is issued by India's Income Tax Department. "
            "PAN stands for Permanent Account Number."
        )

    if "aadhaar" in lower_message:
        return (
            "Aadhaar is an identity number issued by UIDAI in India. "
            "It is used for identity verification."
        )

    return (
        "This is a simulated response from DPDP Shield. "
        "Your message was processed without sending it "
        "to an external LLM provider."
    )


def openai_llm(message: str):
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="OpenAI API key is not configured."
        )

    from openai import OpenAI

    client = OpenAI(api_key=api_key)

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": message}],
        max_tokens=300
    )

    return response.choices[0].message.content or ""


def get_pii_types(mappings):
    return sorted({
        token.strip("<>").rsplit("_", 1)[0]
        for token in mappings.keys()
    })


def process_llm_request(user_message: str):

    # Mask sensitive data before sending it to the provider.
    masked_prompt, input_mappings = mask_pii(user_message)

    provider = os.getenv("LLM_PROVIDER", "mock").lower()

    try:
        if provider == "mock":
            raw_response = mock_llm(masked_prompt)

        elif provider == "openai":
            raw_response = openai_llm(masked_prompt)

        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported LLM provider."
            )

        # Also inspect the provider's response.
        # Never return detected sensitive values unmasked.
        masked_response, response_mappings = mask_pii(raw_response)

        return {
            "success": True,
            "provider": provider,
            "pii_detected": len(input_mappings),
            "pii_types": get_pii_types(input_mappings),
            "masked_prompt": masked_prompt,
            "response": masked_response,
            "response_pii_detected": len(response_mappings),
            "response_pii_types": get_pii_types(response_mappings)
        }

    except HTTPException:
        raise

    except Exception as error:
        logger.error(
            "LLM provider failed: %s",
            type(error).__name__
        )

        raise HTTPException(
            status_code=502,
            detail="LLM provider failed. Please try again."
        ) from error
