# M-PAY — Task Tracker

## Completed
- [x] Install Git, set up VS Code, Codex and GitHub
- [x] Select M-PAY simulated wallet
- [x] Approve backend: Python FastAPI + SQLite/SQLAlchemy
- [x] Revise frontend: HTML/CSS/vanilla JavaScript only (no React/Node/npm)
- [x] Define same-origin application architecture
- [x] Add UI-only registration/login pages, disabled submissions
- [x] Add health endpoint, SQLite engine configuration and smoke tests
- [x] Document Windows setup

## Sprint 1 — Verify
- [ ] Fetch feature branch and run tests locally
- [ ] Open the UI at http://127.0.0.1:8000
- [ ] Review and merge PR #1

## Sprint 2 — Authentication
- [ ] User and MFA schemas
- [ ] Registration and Argon2id password verification
- [ ] TOTP QR enrollment, encrypted secret, verification, replay prevention
- [ ] Server-side sessions, cookie/CSRF protections, logout
- [ ] Rate limits, security audit events, auth integration tests

## Sprint 3 — Wallet
- [ ] Wallet schema, double-entry ledger, integer values
- [ ] Simulated top-ups and atomic peer-to-peer transfers
- [ ] Step-up MFA linked to transfer details and idempotency

## Sprint 4 — Security review
- [ ] Authentication and transaction security tests
- [ ] Controlled experiments and report

## Current Task
Run the revised foundation locally and verify frontend and backend together.
