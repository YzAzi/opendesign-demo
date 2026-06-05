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

## GitHub PR Demo

After publishing this repository to GitHub, push all branches:

```bash
git push -u origin main
git push -u origin demo/drift-magic-link
git push -u origin demo/fix-magic-link
```

Then create two pull requests:

1. `demo/drift-magic-link` -> `main`
   - Expected result: OpenDesign check fails.
   - The PR comment should show partial or missing `REQ-002` acceptance criteria.
   - The `Owners to Review` section should mention the auth owner.

2. `demo/fix-magic-link` -> `demo/drift-magic-link`
   - Expected result: OpenDesign check passes.
   - The PR comment should show all `REQ-002` acceptance criteria as covered.

Before publishing, replace `@your-github-handle` in `opendesign/ownership.yaml` and `opendesign/index.yaml` with your actual GitHub handle or team.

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
