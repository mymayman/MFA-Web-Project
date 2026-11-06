# M-PAY — Task Tracker

## Completed
- [x] Install Git and connect VS Code to GitHub
- [x] Configure Codex and create AGENTS.md
- [x] Select M-PAY simulated e-wallet model
- [x] Approve React + Vite, FastAPI and SQLite + SQLAlchemy stack
- [x] Design baseline architecture and security boundaries

## Sprint 1 — Foundation (proposed implementation)
- [x] Add frontend source and disabled login/register screens
- [x] Add backend FastAPI health endpoint and SQLAlchemy engine configuration
- [x] Add backend smoke tests and setup instructions
- [ ] Run tests and build locally on Windows 10
- [ ] Review and merge Sprint 1 pull request

## Sprint 2 — Authentication
- [ ] Define user and MFA database models and migrations
- [ ] Add registration, Argon2id password hashing and input validation
- [ ] Implement TOTP setup and confirmation (encrypted secret)
- [ ] Implement OTP challenge, replay prevention and rate limits
- [ ] Implement server-side session completion, CSRF and logout
- [ ] Add authentication audit events and unit tests

## Sprint 3 — Wallet
- [ ] Wallet and double-entry ledger schema
- [ ] Simulated top-up and atomic peer-to-peer transfers
- [ ] Transaction-bound MFA step-up with idempotency

## Sprint 4 — Security experiments and report
- [ ] MFA bypass, brute-force, session theft and replay test cases
- [ ] Capture audit evidence and write report

## Current Task
Run Sprint 1 and verify API health, tests, and frontend build before merge.
