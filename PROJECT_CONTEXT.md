# M-PAY — Project Context

## Project
M-PAY — simulated e-wallet with password + TOTP multi-factor authentication.
Purpose: research and security experiments; no real money, payments, or third-party payment integrations.

## Approved Architecture — Revised 2026-11-06
- Frontend: HTML5, CSS3, vanilla JavaScript written in this repository. No React, UI framework, CDN, npm, or external service APIs.
- Backend: Python FastAPI (self-hosted application with our own routes and business logic).
- Database: SQLite + SQLAlchemy.
- Backend serves frontend files from the same origin, avoiding cross-origin auth complexity.
- Environment: Windows 10, Python 3.11+, VS Code, GitHub.
- Tests: Pytest.

Framework clarification: FastAPI and SQLAlchemy are open-source libraries installed locally, not external hosted APIs. We write authentication, wallet and transfer logic, rather than delegating to payment/authentication SaaS.

## Security Requirements
- Argon2id password hashing, encryption of TOTP secrets, no secrets in Git.
- No login-only frontend checks; MFA must be enforced server-side before authenticated session.
- Strict rate limiting and OTP replay resistance.
- HTTPS deployment, HttpOnly Secure SameSite cookies, CSRF protection for unsafe requests.
- No session token or OTP values in audit logs.
- Store simulated monetary amounts as integer units; atomic transfers and double-entry ledger with idempotency.
- Bind sensitive transaction step-up MFA to confirmed transaction content.

## Sprints
1. Foundation: FastAPI serving static HTML/CSS/JS, health endpoint, DB engine configuration, disabled auth forms and tests.
2. Argon2id password auth, TOTP QR enrollment and verification, secure sessions.
3. Simulated wallet, double-entry ledger and transaction-bound MFA.
4. Security logging, testing, experimental attack scenarios and report.

## Collaboration
ChatGPT Web: architecture and security review.
Codex VS Code: debugging, implementation and tests.
GitHub: shared code and pull request reviews.
Read AGENTS.md and TASKS.md before new work.
