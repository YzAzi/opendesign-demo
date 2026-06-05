# OpenDesign Demo

This repository demonstrates the OpenDesign loop:

```text
requirement change -> impact analysis -> drift check -> PR owner notification
```

The app is intentionally small: an auth module with email/password login. The point is to show how OpenDesign keeps requirements, code, tests, and pull requests aligned as product requirements change.

## Demo Branches

- `main`: baseline email login requirement is implemented and the OpenDesign check passes.
- `demo/drift-magic-link`: a magic-link login requirement is added, but code is not updated yet. The OpenDesign check should fail and the PR comment should mention the auth owner.
- `demo/fix-magic-link`: magic-link login is implemented and tested. The OpenDesign check should pass.

## Run Locally

```bash
python3 scripts/opendesign_check.py --root . --strict
python3 -m unittest discover
```

## What To Look For

On pull requests, `.github/workflows/opendesign-check.yml` runs the OpenDesign checker and publishes a PR comment with:

- acceptance-criteria coverage summary
- `Owners to Review`
- missing or partial requirement evidence
- a workflow artifact containing the full report

## OpenDesign Files

```text
opendesign/
├── index.yaml
├── ownership.yaml
├── prd.md
├── context/current.json
├── modules/auth.md
├── requirements/
│   └── REQ-001-email-login.md
└── changes/
```

This demo uses only GitHub owner mentions. It does not create Linear or Jira tasks.
