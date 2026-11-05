
# MFA Web Project - Agent Instructions

## Project Overview
Build a secure web application with multi-factor authentication
using passwords and Time-based One-Time Passwords (TOTP).

## Agent Responsibilities
- Read PROJECT_CONTEXT.md before implementing features.
- Read TASKS.md to understand current progress.
- Explain important technical decisions in Vietnamese.
- Follow the existing project architecture.
- Do not modify unrelated files.
- Ask for approval before major changes.

## Development Workflow
1. Analyze the requested task.
2. Inspect relevant source files.
3. Propose an implementation plan.
4. Implement the approved changes.
5. Run relevant tests.
6. Report results and modified files.
7. Update TASKS.md after completing the task.

## Security Requirements
- Follow OWASP security recommendations.
- Hash passwords using Argon2id or a suitable secure alternative.
- Never store passwords in plaintext.
- Protect TOTP secrets.
- Implement rate limiting for login and OTP verification.
- Validate all user input.
- Never expose secrets in logs or GitHub.
- Do not commit .env files or credentials.

## Collaboration
- ChatGPT Web: architecture, research and security review.
- Codex VS Code: implementation, debugging and testing.
- GitHub: shared source code and project documentation.
- Record important architectural decisions in PROJECT_CONTEXT.md.
