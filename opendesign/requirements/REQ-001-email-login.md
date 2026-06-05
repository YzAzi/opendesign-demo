---
id: REQ-001
title: "Email login"
status: Confirmed
priority: P1
module: auth
created: 2026-06-05
updated: 2026-06-05
depends_on: []
related_files:
  - src/auth/login.py
  - tests/auth/test_login.py
owner_override: null
---

# REQ-001: Email login

Users can sign in with an email address and password.

## Acceptance Criteria

- The login service validates email and password before creating a session.
- Invalid credentials return an authentication error.
