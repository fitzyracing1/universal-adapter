# How to verify this disclosure

The enabling disclosure is [`docs/IDEA.md`](IDEA.md). The
provenance record is [`proofs/disclosure.stamp.json`](../proofs/disclosure.stamp.json).

## What is recorded

- **SHA-256** of the exact UTF-8 bytes of `docs/IDEA.md`. Any later
  edit of the disclosure changes this digest.
- **concept-hash** v0.1.0 meaning fingerprint of the same text,
  from [fitzyracing1/concept-hash](https://github.com/fitzyracing1/concept-hash).
  This is a locality-sensitive hash (`ch1:128:...`). It is not a
  second SHA-256. The stamp records which embedder produced it.
- **ed25519 stamp** over the concept hash, the SHA-256, the author
  name, a UTC timestamp, and the public key, as specified by
  concept-hash v0.1.0.
- **Git commit and this public GitHub repository**, which are
  themselves a dated public record.
- **OpenTimestamps** (optional): if
  `proofs/disclosure.stamp.json.ots` is present, it is an
  [OpenTimestamps](https://opentimestamps.org/) attestation of the
  stamp file. A pending `.ots` can be upgraded later with `ots
  upgrade` once a calendar has been confirmed in Bitcoin.

## Verify

```bash
pip install "git+https://github.com/fitzyracing1/concept-hash.git"
python3 scripts/verify_proof.py
```

The script must print `OK`. It checks that the file digest matches
the stamp and that the signature is valid. It does not re-embed the
document (that would require the same model weights). The SHA-256
is the byte-exact pin.

If an `.ots` file is present:

```bash
ots verify proofs/disclosure.stamp.json.ots
```

Pending attestations will not verify against a Bitcoin block until
they have been upgraded.
