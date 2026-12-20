
# MFA Web Project - Task Tracker

## Completed
- [x] Install Git
- [x] Connect VS Code to GitHub
- [x] Create GitHub repository
- [x] Configure Codex
- [x] Create AGENTS.md
- [x] Build six M-PAY frontend demo screens using HTML/CSS/vanilla JavaScript
- [x] Add responsive mobile and desktop navigation with original M-PAY branding
- [x] Centralize mock data; simulate transfers, top-ups and MFA in memory only
- [x] Add transaction search/filter, details and demo CSV export
- [x] Document local frontend startup and integration limitations
- [x] Verify six screens in Chrome at 320/390/768/1024/1440 px without overflow
- [x] Verify form validation, simulated balance updates, filters, CSV and MFA UI
- [x] Verify direct HTML startup, reload reset and no external page requests

## Password Authentication Sprint — Completed
- [x] Select HTML/CSS/JavaScript, Flask and SQLite for the authentication sprint
- [x] Define same-origin architecture and versioned authentication schema
- [x] Implement validated registration, normalized email and duplicate prevention
- [x] Implement Argon2id password login with generic failure responses
- [x] Implement server-side sessions, rotation, expiration and logout revocation
- [x] Add CSRF protection and persistent account/IP rate limits
- [x] Connect existing UI to auth API; protect dashboard without redesigning CSS
- [x] Pass 40 backend security tests; previous Chrome integration at 320–1440 px
- [x] Reduce registration password minimum to 7 characters; verify 6/7 and 128 boundaries
- [x] Diagnose stale 15-character API validation from old Flask processes; restart only verified M-PAY instances
- [x] Align Unicode code-point validation, exact confirmation and error clearing without truncation
- [x] Pass 56 backend tests and Chrome password regressions (14/15/128/129, Unicode, stale errors)
- [x] Require uppercase, ASCII digit and special character on registration only
- [x] Add required phone input, Vietnamese normalization and unique email/phone constraints
- [x] Add atomic schema 1→2 migration preserving legacy accounts, hashes and sessions
- [x] Pass 79 backend tests, including duplicate races and legacy weak-password login
- [x] Verify Chrome complexity/duplicate errors and phone profile; migrate local website with backup and preserve all existing users/sessions
- [x] Remove phone collection/validation/account display per revised request; preserve historical stored data
- [x] Remove duplicate large login/register switch and retain only the bottom text link
- [x] Pass 70 backend tests and Chrome checks for registration without phone and a single bottom auth switch
- [x] Restart verified stale Flask on port 5000; live registration without phone returns 201, login/logout return 200 and profile omits phone
- [x] Use authenticated account name/avatar in personal receive/QR dialog; verify both entry points and reload in Chrome

## Reference Interface Refresh — Completed
- [x] Match the supplied blue/white/lime wallet direction with compact navigation and CSS phone/gift artwork
- [x] Restyle login/registration and shared transfer/history/security components without changing behavior
- [x] Verify six screens at 320/390/600/768/1024/1440 px with no horizontal overflow
- [x] Verify auth/password regressions, personal QR, wallet actions, CSV, MFA illustration, reset and logout in Chrome
- [x] Rename Tổng quan to Trang chủ; show outgoing amounts in red and darken gray-blue UI text by approximately 30%; verify desktop/mobile rendering

## Sprint 3 — Real TOTP MFA — Completed 2026-11-10
- [x] Review and approve additive schema 3, external-key encryption and anonymous MFA challenges
- [x] Implement PyOTP SHA-1 / 6 digits / 30 seconds with server-generated Authenticator enrollment QR
- [x] Encrypt active and pending secrets using AES-256-GCM with user-bound AAD and an external persistent key
- [x] Add one-time protected key creation; refuse missing/invalid/wrong keys without downgrading MFA
- [x] Add atomic, idempotent schema 1→2→3 migration preserving users, hashes, historical phone data, sessions and counters
- [x] Implement setup, confirm, verify, status, disable, challenge status and cancellation APIs with CSRF
- [x] Keep pending sessions anonymous; rotate session/CSRF only after OTP succeeds
- [x] Enforce challenge expiry, account/IP/challenge limits, reauthentication and atomic OTP replay prevention
- [x] Revoke prior sessions/challenges when MFA changes; prevent concurrent password-login bypass with auth_version
- [x] Replace browser-only MFA and hardcoded OTP; retain wallet UI and all financial simulations
- [x] Pass 147 pytest tests; skip 1 Unix permission test on Windows
- [x] Pass Chrome password regressions and MFA enrollment/login/reload/disable/route guard checks
- [x] Verify enrollment QR and OTP forms at 320/390/768/1440 px without horizontal overflow
- [x] Verify demo top-up, transfer, balance, history filters/search/details/CSV, receive QR and reset preserving MFA
- [x] Back up and migrate runtime SQLite 2→3; preserve all 10 users, 7 sessions and 13 rate counters; pass integrity/FK checks
- [x] Verify live Flask on port 5000 serves current assets and rejects unauthenticated protected APIs
- [x] Update README.md and PROJECT_CONTEXT.md with configuration, security decisions and remaining limitations

## VS Code F5 Launch — Completed 2026-11-11
- [x] Add .vscode/launch.json using backend/.venv/Scripts/python.exe and Flask app:create_app from backend
- [x] Reuse the external MFA key path without storing key material or enabling the Werkzeug debugger/reloader
- [x] Validate JSON, installed debugpy configuration fields, interpreter and browser URL without starting the factory or accessing SQLite

## CSRF HTTP 500 Diagnosis — 2026-11-11
- [x] Reproduce GET /api/auth/csrf HTTP 500 with Flask test client and a temporary schema 3 database; identify auth.py:97 inserting six values into eight auth_sessions columns
- [x] Inspect runtime SQLite metadata read-only: schema 3, integrity and foreign-key checks pass; all 6 temporary-database migration tests pass
- [x] Confirm existing valid sessions return 200, replacement sessions fail, and rate limiting returns 429; report the explicit-column INSERT proposal without changing application source or runtime data
- [x] Fix explicit-column session INSERTs and reconcile auth.py with the existing MFA helpers, transaction arguments, account-version checks and anonymous login challenge flow
- [x] Restore registration validation/status behavior and allow CSRF-protected logout of pending MFA challenges
- [x] Pass 152 pytest cases (1 Windows/POSIX skip), including 5 new CSRF regression cases; pass both Chrome password and MFA suites on temporary databases
- [x] Back up runtime SQLite, restart the verified stale Flask process on port 5000 with the existing external key, verify live CSRF 200/login rejection 401/CSRF rejection 403, and confirm users, MFA credentials and prior sessions are preserved

## Pending
- [ ] Implement security logging
- [ ] Perform security testing
- [ ] Verify QR enrollment with Google Authenticator and Microsoft Authenticator on physical devices
- [ ] Design recovery codes and a secure lost-authenticator recovery process
- [ ] Validate production HTTPS/WSGI and trusted proxy configuration
- [ ] Prepare project demonstration

## Current Task
Sprint 3 complete: registration/password authentication and real TOTP MFA use
Flask/SQLite schema 3. Read README.md for persistent external-key configuration.
Wallet balances, transfers, top-ups, transaction history and receive-money QR
remain browser-only demonstrations; financial persistence is outside scope.
Physical Authenticator compatibility and production deployment are not yet verified.

## Notes
Update this file after completing each task.
