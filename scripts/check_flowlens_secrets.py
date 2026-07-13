"""Scan Git-tracked text files for high-confidence credential patterns."""

from __future__ import annotations

import re
import subprocess
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
MAX_FILE_BYTES = 2 * 1024 * 1024
BINARY_SUFFIXES = {
    ".7z",
    ".avif",
    ".gif",
    ".gz",
    ".ico",
    ".jpeg",
    ".jpg",
    ".pdf",
    ".png",
    ".pyc",
    ".tar",
    ".webp",
    ".woff",
    ".woff2",
    ".zip",
}

_PATTERNS = (
    ("private-key", re.compile(r"-----BEGIN (?:EC |OPENSSH |RSA )?PRIVATE KEY-----")),
    ("openai-key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("bearer-token", re.compile(r"(?i)\bBearer\s+([A-Za-z0-9._~+/=-]{20,})\b")),
    (
        "credential-assignment",
        re.compile(
            r"(?ix)\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password)\b"
            r"\s*[:=]\s*([\"'])([A-Za-z0-9._~+/=-]{16,})\1"
        ),
    ),
)

# Exact repository-relative path and complete placeholder value pairs only.
DEFAULT_ALLOWLIST: Mapping[str, frozenset[str]] = {
    "backend/tests/test_credential_loader.py": frozenset({"sk-ant-oat01-anthropic-auth"}),
    "backend/tests/test_firecrawl_tools.py": frozenset(
        {"firecrawl-fetch-key", "firecrawl-search-key"}
    ),
    "backend/tests/test_mcp_config_secrets.py": frozenset(
        {
            "existing-refresh",
            "new-client-secret",
            "new-refresh-token",
            "refresh-token-abc",
        }
    ),
    "backend/tests/test_setup_agent_http_e2e_real_server.py": frozenset(
        {"sk-fake-key-not-used-because-llm-is-mocked"}
    ),
    "frontend/src/content/en/harness/quick-start.mdx": frozenset({"YOUR_OPENAI_API_KEY"}),
    "frontend/src/content/zh/harness/quick-start.mdx": frozenset({"YOUR_OPENAI_API_KEY"}),
    "frontend/tests/e2e-real-backend/multi-run-order.spec.ts": frozenset(
        {"very-strong-password-123"}
    ),
    "frontend/tests/e2e-real-backend/real-backend-render.spec.ts": frozenset(
        {"very-strong-password-123"}
    ),
    "frontend/tests/e2e-record/record-write-read-file.spec.ts": frozenset(
        {"very-strong-password-123"}
    ),
    "scripts/check_flowlens_secrets.py": frozenset(
        {
            "sk-ant-oat01-anthropic-auth",
            "sk-fake-key-not-used-because-llm-is-mocked",
        }
    ),
}


@dataclass(frozen=True, slots=True)
class Finding:
    path: Path
    line_number: int
    rule: str

    def render(self, *, relative_to: Path | None = None) -> str:
        display_path = self.path
        if relative_to is not None:
            try:
                display_path = self.path.resolve().relative_to(relative_to.resolve())
            except ValueError:
                pass
        return f"{display_path}:{self.line_number}: potential secret ({self.rule})"


def _matched_value(match: re.Match[str]) -> str:
    if match.lastindex:
        return match.group(match.lastindex)
    return match.group(0)


def _allowlisted(path: Path, value: str, allowlist: Mapping[str, frozenset[str]]) -> bool:
    try:
        key = path.resolve().relative_to(REPOSITORY_ROOT).as_posix()
    except ValueError:
        key = path.as_posix()
    return value in allowlist.get(key, frozenset())


def scan_paths(
    paths: Iterable[Path],
    *,
    allowlist: Mapping[str, frozenset[str]] = DEFAULT_ALLOWLIST,
) -> list[Finding]:
    """Return safe findings without retaining or rendering matched values."""

    findings: list[Finding] = []
    for path in paths:
        if not path.is_file() or path.suffix.casefold() in BINARY_SUFFIXES:
            continue
        try:
            raw = path.read_bytes()
        except OSError:
            continue
        if len(raw) > MAX_FILE_BYTES or b"\x00" in raw:
            continue
        text = raw.decode("utf-8", errors="replace")
        for line_number, line in enumerate(text.splitlines(), start=1):
            for rule, pattern in _PATTERNS:
                match = pattern.search(line)
                if match is None:
                    continue
                value = _matched_value(match)
                if not _allowlisted(path, value, allowlist):
                    findings.append(Finding(path=path, line_number=line_number, rule=rule))
                break
    return findings


def tracked_paths(repository_root: Path = REPOSITORY_ROOT) -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=repository_root,
        check=True,
        capture_output=True,
    )
    return [
        repository_root / item.decode("utf-8", errors="surrogateescape")
        for item in result.stdout.split(b"\0")
        if item
    ]


def main() -> int:
    findings = scan_paths(tracked_paths())
    if findings:
        print(f"FlowLens secret scan found {len(findings)} potential credential(s):")
        for finding in findings:
            print(finding.render(relative_to=REPOSITORY_ROOT))
        return 1
    print("FlowLens secret scan passed: no high-confidence credentials in tracked files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
