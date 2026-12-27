# Security Review and Threat Model

## Scope

This review covers the source snapshot supplied with DPDP Shield. It is a code-level review of an educational prototype, not a penetration test, formal audit, or legal assessment.

## Existing protections observed

- User API keys are generated with `secrets.token_urlsafe(32)` and only SHA-256 hashes are stored. This is reasonable for high-entropy random tokens; password hashing algorithms are designed for low-entropy human passwords.
- Admin-key comparisons use `secrets.compare_digest`.
- `/chat` obtains the user identity from the authenticated API key rather than trusting a client-supplied user ID.
- Consent is checked for the requested purpose before provider processing.
- Input PII is masked before the provider call, and provider output is scanned/masked before it is returned.
- Audit records store metadata (user, purpose, action, status, PII count, timestamp), not the raw prompt or raw detected values.
- Provider exceptions are logged by exception class rather than logging prompt content or raw exception messages.
- Request bodies are capped, rate limits are applied, and audit retention can be manually purged.

## Findings and residual risks

### 1. Consent is not directly captured from the user — design limitation

`/consent/grant` and `/consent/withdraw` are admin-authenticated. This is useful for a prototype workflow, but it does not demonstrate a real data-principal-facing consent experience or proof of informed consent. Implement a user-facing notice and authenticated grant/withdraw flow before production use.

### 2. Rate limiting is process-local — deployment limitation

Counters live in Python memory. Multiple Uvicorn workers or replicas each maintain separate counters, so aggregate limits can be bypassed across workers. Use Redis or another shared atomic store for multi-worker deployments. Configure trusted proxy handling at the edge; do not trust arbitrary `X-Forwarded-For` values.

### 3. Audit purge is manual — operational gap

The retention endpoint deletes expired local audit rows only when called by an admin. Add a reliable scheduled job, alerting, and documented retention/deletion policy if automated retention is required.

### 4. Erasure scope is local — functional limitation

The erasure endpoint removes consent, audit, and credential rows from the configured SQLite database. It cannot erase external provider records, backups, exported files, logs, or data held by other systems. Define and test a complete data inventory and deletion workflow before making broader erasure claims.

### 5. Detector is heuristic — accuracy limitation

Regex patterns detect formats and context, not identifier authenticity. False positives and false negatives remain possible, especially for unlabelled bank-account values, multilingual variations, punctuation, and novel formats. Synthetic test performance must not be represented as real-world accuracy.

### 6. Local database and schema management — deployment limitation

SQLite with `create_all()` is suitable for a small local demo, not a production data platform. Use managed database operations, migrations, access controls, encryption-at-rest decisions, backups, and tested restoration/deletion policies.

### 7. Secrets and transport — deployment requirements

Keep `.env` out of version control, use a secret manager in hosted environments, rotate admin/provider keys, restrict admin access, and terminate HTTPS at a correctly configured trusted edge. Never return or log secrets except the one-time user API-key creation/rotation response.

## Before production

- [ ] Build an end-user consent notice and consent grant/withdrawal flow.
- [ ] Define authorization roles and protect administrative operations with stronger operational controls.
- [ ] Move rate-limit state to a shared store and configure trusted proxy IP handling.
- [ ] Schedule and monitor retention purges.
- [ ] Map all data stores, provider processing, backups, and deletion dependencies.
- [ ] Add database migrations, backup/restore tests, and access controls.
- [ ] Add TLS, secret management, monitoring, alerting, and incident response procedures.
- [ ] Test detector performance on independently labelled, representative data and document known blind spots.
- [ ] Obtain qualified legal and security review for the intended deployment and applicable requirements.

## Safe local defaults

Use `LLM_PROVIDER=mock` during development. Do not paste real Aadhaar, PAN, bank, UPI, or other sensitive personal information into test prompts. Use synthetic test values only.
