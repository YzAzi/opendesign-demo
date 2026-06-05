---
id: REQ-002
title: "Magic-link login"
status: Confirmed
priority: P1
module: auth
created: 2026-06-05
updated: 2026-06-05
depends_on:
  - REQ-001
related_files:
  - src/auth/login.py
  - tests/auth/test_login.py
owner_override: null
---

# REQ-002: Magic-link login

Users can request a one-time magic link for passwordless sign-in.

## Acceptance Criteria

- The magic link service creates a one-time token for a valid email address.
- The magic link service rejects invalid email addresses before creating a token.
- The magic link verifier consumes a valid token and creates a session.
- Reusing the same magic link token returns an authentication error.
