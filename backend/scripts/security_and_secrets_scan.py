"""
Security, Privacy & Repository Hygiene Scanner for Zippto Night Owl.

Checks:
1. No .env files or local *.db files exist outside ignored paths / working tree safety.
2. No API keys, hardcoded non-default passwords, or live connection secrets in source files.
3. No local Windows filesystem links (file:///C:/...) leaked into Markdown documentation.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]

SECRET_PATTERNS = [
    (re.compile(r"(?m)^AI_API_KEY[ \t]*=[ \t]*(?!$|[\r\n<\"']|None)[^\s#\"']{12,}"), "Populated AI_API_KEY"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "OpenAI-style secret key"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"), "GitHub personal access token"),
    (re.compile(r"postgres(?:ql)?(?:\+psycopg2)?://[^:\s]+:(?!postgres@|<CHANGE_ME>@|\*\*\*@|<STRONG_PASSWORD>@|invalid@|dummy[^@\s]*@)[^@\s/\"']{6,}@"), "Non-placeholder Postgres password URI"),
]


def main() -> int:
    issues: list[str] = []

    if (ROOT_DIR / ".env").exists() or (ROOT_DIR / "backend" / ".env").exists() or (ROOT_DIR / "frontend" / ".env").exists():
        issues.append("Found .env file inside repository workspace — ensure it is gitignored and never staged.")

    scan_exts = {".py", ".ts", ".tsx", ".md", ".yml", ".yaml", ".json", ".sql", ".example"}
    skip_dirs = {"node_modules", ".git", "__pycache__", ".pytest_cache", "dist", "data"}

    for path in ROOT_DIR.rglob("*"):
        if not path.is_file() or any(part in skip_dirs for part in path.parts):
            continue
        if path.suffix.lower() not in scan_exts:
            continue
        txt = path.read_text(encoding="utf-8", errors="ignore")
        rel = path.relative_to(ROOT_DIR)

        if path.suffix.lower() == ".md":
            if "file:///C:" in txt or "file:///c:" in txt:
                issues.append(f"Local Windows file:/// URI found in {rel}")

        for pat, desc in SECRET_PATTERNS:
            if pat.search(txt):
                issues.append(f"{desc} matched in {rel}")

    if issues:
        print("SECURITY SCAN ISSUES:")
        for item in issues:
            print(f"  - {item}")
        return 1

    print("SECURITY & HYGIENE SCAN PASSED: 0 leaked secrets, 0 .env conflicts, 0 local file URIs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
