# CHG-2026-06-05: Magic-link login

## Summary

Add passwordless magic-link login to the auth module.

## Before

The product only supports email/password login through `REQ-001`.

## After

The product also supports one-time magic-link login through `REQ-002`.

## Impact Analysis

Affected requirements:

- `REQ-002`: new magic-link login requirement

Affected module:

- `auth`

Affected files:

- `src/auth/login.py`
- `tests/auth/test_login.py`

Owner to review:

- `@your-github-handle`

Expected drift in this branch:

- `REQ-002` is documented but not implemented yet.
- OpenDesign check should report missing or partial AC coverage.
