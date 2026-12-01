# SPDX-License-Identifier: GPL-3.0-only
"""Validate the repository's community files and Markdown links."""

import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = (
    "README.md", "CONTRIBUTING.md", "SECURITY.md", "CODE_OF_CONDUCT.md",
    "GOVERNANCE.md", "SUPPORT.md", "THIRD_PARTY_NOTICES.md", "TRADEMARKS.md",
    "LICENSE", "DCO", ".github/CODEOWNERS", ".github/dependabot.yml",
    ".github/pull_request_template.md", ".github/ISSUE_TEMPLATE/config.yml",
    ".github/ISSUE_TEMPLATE/bug_report.yml", ".github/ISSUE_TEMPLATE/feature_request.yml",
    "docs/adr/README.md", "docs/policies/engineering.md",
)


def main():
    errors = []
    for name in REQUIRED:
        path = ROOT / name
        if not path.is_file() or path.is_symlink() or not path.stat().st_size:
            errors.append(f"{name}: required regular file is missing or empty")
    if errors:
        sys.exit("\n".join(errors))

    if (ROOT / ".github/CODEOWNERS").read_text(encoding="utf-8").split() != [
        "*", "@hugo2006alm",
    ]:
        errors.append("CODEOWNERS must assign all paths to the founder")

    for path in ROOT.rglob("*.md"):
        relative = path.relative_to(ROOT)
        if ".git" in relative.parts:
            continue
        if path.is_symlink():
            errors.append(f"{relative}: Markdown files must not be symlinks")
            continue
        raw = path.read_bytes()
        body = raw.decode("utf-8")
        if not raw.endswith(b"\n") or b"\r" in raw or body.startswith("\ufeff"):
            errors.append(f"{relative}: use UTF-8 without BOM and LF with a final newline")
        if not re.search(r"^#{1,2} \S", body, re.MULTILINE):
            errors.append(f"{relative}: missing document heading")
        for match in re.finditer(r"\[[^\]\n]+\]\(([^)\s]+)\)", body):
            link = urlsplit(match[1])
            if not link.scheme and not link.netloc and link.path:
                target = (path.parent / unquote(link.path)).resolve()
                if not target.is_relative_to(ROOT) or not target.exists():
                    errors.append(f"{relative}: broken or out-of-repository link {match[1]}")

    if errors:
        sys.exit("\n".join(errors))
    print("Repository policy and Markdown checks passed.")


if __name__ == "__main__":
    main()
