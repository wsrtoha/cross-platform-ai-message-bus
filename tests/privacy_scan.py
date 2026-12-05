#!/usr/bin/env python3
"""Privacy scan: fails on anything that looks like a real identifier, personal data or live-bus content.

Checks (each proven by --self-test):
  P-1 cloud-drive or document URLs, and drive-style object ids (33+ url-safe chars starting with 1)
  P-2 e-mail addresses
  P-3 chat-bot tokens and group chat ids
  P-4 message ids from the live bus era (MB-2026..., GH-P12-2026...) – this package uses 2030 only
  P-5 denylisted personal, employer and private-project terms. The list is NOT part of this repository
      (even hashed, short words can be recovered by dictionary attack). It is loaded only when the
      environment variable PRIVACY_DENYLIST names a private file with one word per line; public runs
      report P-5 as not configured, and the self-test proves the mechanism with a synthetic word.
  P-6 private keys and generic secret assignments
Usage: python3 tests/privacy_scan.py [--self-test]
"""
import hashlib
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = {".py", ".md", ".json", ".yml", ".yaml", ".mmd", ".txt", ".toml", ".cfg", ".gitignore"}
SKIP_DIRS = {".git", "__pycache__"}

PATTERNS = [
    ("P-1", re.compile(r"https?://(drive|docs)\.google\.com/\S+|(?<![A-Za-z0-9_-])1[A-Za-z0-9_-]{32,43}(?![A-Za-z0-9_-])")),
    ("P-2", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("P-3", re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b|(?<!\d)-100\d{10}(?!\d)")),
    ("P-4", re.compile(r"\bMB-2026\d{4}|\bGH-P12-2026\d{4}|\bMBR-2026\d{4}")),
    ("P-6", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|(?i:\b(api[_-]?key|secret|password|token)\b\s*[:=]\s*['\"][^'\"]{8,}['\"])")),
]
# P-5: denylisted words from a private file (never committed); compared case-insensitively via sha256.
import os
DENY_SHA256 = set()
_deny = os.environ.get("PRIVACY_DENYLIST")
if _deny and Path(_deny).is_file():
    DENY_SHA256 = {hashlib.sha256(l.strip().lower().encode()).hexdigest() for l in Path(_deny).read_text().splitlines()
                   if l.strip() and not l.startswith("#")}
WORD = re.compile(r"[A-Za-z][A-Za-z'-]{2,}")
ALLOW = {("P-6", "tests/privacy_scan.py"), ("P-1", "tests/privacy_scan.py"), ("P-3", "tests/privacy_scan.py"), ("P-4", "tests/privacy_scan.py"), ("P-2", "tests/privacy_scan.py")}


def files(root: Path):
    for p in sorted(root.rglob("*")):
        if p.is_file() and not (set(p.relative_to(root).parts) & SKIP_DIRS) and (p.suffix in TEXT or p.name in TEXT):
            yield p


def scan(root: Path) -> list:
    hits = []
    for p in files(root):
        rel = str(p.relative_to(root))
        text = p.read_text(encoding="utf-8", errors="replace")
        for cid, rx in PATTERNS:
            if (cid, rel) in ALLOW:
                continue
            for m in rx.finditer(text):
                if cid == "P-1" and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", m.group(0)):
                    continue   # lower-case hex of commit/content-hash length (pinned CI actions, sha256), not a drive id
                hits.append((cid, rel, m.group(0)[:12] + "…"))
        for w in set(WORD.findall(text)):
            if hashlib.sha256(w.lower().encode()).hexdigest() in DENY_SHA256:
                hits.append(("P-5", rel, "denylisted term"))
    return hits


def self_test() -> bool:
    samples = {
        "P-1": "see https://drive.google.com/file/d/x/view and id 1AbCdEfGhIjKlMnOpQrStUvWxYz012345",
        "P-2": "mail someone@example.org",
        "P-3": "bot 123456789:" + "A" * 35,
        "P-4": "reply to MB-20261110-0001",
        "P-6": 'api_key = "abcdefghijklmnop"',
    }
    ok = True
    for cid, s in samples.items():
        with tempfile.TemporaryDirectory() as d:
            Path(d, "x.md").write_text(s)
            got = {h[0] for h in scan(Path(d))}
            ok &= cid in got
            print(f"self-test {cid}: {'detected' if cid in got else 'MISSED'}")
    with tempfile.TemporaryDirectory() as d:
        # prove the mechanism with a synthetic word, whether or not a private list is loaded
        probe = hashlib.sha256(b"zzprobeword").hexdigest()
        added = probe not in DENY_SHA256
        DENY_SHA256.add(probe)
        Path(d, "x.md").write_text("text ZZProbeWord text")
        word = "P-5" in {h[0] for h in scan(Path(d))}
        if added:
            DENY_SHA256.discard(probe)
    ok &= word
    print(f"self-test P-5: {'detected' if word else 'MISSED'} (private list {'loaded: %d terms' % len(DENY_SHA256) if DENY_SHA256 else 'not configured'})")
    with tempfile.TemporaryDirectory() as d:
        Path(d, "x.md").write_text("synthetic MB-20300101-ALPHA-0001 bus://sources/bravo/a.md sha256=" + "a" * 64 + " pinned@1" + ("0123456789abcdef" * 3)[:39])
        clean = scan(Path(d)) == []
        ok &= clean
        print(f"self-test clean synthetic sample: {'no hits' if clean else 'FALSE POSITIVE'}")
    return ok


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(0 if self_test() else 1)
    hits = scan(ROOT)
    for h in hits:
        print("FINDING", *h)
    print(f"P-5 private denylist: {'%d terms' % len(DENY_SHA256) if DENY_SHA256 else 'not configured (public run)'}")
    print(f"{sum(1 for _ in files(ROOT))} text files scanned, {len(hits)} finding(s)")
    sys.exit(1 if hits else 0)
