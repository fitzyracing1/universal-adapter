#!/usr/bin/env python3
# Copyright (c) 2026 Joshua Almeida
"""Verify that proofs/disclosure.stamp.json matches docs/IDEA.md.

Checks:
  1. SHA-256 of the exact UTF-8 bytes of docs/IDEA.md equals the stamp.
  2. The concept-hash record has the expected fields and a ch1: hash.
  3. The ed25519 provenance stamp verifies, and its sha256 matches the file
     (concept-hash v0.1.0 verify()).

This script does not recompute the meaning fingerprint (that needs the
same embedder and model weights). The SHA-256 pins the exact document;
the signature pins the recorded concept hash to the author's key.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "IDEA.md"
STAMP = ROOT / "proofs" / "disclosure.stamp.json"
EXPECTED_LIBRARY = "https://github.com/fitzyracing1/concept-hash"
EXPECTED_VERSION = "0.1.0"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    if not DOC.is_file():
        print(f"MISSING {DOC}", file=sys.stderr)
        return 1
    if not STAMP.is_file():
        print(f"MISSING {STAMP}", file=sys.stderr)
        return 1

    digest = sha256_file(DOC)
    stamp = json.loads(STAMP.read_text(encoding="utf-8"))
    errors: list[str] = []

    rec = stamp.get("stamp") or stamp
    recorded = rec.get("sha256")
    if recorded != digest:
        errors.append(f"SHA-256 mismatch: file={digest} stamp={recorded}")
    else:
        print(f"SHA-256 matches: {digest}")

    ch = rec.get("concept_hash") or ""
    parts = ch.split(":")
    if len(parts) != 3 or parts[0] != "ch1" or parts[1] != "128" or len(parts[2]) != 32:
        errors.append(f"concept_hash is not a ch1:128: hex value: {ch!r}")
    else:
        print(f"concept_hash present: {ch}")

    meta = stamp.get("meta") or {}
    if meta.get("library") not in (None, EXPECTED_LIBRARY):
        errors.append(f"unexpected library: {meta.get('library')}")
    if meta.get("library_version") not in (None, EXPECTED_VERSION):
        errors.append(f"unexpected concept-hash version: {meta.get('library_version')}")
    if meta.get("document") not in (None, "docs/IDEA.md"):
        errors.append(f"unexpected document path: {meta.get('document')}")

    # Signature check via concept-hash if installed; otherwise via cryptography.
    text = DOC.read_text(encoding="utf-8")
    verified = False
    try:
        from concept_hash import verify as ch_verify

        if not ch_verify(rec, text):
            errors.append("concept-hash verify() failed")
        else:
            print("concept-hash signature and sha256: VALID")
            verified = True
    except ImportError:
        try:
            import base64
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

            pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(rec["public_key"]))
            body = {k: rec[k] for k in ("concept_hash", "sha256", "author", "timestamp", "public_key")}
            payload = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
            pub.verify(base64.b64decode(rec["signature"]), payload)
            print("ed25519 signature: VALID (cryptography fallback)")
            verified = True
        except Exception as exc:
            errors.append(f"signature check failed: {exc}")

    if not verified and not errors:
        errors.append("signature was not checked")

    ots = ROOT / "proofs" / "disclosure.stamp.json.ots"
    if ots.is_file():
        print(f"OpenTimestamps proof present: {ots.relative_to(ROOT)} ({ots.stat().st_size} bytes)")
        print("Upgrade later with: ots upgrade proofs/disclosure.stamp.json.ots")
    else:
        print("No OpenTimestamps proof in this commit.")

    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
