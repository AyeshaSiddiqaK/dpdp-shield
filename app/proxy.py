import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException

from app.masker import mask_pii

import logging
logger = logging.getLogger(__name__)
# Load .env from project root
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def mock_llm(message: str):
    """
    Simulated LLM for development.
    No external API calls and no API costs.
    """

    lower_message = message.lower()

    if "pan card" in lower_message:
        answer = (
            "A PAN card is a document issued by India's "
            "Income Tax Department. PAN stands for "
            "Permanent Account Number. It is used for "
            "tax-related identification and financial transactions."
        )

    elif "aadhaar" in lower_message:
        answer = (
            "Aadhaar is an identity number issued by UIDAI "
            "in India. It is used for identity verification."
        )

    else:
        answer = (
            "This is a simulated response from DPDP Shield. "
            "Your message was processed without sending it "
            "to an external LLM provider."
        )

    return answer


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
        messages=[
            {
                "role": "user",
                "content": message
            }
        ],
        max_tokens=300
    )

    return response.choices[0].message.content or ""


def process_llm_request(user_message: str):

    # Step 1: Detect and mask sensitive information
    masked_text, mappings = mask_pii(user_message)

    # Step 2: Select provider
    provider = os.getenv(
        "LLM_PROVIDER",
        "mock"
    ).lower()

    try:

        # Step 3: Process using selected provider
        if provider == "mock":

            llm_response = mock_llm(masked_text)

        elif provider == "openai":

            llm_response = openai_llm(masked_text)

        else:

            raise HTTPException(
                status_code=400,
                detail="Unsupported LLM provider."
            )

        # Step 4: Return privacy-safe result
        return {
            "success": True,
            "provider": provider,
            "pii_detected": len(mappings),
            "pii_types": sorted(
                set(
                    token.strip("<>").rsplit("_", 1)[0]
                    for token in mappings.keys()
                )
            ),
            "masked_prompt": masked_text,
            "response": llm_response
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.error(
            "LLM provider failed: %s",
            type(e).__name__
        )

        raise HTTPException(
            status_code=502,
            detail="LLM provider failed. Please try again."
        ) from e