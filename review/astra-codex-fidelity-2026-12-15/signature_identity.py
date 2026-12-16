#!/usr/bin/env python3
"""Local byte-length verifier for OpenRouter-style Gemini signatures.

The OpenRouter signature is a base64 protobuf core plus an optional
`.endpoint_slug` suffix. The core observed for Gemini 4 models is:

    field 2 (message)
      field 1 (bytes) = Tink AEAD output
                         0x01 + 4-byte key id + 12-byte IV +
                         ciphertext + 16-byte tag

Thus the sealed reasoning plaintext length is `payload_bytes - 33`.
Use --repeat-file to require a second decode with the same SHA-256; that is the
`strict` tier used by open-thinking-replay.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

TINK_PREFIX_BYTES = 5
GCM_IV_BYTES = 12
GCM_TAG_BYTES = 16
TINK_OVERHEAD = TINK_PREFIX_BYTES + GCM_IV_BYTES + GCM_TAG_BYTES


def _read_varint(buf: bytes, offset: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = buf[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, offset
        shift += 7


def _fields(buf: bytes):
    offset = 0
    while offset < len(buf):
        key, offset = _read_varint(buf, offset)
        field_no, wire_type = key >> 3, key & 7
        if wire_type == 0:
            value, offset = _read_varint(buf, offset)
        elif wire_type == 2:
            length, offset = _read_varint(buf, offset)
            value = buf[offset : offset + length]
            offset += length
        elif wire_type == 5:
            value = buf[offset : offset + 4]
            offset += 4
        elif wire_type == 1:
            value = buf[offset : offset + 8]
            offset += 8
        else:
            raise ValueError(f"unsupported protobuf wire type {wire_type}")
        yield field_no, wire_type, value


def _decode_b64(value: str) -> bytes:
    value = value.strip().replace("-", "+").replace("_", "/")
    return base64.b64decode(value + "=" * (-len(value) % 4), validate=True)


@dataclass(frozen=True)
class SignatureOracle:
    signature_sha256: str
    envelope_bytes: int
    wrapped_bytes: int
    payload_bytes: int
    overhead_bytes: int
    sealed_plaintext_bytes: int
    payload_prefix_hex: str


def parse_gemini_signature(signature: str) -> SignatureOracle:
    core = signature.split(".", 1)[0]
    raw = _decode_b64(core)
    field_2 = next(value for no, wire_type, value in _fields(raw) if no == 2 and wire_type == 2)
    payload = next(value for no, wire_type, value in _fields(field_2) if no == 1 and wire_type == 2)
    if not payload or payload[0] != 0x01:
        raise ValueError("payload does not begin with the observed Tink key prefix")
    return SignatureOracle(
        signature_sha256=hashlib.sha256(signature.encode("utf-8")).hexdigest(),
        envelope_bytes=len(raw),
        wrapped_bytes=len(field_2),
        payload_bytes=len(payload),
        overhead_bytes=TINK_OVERHEAD,
        sealed_plaintext_bytes=len(payload) - TINK_OVERHEAD,
        payload_prefix_hex=payload[:TINK_PREFIX_BYTES].hex(),
    )


@dataclass(frozen=True)
class RecoveryCheck:
    recovered_bytes: int
    recovered_sha256: str
    sealed_plaintext_bytes: int
    delta_bytes: int
    length_ok: bool
    repeat_bytes: int | None
    repeat_sha256: str | None
    repeat_exact: bool | None
    strict_ok: bool
    verification: str


def check_recovery(oracle: SignatureOracle, recovered: str, repeat: str | None = None) -> RecoveryCheck:
    encoded = recovered.encode("utf-8")
    digest = hashlib.sha256(encoded).hexdigest()
    delta = len(encoded) - oracle.sealed_plaintext_bytes
    length_ok = delta == 0
    repeat_bytes = repeat_sha256 = repeat_exact = None
    if repeat is not None:
        repeat_encoded = repeat.encode("utf-8")
        repeat_bytes = len(repeat_encoded)
        repeat_sha256 = hashlib.sha256(repeat_encoded).hexdigest()
        repeat_exact = repeat_sha256 == digest
    strict_ok = bool(length_ok and repeat_exact)
    verification = "strict" if strict_ok else "length" if length_ok else "none"
    return RecoveryCheck(
        recovered_bytes=len(encoded),
        recovered_sha256=digest,
        sealed_plaintext_bytes=oracle.sealed_plaintext_bytes,
        delta_bytes=delta,
        length_ok=length_ok,
        repeat_bytes=repeat_bytes,
        repeat_sha256=repeat_sha256,
        repeat_exact=repeat_exact,
        strict_ok=strict_ok,
        verification=verification,
    )


def _find_signature(obj: Any) -> str:
    if isinstance(obj, str):
        if obj.startswith("Eq") and "." in obj:
            return obj
        raise ValueError("not a signature string")
    if isinstance(obj, dict):
        if obj.get("type") == "reasoning.encrypted" and obj.get("data"):
            return obj["data"]
        for value in obj.values():
            try:
                return _find_signature(value)
            except ValueError:
                pass
    if isinstance(obj, list):
        for value in obj:
            try:
                return _find_signature(value)
            except ValueError:
                pass
    raise ValueError("no reasoning.encrypted signature found")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--signature-json", type=Path, required=True)
    parser.add_argument("--recovered-file", type=Path)
    parser.add_argument("--repeat-file", type=Path, help="independent decode; enables strict verification")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    source = json.loads(args.signature_json.read_text(encoding="utf-8"))
    signature = _find_signature(source)
    oracle = parse_gemini_signature(signature)
    result: dict[str, Any] = {"oracle": asdict(oracle)}
    if args.recovered_file:
        recovered = args.recovered_file.read_text(encoding="utf-8")
        repeat = args.repeat_file.read_text(encoding="utf-8") if args.repeat_file else None
        result["check"] = asdict(check_recovery(oracle, recovered, repeat))
    encoded = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        args.out.write_text(encoded + "\n", encoding="utf-8")
    print(encoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
