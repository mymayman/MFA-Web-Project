# M-PAY — Project Context

## 1. Project Information
Project: M-PAY — Simulated E-Wallet with Multi-Factor Authentication
Purpose: Research, implement and evaluate password-based authentication combined with TOTP in a simulated financial application.
Scope: Educational project using fictional balances only; no real payments or banking integrations.

## 2. Main Objectives
- Registration and password login with Argon2id hashes.
- TOTP enrollment, verification, and secure secret storage.
- Secure authenticated sessions and step-up authorization for transfers.
- Simulated wallets, atomic ledger transactions, audit logs.
- Controlled security experiments and reporting.

## 3. Technology Stack — Approved 2026-11-06
Frontend: React + Vite
Backend: Python FastAPI
Database: SQLite + SQLAlchemy
Testing: Pytest, frontend build validation
Environment: Windows 10, VS Code, GitHub

## 4. Security Architecture
- Never use plaintext passwords or fake authentication.
- Enforce MFA server-side before full session authentication.
- Argon2id for passwords; encrypt TOTP secrets with a deployment secret held outside Git.
- Rate-limit password and OTP verification; protect against TOTP replay.
- Use HTTPS in deployment, secure HttpOnly SameSite cookies and CSRF protection for state-changing browser requests.
- Financial amounts stored as integer minor units; use atomic database transactions and idempotency for transfers.
- Ledger entries and authorization checks are mandatory before enabling money movement.
- Audit actions without logging passwords, OTP codes, TOTP secrets or session tokens.
- No real funds, banking services or financial credentials.

## 5. Development Phases
Sprint 1: frontend/backend scaffold, health API and database connection only. Authentication forms must remain disabled until backend authentication is secure.
Sprint 2: registration, password verification, TOTP enrollment and challenge, secure sessions.
Sprint 3: simulated wallet and ledger transfers with transaction-bound step-up authorization.
Sprint 4: security monitoring, testing and demonstration.

## 6. Collaboration
ChatGPT Web: architecture, security design and review.
Codex VS Code: coding, debugging, tests.
GitHub: shared source code, version tracking and review through pull requests.
Read AGENTS.md and TASKS.md before implementing features.
