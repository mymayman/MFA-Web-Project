
# MFA Web Project - Project Context

## 1. Project Information
Project: Multi-Factor Authentication for Web Applications

Purpose:
Research, implement and evaluate password-based
authentication combined with TOTP.

## 2. Main Objectives
- Implement user registration and login.
- Securely store password hashes.
- Implement TOTP enrollment with QR codes.
- Verify time-based OTP codes.
- Manage authenticated sessions.
- Evaluate authentication security.

## 3. Technology Stack
Backend: Python Flask, serving frontend and authentication API from one origin
Frontend: HTML5, CSS3 and vanilla JavaScript (approved frontend scope)
Database: SQLite, authentication schema version 3
Version Control: Git and GitHub
Development Environment: Windows 10, VS Code

## 4. Security Requirements
- Password hashing with Argon2id.
- Secure TOTP secret storage.
- Rate limiting for authentication.
- Session management.
- Protection against brute-force attacks.
- Protection against OTP replay.
- Authentication event logging.

## 5. Architecture Decisions
### Real TOTP MFA — Sprint 3, approved 2026-11-10

- Extend the existing Flask/SQLite authentication rather than replacing it.
- Add atomic schema 2→3 migration, preserving legacy users, hashes, sessions,
  rate counters and historical phone data. Keep financial features simulated.
- Use PyOTP SHA-1 / six digits / 30 seconds, a ±1-step clock window, CSPRNG
  secrets and server-generated enrollment QR images without external services.
- Encrypt secrets using AES-256-GCM with per-encryption random nonces and
  user-bound associated data. Load a persistent key outside the repository and
  database; never silently generate a replacement or bypass MFA on key errors.
- Store pending enrollment separately from active TOTP. Password-verified MFA
  challenges remain anonymous sessions until OTP verification succeeds.
- Bind enrollment/challenges to session and account authentication version.
  Check versions under the SQLite write lock when issuing sessions; consume
  accepted time steps and challenges atomically to prevent concurrent replay.
- Enabling/disabling MFA rotates the current session/CSRF, increments the
  account authentication version and revokes prior sessions and challenges.
- Keep the existing interface; replace MFA illustration with enrollment,
  OTP login and real server status. Keep secrets/OTP/tokens out of web storage,
  URLs, logs and Git. Do not change password policy or add payment APIs.
- Enrollment and login challenges expire after five minutes; OTP must be six
  ASCII digits. Setup re-verifies the password; disable requires the password
  plus a fresh, unused OTP. Rate limits persist across challenges and workers.
- Production configuration requires MPAY_TOTP_KEY_FILE (32 raw bytes) outside
  the repository and database directory. A one-time helper creates a protected,
  exclusive key file. Never overwrite or silently regenerate an existing key.
- Startup authenticates stored active/pending ciphertext with the configured
  key; failure stops startup without downgrading MFA or deleting credentials.
- No recovery codes or lost-authenticator reset in this sprint. Wallet APIs,
  transfers, top-ups and the receive-money QR remain demonstrations.
- Validation: 147 pytest cases passed, one POSIX permission check skipped on
  Windows; Chrome password/MFA and wallet interaction regressions passed.
  Enrollment/OTP forms fit 320–1440 px. Physical Google/Microsoft Authenticator
  scanning and production HTTPS/WSGI deployment have not been verified.
- Runtime schema 2→3 migration was preceded by a SQLite backup and preserved
  all 10 users, 7 sessions and 13 rate counters, with integrity/FK checks passing.

### Reference-based visual refresh — 2026-11-06

- User approved a blue/white/lime interface based on the supplied wallet reference,
  including matching login/registration pages and responsive layouts.
- Refresh sidebar, wallet, quick actions, transaction cards and promotional UI;
  create phone/gift illustrations in CSS with existing local SVG icons.
- Keep auth fields, API calls, password rules, route guards, account-driven QR
  identity and every existing demo behavior. Keep phone registration removed
  and only one bottom text login/register switch.
- No backend, schema, financial data, dependencies or external service changes.

### Password authentication sprint — 2026-11-06 (MFA scope superseded above)

Approved scope: add Flask/SQLite password authentication to the existing
frontend without redesigning it. Do not implement TOTP or persist finances.

- Serve the existing frontend and JSON auth API from the same Flask origin.
- Use SQLite schema versioning (`PRAGMA user_version`), additive initialization,
  parameterized SQL and explicit transactions; never reset existing data.
- Hash passwords with Argon2id. Normalize account emails consistently.
- Store users, opaque server-side sessions and rate-limit counters in SQLite.
  Store only a SHA-256 digest of the random session identifier in the database.
- Rotate the session and CSRF token on login; revoke the session on logout.
  Enforce expiration, inactive-user checks and CSRF for all auth mutations.
- Keep wallet data, transfers and MFA illustration exclusively in browser memory.

Implemented details:
- Current registration policy: require 7–128 Unicode code points, at least
  one Unicode uppercase letter (Lu), one ASCII digit (0–9), and one Unicode
  punctuation/symbol (P/S). Whitespace does not count as a special character.
- Registration and account profiles no longer collect, validate or expose a
  phone number, per the user's revised scope. Identity uses unique email only.
- Return 201 for a new account and 409 with an email-conflict message. Enforce
  uniqueness in SQLite, including concurrent requests. Login failures stay generic.
- Keep schema 2's historical nullable phone column/index solely to preserve
  existing data; new accounts leave it NULL. No destructive downgrade or data
  deletion. Do not apply new complexity rules to existing logins.
- Keep only the bottom text login/register switch; remove the duplicate large
  secondary button and its divider without changing the rest of the layout.
- Users have a UUID identifier, unique normalized email, display name,
  Argon2id password hash, active flag and UTC creation timestamp.
- Email identifiers are ASCII, trimmed and case-insensitive. Passwords are
  not trimmed or normalized; registration accepts 7–128 characters
  (minimum reduced to 7 at the user's request).
- Password length is measured in Unicode code points in Python and JavaScript.
  Preserve exact input and compare confirmation without Unicode normalization.
  Reject NUL and malformed unpaired surrogates before hashing.
- Do not use native password maxlength: it counts UTF-16 units and can truncate
  valid astral characters. JavaScript enforces the 128-code-point maximum with
  setCustomValidity/reportValidity; required and other form checks remain active.
- Clear stale password/API errors on input, including corrected confirmation;
  do not log passwords or include them in validation responses.
- Argon2id uses 64 MiB, 3 iterations and parallelism 4; successful logins
  rehash passwords when the library's current parameters require it.
- Server session cookies are host-only, HttpOnly, SameSite=Lax and Secure
  for HTTPS (or when MPAY_COOKIE_SECURE=1). Raw session identifiers remain
  in HttpOnly cookies; CSRF tokens stay in JavaScript memory. Neither goes
  into localStorage, sessionStorage or URLs.
- Authenticated sessions expire after 30 minutes idle or 8 hours absolute.
  Every request with a session checks that its user is still active.
- Require session-bound CSRF tokens and same-origin requests for registration,
  login and logout. Do not enable CORS or trust forwarded IP headers by default.
- SQLite-backed atomic rate counters enforce 5 login attempts/email and
  30/IP per 15 minutes, including successful attempts; 10 registrations/IP
  per 15 minutes and 60 new anonymous sessions/IP per minute.
- Unknown/inactive accounts and incorrect passwords share one login error.
  Duplicate registration never overwrites credentials or creates a session.
- Protect both /dashboard and /api/dashboard on the server. Hash-routed
  frontend pages also check /api/auth/me before rendering protected content.
- Startup applies schema initialization atomically and idempotently. Refuse
  newer schemas or unversioned databases containing existing tables.
- Tests use temporary databases; no seeded financial records or TOTP schema.
- Keep the existing CSS and demo fixtures; add same-origin auth-client.js and
  replace only auth behavior, account text and logout controls in the UI.

### Frontend demo — 2026-11-06 (historical; auth rules above supersede it)

- Build a distinct M-PAY brand inspired by familiar e-wallet navigation,
  without copying ZaloPay graphics or using ZaloPay APIs.
- Keep the buildless frontend in `frontend/`, with six hash-routed screens:
  login, registration, wallet dashboard, transfer, history and profile/MFA.
- Keep all sample fixtures in `frontend/demo-data.js`; store session changes
  only in JavaScript memory. Reload restores the sample data.
- Do not send credentials, persist passwords, call APIs or modify databases.
- Login/registration, transfers, top-ups and MFA states are explicitly simulated.
  The QR illustration is not a valid payment QR. There is no authentication
  or authorization guarantee in this frontend demo.
- Use mobile-first layouts, desktop navigation, local inline SVG icons and
  CSS illustrations. No framework, CDN, build tool or runtime dependencies.
- A future Flask/SQLite backend remains outside the current implementation.

Any major architectural decision must be documented
before implementation.

## 6. Collaboration
ChatGPT Web:
- Architecture design
- Security analysis
- Technical review

Codex:
- Code implementation
- Debugging
- Testing
- Documentation updates

GitHub:
- Source code storage
- Version history
- Shared project documentation
