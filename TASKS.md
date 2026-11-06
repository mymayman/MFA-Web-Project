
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

## Pending
- [ ] Implement TOTP enrollment
- [ ] Implement TOTP verification
- [ ] Implement security logging
- [ ] Perform security testing
- [ ] Prepare project demonstration

## Current Task
Password authentication sprint complete. Review the Flask/SQLite integration
and run it locally using README.md. TOTP and financial persistence are outside
this sprint; the existing wallet and MFA illustration remain browser-only demos.

## Notes
Update this file after completing each task.
