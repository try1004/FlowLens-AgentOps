from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_scanner_module():
    path = Path(__file__).parents[2] / "scripts" / "check_flowlens_secrets.py"
    spec = importlib.util.spec_from_file_location("flowlens_secret_scanner", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load secret scanner from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_secret_scanner_detects_token_without_printing_value(tmp_path):
    scanner = _load_scanner_module()
    path = tmp_path / "bad.txt"
    secret = "sk-" + "x" * 32
    path.write_text(f"api_key={secret}\n", encoding="utf-8")

    findings = scanner.scan_paths([path])

    assert len(findings) == 1
    assert findings[0].path == path
    assert findings[0].line_number == 1
    assert "sk-" not in findings[0].render()
    assert secret not in findings[0].render()


def test_secret_scanner_skips_binary_files(tmp_path):
    scanner = _load_scanner_module()
    path = tmp_path / "binary.bin"
    path.write_bytes(b"\x00api_key=sk-" + b"x" * 32)

    assert scanner.scan_paths([path]) == []

