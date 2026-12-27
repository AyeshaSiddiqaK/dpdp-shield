# DPDP Shield

Privacy-protection middleware for applications that use Large Language Models (LLMs).

DPDP Shield acts as a proxy between an application and an LLM provider. It detects and masks selected Indian personal identifiers before sending prompts to a provider, checks purpose-based consent, masks provider responses, and maintains metadata-based audit logs.

**Status:** Educational security-engineering prototype.

## Features

- Detects Aadhaar, PAN, Indian phone numbers, UPI IDs, and bank account numbers.
- Masks detected PII before sending prompts to an LLM provider.
- Scans and masks provider responses before returning them.
- Supports a simulated mock provider and optional OpenAI integration.
- Implements purpose-based consent grant, status, history, and withdrawal.
- Authenticates users with individual API keys.
- Supports user API-key rotation and administrative key revocation.
- Stores API-key hashes rather than raw keys.
- Records metadata-based audit logs without storing raw prompts.
- Supports administrative user-data erasure.
- Provides audit-log retention management.
- Applies request-size limits and rate limiting.
- Uses Alembic for database schema migrations.
- Includes automated tests and synthetic PII detector evaluation.
- Supports Docker deployment with persistent SQLite storage.

## Architecture

```text
Client Application
       |
       v
FastAPI Authentication
       |
       v
Purpose-Based Consent Check
       |
       v
PII Detection
       |
       v
Input Masking
       |
       v
LLM Provider (Mock / OpenAI)
       |
       v
Response PII Detection
       |
       v
Response Masking
       |
       v
Metadata Audit Logging
       |
       v
Client Application
```

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.12 |
| API framework | FastAPI |
| Validation | Pydantic |
| Database | SQLite |
| ORM | SQLAlchemy |
| Schema migrations | Alembic |
| Authentication | Random API keys and SHA-256 hashes |
| PII detection | Custom regular expressions and contextual rules |
| LLM integration | OpenAI Python SDK |
| Testing | pytest |
| Deployment | Docker and Docker Compose |

## Project Structure

```text
dpdp-shield/
├── app/
│   ├── main.py
│   ├── auth.py
│   ├── audit.py
│   ├── detector.py
│   ├── masker.py
│   ├── proxy.py
│   ├── erasure.py
│   ├── rate_limit.py
│   ├── request_limits.py
│   └── retention.py
├── app/consent/
│   ├── database.py
│   ├── models.py
│   └── manager.py
├── migrations/
│   ├── env.py
│   └── versions/
├── tests/
│   ├── test_app.py
│   ├── test_masker.py
│   ├── test_middleware.py
│   ├── test_proxy.py
│   ├── test_proxy_reliability.py
│   ├── test_retention.py
│   ├── generate_dataset.py
│   ├── evaluate_detector.py
│   └── tanglish_dataset.csv
├── Dockerfile
├── compose.yaml
├── .dockerignore
├── .env.example
├── .gitignore
├── alembic.ini
├── requirements.txt
├── README.md
└── SECURITY.md
```

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/AyeshaSiddiqaK/dpdp-shield.git
cd dpdp-shield
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Set a strong, randomly generated `ADMIN_API_KEY` in `.env`.

The default provider is:

```env
LLM_PROVIDER=mock
```

The mock provider does not require an external LLM API key.

### 5. Initialize the database

For a new database:

```bash
python -m alembic upgrade head
```

For an existing database already stamped with the initial migration, verify its revision:

```bash
python -m alembic current
```

Do not run an initial migration against an existing, unstamped database containing application tables without first reviewing the migration state and creating a backup.

### 6. Start the application

```bash
python -m uvicorn app.main:app --reload
```

API documentation:

- Swagger UI: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

## Environment Variables

| Variable | Purpose |
|---|---|
| `LLM_PROVIDER` | Selects `mock` or `openai` |
| `ADMIN_API_KEY` | Protects administrative endpoints |
| `DATABASE_URL` | Database connection string |
| `OPENAI_API_KEY` | Optional OpenAI API key |
| `OPENAI_MODEL` | OpenAI model selection |
| `LLM_TIMEOUT_SECONDS` | Provider request timeout |
| `MAX_REQUEST_BODY_BYTES` | Maximum request body size |
| `RATE_LIMIT_USER` | Per-user request limit |
| `RATE_LIMIT_IP` | Per-IP request limit |
| `AUDIT_RETENTION_DAYS` | Audit log retention period |

See `.env.example` for the default configuration.

## Authentication

DPDP Shield uses two API-key types.

**User API key**

- Created through the administrative user-registration endpoint.
- Supplied through the `X-User-Key` header.
- Used for chat and self-service consent operations.
- Can be rotated by its owner.
- Can be revoked by an administrator.

**Admin API key**

- Configured using `ADMIN_API_KEY`.
- Supplied through the `X-Admin-Key` header.
- Used for administrative operations.

Raw user API keys are returned during registration or rotation and should be saved securely. Only their hashes are stored by the application.

## API Endpoints

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/` | Public | Application information |
| GET | `/health` | Public | Health check |
| POST | `/users/register` | Admin | Register a user and create an API key |
| POST | `/users/rotate-key` | User | Rotate the authenticated user's API key |
| DELETE | `/users/{user_id}/key` | Admin | Revoke a user's API key |
| POST | `/consent/grant` | User | Grant purpose-based consent |
| GET | `/consent/status` | User | Check consent status |
| GET | `/consent/history` | User | Retrieve consent history |
| POST | `/consent/withdraw` | User | Withdraw consent |
| POST | `/chat` | User | Process an LLM request |
| GET | `/audit/{user_id}` | Admin | Retrieve audit logs |
| DELETE | `/erase/{user_id}` | Admin | Erase local user records |
| POST | `/maintenance/purge-audit-logs` | Admin | Purge expired audit logs |

Use `/docs` for exact request and response schemas.

## Docker Deployment

Docker and Docker Compose are supported.

Create the environment file:

```bash
cp .env.example .env
```

Configure a strong `ADMIN_API_KEY`.

Build and start:

```bash
docker compose up --build -d
```

Check container status:

```bash
docker compose ps
```

View logs:

```bash
docker compose logs -f
```

Check application health:

```bash
curl http://localhost:8000/health
```

Stop the application:

```bash
docker compose down
```

Docker Compose uses a persistent named volume for SQLite data. Stopping the container does not remove this volume.

**Warning:** `docker compose down -v` removes the named database volume and its data.

The container runs one Uvicorn worker because the current rate limiter stores counters in process memory. This implementation is not suitable for multi-worker or multi-replica rate-limit enforcement.

## Database Migrations

Alembic manages database schema changes.

Check the current migration:

```bash
python -m alembic current
```

Generate a migration after modifying database models:

```bash
python -m alembic revision --autogenerate -m "describe schema change"
```

Review the generated migration before applying it.

Apply migrations:

```bash
python -m alembic upgrade head
```

## Automated Tests

Run the complete test suite:

```bash
pytest -v
```

The current test suite contains 39 passing tests.

## Synthetic Detector Evaluation

Generate the synthetic dataset:

```bash
python tests/generate_dataset.py
```

Run the evaluator:

```bash
python tests/evaluate_detector.py
```

### Current evaluation results

| Metric | Result |
|---|---:|
| Precision | 100% |
| Recall | 100% |
| F1 score | 100% |
| False positives | 0 |
| False negatives | 0 |
| Negative-message specificity | 100% |

Dataset composition:

- 300 single-PII messages
- 100 negative messages
- 50 mixed-PII messages
- 450 total synthetic messages

These results describe performance on a generated synthetic dataset only. They do not establish real-world detection accuracy or guarantee detection of every sensitive identifier.

## Security and Limitations

DPDP Shield is an educational privacy-engineering prototype. It is not a legal compliance certification or a production security guarantee.

Known limitations include:

- Regex-based detection cannot guarantee identification of every PII format.
- Synthetic evaluation results may not represent real-world performance.
- Rate limiting is process-local.
- Audit retention purging requires an administrative request.
- Erasure covers configured local database records, not external provider logs, backups, or independent storage systems.
- SQLite is intended for this prototype's lightweight deployment.
- Production use requires additional operational, security, and legal review.

See [SECURITY.md](SECURITY.md) for the security review and threat model.

## License

To be decided.