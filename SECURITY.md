# Security Review and Threat Model

## Scope

This document describes the security controls and residual risks identified in the DPDP Shield source code.

It is a code-level review of an educational prototype. It is not a penetration test, formal security audit, or legal compliance assessment.

## System Overview

DPDP Shield is a privacy middleware proxy that sits between a client application and an LLM provider.

Its security-relevant processing flow is:

1. Authenticate the user API key.
2. Verify consent for the requested processing purpose.
3. Detect and mask supported PII in the incoming prompt.
4. Send the masked prompt to the configured provider.
5. Detect and mask supported PII in the provider response.
6. Record metadata about the request outcome.

## Existing Security Controls

### Authentication and API Keys

- User API keys are generated using `secrets.token_urlsafe(32)`.
- Only SHA-256 hashes of user API keys are stored.
- Hashing is appropriate here because the keys are randomly generated, high-entropy tokens rather than human-created passwords.
- Administrative key comparisons use `secrets.compare_digest`.
- User identity is derived from the authenticated API key rather than a client-supplied user ID.
- Users can rotate their API keys.
- Administrators can revoke user API keys.

### Consent Management

- Consent is associated with an authenticated user and a processing purpose.
- Chat requests require active consent for the requested purpose.
- Users can grant, inspect, and withdraw their own consent through authenticated endpoints.
- Requests without the required active consent are blocked before provider processing.

This demonstrates purpose-based consent enforcement in the prototype. It does not independently establish that a notice is legally sufficient or that consent meets every applicable legal requirement.

### PII Protection

- Incoming prompts are scanned for supported Indian personal identifiers.
- Detected values are masked before provider processing.
- Provider responses are scanned and masked before being returned.
- Detection currently uses custom regular expressions and contextual rules.

### Audit Logging

- Audit records capture metadata such as user, purpose, action, status, PII count, and timestamp.
- Raw prompts and detected identifier values are not intentionally stored in audit records.
- Provider errors are handled without logging raw prompt content or raw exception messages.

### Request Protection

- Request-body size limits are implemented.
- Per-user and per-IP rate limits are implemented.
- Provider calls have configurable timeouts.
- Provider failures are mapped to controlled API errors.
- Audit-log retention can be manually purged by an administrator.

### Database Management

- SQLAlchemy manages database operations.
- Alembic manages schema migrations.
- Erasure operations delete local consent, audit, and credential records within a database transaction.

## Threat Model and Residual Risks

### 1. Regex-Based PII Detection

**Risk:** False positives and false negatives.

The detector identifies patterns and contextual clues, not the authenticity of identifiers.

Potential failure cases include:

- Unusual formatting.
- Unlabelled bank-account numbers.
- Unexpected punctuation or spacing.
- Multilingual variations.
- Identifier formats not covered by existing patterns.

**Mitigation:**

- Expand independently labelled evaluation datasets.
- Add adversarial and edge-case tests.
- Measure precision and recall separately for each identifier category.
- Consider additional detection approaches where justified.

### 2. Process-Local Rate Limiting

**Risk:** Rate-limit counters are maintained in application memory.

Multiple workers or replicas maintain separate counters, so limits are not enforced globally.

**Mitigation:**

- Keep the current deployment to one worker.
- Use a shared atomic store such as Redis before introducing multiple workers or replicas.
- Configure trusted proxy handling carefully.
- Do not trust arbitrary client-supplied forwarding headers.

### 3. Manual Audit Retention

**Risk:** Expired audit records remain in the database until the purge operation is executed.

**Mitigation:**

- Introduce a scheduled retention job.
- Monitor purge execution.
- Define and document retention requirements.
- Test deletion and restoration procedures.

### 4. Limited Erasure Scope

**Risk:** Local database erasure does not guarantee deletion from every system that may have processed or retained information.

The current erasure operation targets local consent, audit, and credential records.

It does not automatically erase:

- External LLM provider records.
- Database backups.
- Exported files.
- Independent application logs.
- Other external storage systems.

**Mitigation:**

- Maintain a complete data inventory.
- Document external processors and storage dependencies.
- Define deletion workflows for every relevant system.
- Test deletion behavior and backup-retention policies.

### 5. Consent Experience

**Risk:** Technical consent recording does not automatically demonstrate informed or legally valid consent.

The application supports authenticated consent grant and withdrawal, but the client application must provide an appropriate notice and user experience.

**Mitigation:**

- Present clear, purpose-specific notices.
- Record appropriate notice versions.
- Ensure consent actions are explicit.
- Review the implementation against applicable legal requirements.

### 6. Database and Deployment Security

**Risk:** SQLite and a single-container deployment provide limited operational capabilities.

**Mitigation:**

- Use an appropriately managed database for larger deployments.
- Restrict database access.
- Protect backups.
- Evaluate encryption-at-rest requirements.
- Test backup restoration and deletion procedures.
- Review migration changes before applying them.

### 7. Secrets and Transport Security

**Risk:** Compromised API keys or insecure transport can expose application access.

**Mitigation:**

- Never commit `.env` files.
- Use a secret manager in hosted environments.
- Generate strong administrative secrets.
- Rotate compromised keys.
- Restrict administrative access.
- Terminate HTTPS at a correctly configured trusted edge.
- Avoid logging raw credentials.

### 8. External LLM Provider Processing

**Risk:** Masking reduces the amount of personal information sent to a provider, but cannot guarantee that all sensitive information is removed.

Provider-side retention and processing are outside the application's direct control.

**Mitigation:**

- Review provider data-handling policies.
- Configure provider retention settings where available.
- Avoid sending real personal information during development.
- Document external processing dependencies.

## Production Readiness Checklist

Before any production deployment:

- [ ] Conduct an independent security review and penetration test.
- [ ] Review the consent notice and processing purposes.
- [ ] Evaluate detection against independently labelled representative data.
- [ ] Introduce shared rate limiting before scaling workers or replicas.
- [ ] Automate and monitor audit retention.
- [ ] Document complete data-erasure dependencies.
- [ ] Establish database backup, restoration, and access-control procedures.
- [ ] Implement production secret management and key rotation.
- [ ] Configure HTTPS and trusted proxy handling.
- [ ] Add monitoring, alerting, and incident-response procedures.
- [ ] Review applicable legal requirements with qualified professionals.

## Safe Development Defaults

Use:

```env
LLM_PROVIDER=mock
```

during development.

Use synthetic test values only. Do not enter real Aadhaar, PAN, bank account, UPI, phone, or other sensitive personal information into test prompts.

## Conclusion

DPDP Shield demonstrates several practical privacy-engineering concepts:

- API-key authentication.
- Purpose-based consent enforcement.
- PII detection and masking.
- Provider request protection.
- Metadata-based audit logging.
- Local data erasure.
- Database migrations.
- Request protection and automated testing.

It remains an educational prototype with known limitations. Its current implementation and synthetic evaluation results should not be interpreted as proof of production security or legal compliance.