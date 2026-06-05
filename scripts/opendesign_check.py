#!/usr/bin/env python3
"""Validate OpenDesign files and produce a lightweight drift report.

This script is intentionally dependency-free so it can run in local projects and
GitHub Actions without installing a package. It validates the required
OpenDesign file shapes, extracts acceptance criteria from REQ files, and scans
related files for conservative evidence.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


REQ_ID_RE = re.compile(r"^REQ-\d{3}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
WORD_RE = re.compile(r"[A-Za-z0-9_\-\u4e00-\u9fff]+")
GITHUB_MENTION_RE = re.compile(r"@[A-Za-z0-9][A-Za-z0-9-]*(?:/[A-Za-z0-9._-]+)?")
VALID_STATUSES = {"Draft", "Confirmed", "In-Progress", "Done", "Deprecated"}
VALID_PRIORITIES = {"P0", "P1", "P2", "P3"}
TEXT_EXTENSIONS = {
    ".c",
    ".cc",
    ".css",
    ".go",
    ".h",
    ".html",
    ".java",
    ".js",
    ".json",
    ".jsx",
    ".kt",
    ".md",
    ".py",
    ".rb",
    ".rs",
    ".sh",
    ".sql",
    ".swift",
    ".toml",
    ".ts",
    ".tsx",
    ".txt",
    ".yaml",
    ".yml",
}


@dataclass
class Requirement:
    path: Path
    frontmatter: dict[str, object]
    body: str
    acceptance_criteria: list[str]

    @property
    def req_id(self) -> str:
        return str(self.frontmatter.get("id", self.path.stem))

    @property
    def title(self) -> str:
        return str(self.frontmatter.get("title", "Untitled"))

    @property
    def status(self) -> str:
        return str(self.frontmatter.get("status", "Unknown"))

    @property
    def module(self) -> str:
        return str(self.frontmatter.get("module", "Unknown"))

    @property
    def related_files(self) -> list[str]:
        value = self.frontmatter.get("related_files", [])
        return [str(item) for item in value] if isinstance(value, list) else []


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate OpenDesign requirements and report acceptance-criteria drift."
    )
    parser.add_argument(
        "--root",
        default=".",
        help="Project root containing opendesign/ (default: current directory).",
    )
    parser.add_argument(
        "--scope",
        default=None,
        help="Optional REQ ID, module name, or path substring to check.",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional Markdown report path.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero for missing or partial acceptance-criteria coverage.",
    )
    return parser.parse_args()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def parse_scalar(raw: str) -> object:
    value = raw.strip()
    if value in {"null", "None", "~"}:
        return None
    if value == "true":
        return True
    if value == "false":
        return False
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [parse_scalar(part) for part in inner.split(",")]
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, object], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, text

    frontmatter: dict[str, object] = {}
    lines = text[4:end].splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.strip() or line.lstrip().startswith("#"):
            index += 1
            continue
        if ":" not in line:
            index += 1
            continue

        key, raw_value = line.split(":", 1)
        key = key.strip()
        raw_value = raw_value.strip()
        if raw_value:
            frontmatter[key] = parse_scalar(raw_value)
            index += 1
            continue

        items: list[object] = []
        index += 1
        while index < len(lines):
            item_line = lines[index]
            stripped = item_line.strip()
            if not stripped:
                index += 1
                continue
            if not item_line.startswith((" ", "\t")) or ":" in item_line and not stripped.startswith("-"):
                break
            if stripped.startswith("-"):
                items.append(parse_scalar(stripped[1:].strip()))
            index += 1
        frontmatter[key] = items

    return frontmatter, text[end + 5 :]


def extract_acceptance_criteria(body: str) -> list[str]:
    lines = body.splitlines()
    in_section = False
    criteria: list[str] = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## "):
            heading = stripped.lower()
            in_section = "acceptance criteria" in heading or "验收标准" in heading
            continue
        if not in_section:
            continue
        if stripped.startswith(("- ", "* ")):
            criteria.append(stripped[2:].strip())
        elif re.match(r"^\d+\.\s+", stripped):
            criteria.append(re.sub(r"^\d+\.\s+", "", stripped).strip())

    return [item for item in criteria if item]


def load_requirements(requirements_dir: Path) -> list[Requirement]:
    reqs: list[Requirement] = []
    for path in sorted(requirements_dir.glob("REQ-*.md")):
        frontmatter, body = parse_frontmatter(read_text(path))
        reqs.append(
            Requirement(
                path=path,
                frontmatter=frontmatter,
                body=body,
                acceptance_criteria=extract_acceptance_criteria(body),
            )
        )
    return reqs


def validate_requirement(req: Requirement, root: Path) -> list[str]:
    errors: list[str] = []
    required = [
        "id",
        "title",
        "status",
        "priority",
        "module",
        "created",
        "updated",
        "depends_on",
        "related_files",
        "owner_override",
    ]
    for key in required:
        if key not in req.frontmatter:
            errors.append(f"{req.path.relative_to(root)} missing frontmatter field: {key}")

    req_id = req.frontmatter.get("id")
    if not isinstance(req_id, str) or not REQ_ID_RE.match(req_id):
        errors.append(f"{req.path.relative_to(root)} has invalid id: {req_id!r}")

    status = req.frontmatter.get("status")
    if status not in VALID_STATUSES:
        errors.append(f"{req.path.relative_to(root)} has invalid status: {status!r}")

    priority = req.frontmatter.get("priority")
    if priority not in VALID_PRIORITIES:
        errors.append(f"{req.path.relative_to(root)} has invalid priority: {priority!r}")

    for key in ("created", "updated"):
        value = req.frontmatter.get(key)
        if not isinstance(value, str) or not DATE_RE.match(value):
            errors.append(f"{req.path.relative_to(root)} has invalid {key}: {value!r}")

    for key in ("depends_on", "related_files"):
        value = req.frontmatter.get(key)
        if not isinstance(value, list):
            errors.append(f"{req.path.relative_to(root)} field {key} must be a list")

    for dep in req.frontmatter.get("depends_on", []):
        if not isinstance(dep, str) or not REQ_ID_RE.match(dep):
            errors.append(f"{req.path.relative_to(root)} has invalid dependency: {dep!r}")

    if not req.acceptance_criteria:
        errors.append(f"{req.path.relative_to(root)} has no acceptance criteria")

    return errors


def validate_context(context_path: Path, root: Path) -> list[str]:
    if not context_path.exists():
        return [f"{context_path.relative_to(root)} is missing"]
    try:
        data = json.loads(read_text(context_path))
    except json.JSONDecodeError as exc:
        return [f"{context_path.relative_to(root)} is invalid JSON: {exc}"]

    errors: list[str] = []
    for key in ("must_read", "may_need", "do_not_read_by_default"):
        if not isinstance(data.get(key), list):
            errors.append(f"{context_path.relative_to(root)} field {key} must be a list")
    for key in ("affected_requirements",):
        value = data.get(key, [])
        if value is not None and not isinstance(value, list):
            errors.append(f"{context_path.relative_to(root)} field {key} must be a list")
    return errors


def is_probably_text(path: Path) -> bool:
    return path.suffix.lower() in TEXT_EXTENSIONS


def expand_related_files(root: Path, patterns: Iterable[str]) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()
    for pattern in patterns:
        candidate = root / pattern
        matches: list[Path]
        if any(char in pattern for char in "*?[]"):
            matches = [path for path in root.glob(pattern) if path.is_file()]
        elif candidate.is_dir():
            matches = [path for path in candidate.rglob("*") if path.is_file()]
        elif candidate.is_file():
            matches = [candidate]
        else:
            matches = []

        for path in matches:
            resolved = path.resolve()
            if resolved not in seen and is_probably_text(path):
                seen.add(resolved)
                files.append(path)
    return sorted(files)


def evidence_terms(text: str) -> list[str]:
    terms = []
    for term in WORD_RE.findall(text.lower()):
        if len(term) < 3:
            continue
        if term in {"the", "and", "for", "with", "when", "then", "shall", "should", "must"}:
            continue
        terms.append(term)
    return terms[:12]


def scan_for_evidence(root: Path, ac: str, files: list[Path]) -> tuple[str, str, str]:
    if not files:
        return (
            "needs-confirmation",
            "No related_files resolved to readable text files.",
            "Add related_files or confirm manually.",
        )

    terms = evidence_terms(ac)
    if not terms:
        return ("needs-confirmation", "Acceptance criterion has too few searchable terms.", "Rewrite AC more concretely.")

    best_score = 0
    best_path: Path | None = None
    best_line = 0
    for path in files:
        try:
            lines = read_text(path).splitlines()
        except OSError:
            continue
        for line_no, line in enumerate(lines, start=1):
            lower = line.lower()
            score = sum(1 for term in terms if term in lower or fnmatch.fnmatch(lower, f"*{term}*"))
            if score > best_score:
                best_score = score
                best_path = path
                best_line = line_no

    threshold = 3 if len(terms) >= 5 else max(1, len(terms) // 2)
    if best_path is None or best_score == 0:
        return ("missing", f"Searched {len(files)} related file(s); no matching terms found.", "Implement or link evidence.")
    best_ref = best_path.relative_to(root) if best_path.is_relative_to(root) else best_path
    if best_score >= threshold:
        return ("covered", f"{best_ref}:{best_line} matched {best_score}/{len(terms)} key terms.", "-")
    return (
        "partial",
        f"{best_ref}:{best_line} matched only {best_score}/{len(terms)} key terms.",
        "Review implementation or improve related_files.",
    )


def filter_requirements(reqs: list[Requirement], scope: str | None) -> list[Requirement]:
    active = [req for req in reqs if req.status != "Deprecated"]
    if not scope:
        return active
    return [
        req
        for req in active
        if scope == req.req_id
        or scope == req.module
        or scope in str(req.path)
        or any(scope in item for item in req.related_files)
    ]


def extract_mentions(text: str) -> list[str]:
    return GITHUB_MENTION_RE.findall(text)


def load_ownership_mentions(opendesign_dir: Path) -> dict[str, set[str]]:
    ownership_path = opendesign_dir / "ownership.yaml"
    if not ownership_path.exists():
        return {}

    mentions_by_module: dict[str, set[str]] = {}
    current_module: str | None = None
    for raw_line in read_text(ownership_path).splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue

        indent = len(raw_line) - len(raw_line.lstrip(" "))
        stripped = raw_line.strip()
        if indent == 0 and ":" in stripped:
            key, value = stripped.split(":", 1)
            current_module = key.strip()
            mentions = extract_mentions(value)
            if mentions:
                mentions_by_module.setdefault(current_module, set()).update(mentions)
            continue

        if current_module:
            mentions = extract_mentions(stripped)
            if mentions:
                mentions_by_module.setdefault(current_module, set()).update(mentions)

    return mentions_by_module


def normalize_codeowners_pattern(pattern: str) -> str:
    normalized = pattern.strip()
    if normalized.startswith("/"):
        normalized = normalized[1:]
    if normalized.endswith("/"):
        normalized = f"{normalized}**"
    return normalized


def codeowners_pattern_matches(pattern: str, candidate: str) -> bool:
    normalized = normalize_codeowners_pattern(pattern)
    candidate = candidate.lstrip("/")
    if not normalized:
        return False
    if fnmatch.fnmatch(candidate, normalized):
        return True
    if "/" not in normalized and fnmatch.fnmatch(Path(candidate).name, normalized):
        return True
    return False


def load_codeowners_entries(root: Path) -> list[tuple[str, set[str]]]:
    candidates = [
        root / ".github/CODEOWNERS",
        root / "CODEOWNERS",
        root / "docs/CODEOWNERS",
    ]
    codeowners_path = next((path for path in candidates if path.exists()), None)
    if not codeowners_path:
        return []

    entries: list[tuple[str, set[str]]] = []
    for raw_line in read_text(codeowners_path).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        mentions = {part for part in parts[1:] if GITHUB_MENTION_RE.fullmatch(part)}
        if mentions:
            entries.append((parts[0], mentions))
    return entries


def codeowner_mentions_for_req(root: Path, req: Requirement, entries: list[tuple[str, set[str]]]) -> set[str]:
    candidates = [str(req.path.relative_to(root))]
    candidates.extend(req.related_files)
    mentions: set[str] = set()
    for pattern, owners in entries:
        if any(codeowners_pattern_matches(pattern, candidate) for candidate in candidates):
            mentions.update(owners)
    return mentions


def owner_rows(root: Path, opendesign_dir: Path, reqs: list[Requirement]) -> list[tuple[str, list[str], list[str]]]:
    ownership_mentions = load_ownership_mentions(opendesign_dir)
    codeowners_entries = load_codeowners_entries(root)
    rows: dict[str, tuple[set[str], set[str]]] = {}

    for req in reqs:
        req_ids, mentions = rows.setdefault(req.module, (set(), set()))
        req_ids.add(req.req_id)
        mentions.update(ownership_mentions.get(req.module, set()))
        mentions.update(codeowner_mentions_for_req(root, req, codeowners_entries))

    return [
        (module, sorted(req_ids), sorted(mentions))
        for module, (req_ids, mentions) in sorted(rows.items())
    ]


def build_report(root: Path, opendesign_dir: Path, reqs: list[Requirement], validation_errors: list[str]) -> tuple[str, bool]:
    lines: list[str] = ["# OpenDesign Check Report", ""]
    if validation_errors:
        lines.extend(["## Schema Validation", ""])
        for error in validation_errors:
            lines.append(f"- ERROR: {error}")
        lines.append("")

    total_ac = 0
    counts = {"covered": 0, "partial": 0, "missing": 0, "needs-confirmation": 0}
    req_sections: list[str] = []

    for req in reqs:
        req_sections.extend(
            [
                f"## {req.req_id}: {req.title}",
                "",
                f"Status: {req.status} | Module: {req.module} | Source: `{req.path.relative_to(root)}`",
                "",
            ]
        )
        files = expand_related_files(root, req.related_files)
        if not req.acceptance_criteria:
            req_sections.extend(["No acceptance criteria found.", ""])
            continue
        req_sections.append("| AC | Status | Evidence | Missing Items |")
        req_sections.append("|----|--------|----------|---------------|")
        for index, ac in enumerate(req.acceptance_criteria, start=1):
            status, evidence, missing = scan_for_evidence(root, ac, files)
            counts[status] += 1
            total_ac += 1
            req_sections.append(
                f"| AC-{index}: {ac} | {status} | {evidence} | {missing} |"
            )
        req_sections.append("")

    lines.extend(
        [
            "## Summary",
            "",
            f"- Requirements checked: {len(reqs)}",
            f"- Acceptance criteria checked: {total_ac}",
            f"- Covered: {counts['covered']}",
            f"- Partial: {counts['partial']}",
            f"- Missing: {counts['missing']}",
            f"- Needs confirmation: {counts['needs-confirmation']}",
            "",
        ]
    )

    owner_section = owner_rows(root, opendesign_dir, reqs)
    if owner_section:
        lines.extend(["## Owners to Review", ""])
        for module, req_ids, mentions in owner_section:
            req_list = ", ".join(req_ids)
            owner_list = ", ".join(mentions) if mentions else "_No GitHub owner mention configured_"
            lines.append(f"- {module}: {owner_list} ({req_list})")
        lines.append("")
        if any(not mentions for _, _, mentions in owner_section):
            lines.extend(
                [
                    "Add GitHub handles to `opendesign/ownership.yaml` or `.github/CODEOWNERS` to notify owners in PR comments.",
                    "",
                ]
            )

    lines.extend(req_sections)
    failed = bool(validation_errors or counts["missing"] or counts["partial"])
    return "\n".join(lines).rstrip() + "\n", failed


def main() -> int:
    args = parse_args()
    root = Path(args.root).resolve()
    opendesign_dir = root / "opendesign"
    requirements_dir = opendesign_dir / "requirements"
    validation_errors: list[str] = []

    if not opendesign_dir.is_dir():
        print(f"OpenDesign directory not found: {opendesign_dir}", file=sys.stderr)
        return 2
    if not (opendesign_dir / "index.yaml").exists():
        validation_errors.append("opendesign/index.yaml is missing")
    if not requirements_dir.is_dir():
        validation_errors.append("opendesign/requirements/ is missing")
        reqs: list[Requirement] = []
    else:
        reqs = load_requirements(requirements_dir)
    validation_errors.extend(validate_context(opendesign_dir / "context/current.json", root))

    for req in reqs:
        validation_errors.extend(validate_requirement(req, root))

    scoped_reqs = filter_requirements(reqs, args.scope)
    report, failed = build_report(root, opendesign_dir, scoped_reqs, validation_errors)

    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report, encoding="utf-8")
    print(report)

    if validation_errors:
        return 1
    if args.strict and failed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
