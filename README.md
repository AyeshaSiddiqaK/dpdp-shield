# DPDP Shield

Privacy protection middleware for applications that use Large Language Models (LLMs).

DPDP Shield detects and masks sensitive personal information before messages are sent to an LLM provider. It also provides purpose-based consent checks, audit logging, and user-data erasure functionality.

## Features

- Detects Aadhaar numbers, PAN numbers, phone numbers, UPI IDs, and bank account numbers.
- Masks detected personal information before LLM processing.
- Supports a simulated mock LLM provider.
- Supports OpenAI integration.
- Records consent by user and processing purpose.
- Blocks requests without active consent.
- Maintains metadata-based audit logs.
- Supports consent withdrawal.
- Provides an administrative user-data erasure endpoint.
- Protects administrative endpoints using API-key authentication.

## Architecture

Client → FastAPI → Consent Verification → PII Detection → Masking → LLM Provider

The application also includes:

- SQLAlchemy for database operations.
- SQLite for local persistence.
- Audit logging for request outcomes.
- An erasure module for consent and audit records.

## Technology Stack

- Python 3.12
- FastAPI
- SQLAlchemy
- SQLite
- Pydantic
- Presidio packages were initially considered; the current detector uses custom regular expressions.
- pytest
- OpenAI API (optional)

## Project Structure

```text
dpdp-shield/
├── app/
│   ├── main.py
│   ├── detector.py
│   ├── masker.py
│   ├── proxy.py
│   ├── audit.py
│   ├── erasure.py
│   └── consent/
│       ├── database.py
│       ├── models.py
│       └── manager.py
├── tests/
│   ├── test_app.py
│   ├── test_masker.py
│   ├── generate_dataset.py
│   ├── evaluate_detector.py
│   └── tanglish_dataset.csv
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Setup

Clone the repository and enter the project directory.

Create a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create your environment file:

```bash
cp .env.example .env
```

Configure the admin API key in `.env`.

For local development, use:

```env
LLM_PROVIDER=mock
ADMIN_API_KEY=your-development-secret
```

## Run

```bash
python -m uvicorn app.main:app --reload
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

## Run Tests

```bash
pytest -v
```

## Detector Evaluation

Generate the synthetic dataset:

```bash
python tests/generate_dataset.py
```

Run the evaluator:

```bash
python tests/evaluate_detector.py
```

### Current Synthetic Evaluation Results

| Metric | Result |
|---|---:|
| Precision | 100% |
| Recall | 100% |
| F1 Score | 100% |
| False Positives | 0 |
| False Negatives | 0 |
| Negative-message specificity | 100% |

Dataset composition:

- 300 single-PII messages
- 100 negative messages
- 50 mixed-PII messages
- 450 messages total

These results apply only to the generated synthetic dataset. They do not establish real-world detection accuracy.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Application information |
| GET | `/health` | Health check |
| POST | `/mask` | Mask detected PII, if enabled in the current application |
| POST | `/consent/grant` | Grant consent |
| GET | `/consent/check/{user_id}` | Check consent |
| POST | `/consent/withdraw` | Withdraw consent |
| POST | `/chat` | Process an LLM request |
| GET | `/audit/{user_id}` | Retrieve audit logs |
| DELETE | `/erase/{user_id}` | Erase local user records |

Administrative endpoints require the `X-Admin-Key` header.

Consult `/docs` for exact request and response schemas.

## Security and Limitations

This project is an educational privacy-engineering prototype, not a legal compliance certification.

- User authentication is not fully implemented. The `/chat` endpoint currently trusts the submitted user ID.
- Administrative API-key authentication is not a substitute for individual user authentication.
- The detector uses pattern matching and contextual rules; it does not validate the authenticity of identifiers.
- Synthetic evaluation results may not represent real-world performance.
- Erasure currently targets local consent and audit records. It does not erase external provider logs, backups, or other independent storage systems.
- SQLite is intended for local development.
- Production deployment requires stronger authentication, authorization, key management, monitoring, and database controls.

## Future Improvements

- Individual user authentication and authorization.
- Improved contextual PII detection.
- Larger, independently reviewed evaluation datasets.
- Automated integration and security testing.
- Production-grade database and deployment architecture.
- More comprehensive data-erasure workflows.

## License

To be decided.
```
