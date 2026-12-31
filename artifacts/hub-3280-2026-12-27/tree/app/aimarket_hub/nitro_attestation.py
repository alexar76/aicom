"""Check an AWS Nitro Enclaves attestation document.

The rules are AWS's own: https://github.com/aws/aws-nitro-enclaves-nsm-api/blob/main/docs/attestation_process.md

A document is a COSE_Sign1 message. Its payload names the enclave's measurements (PCRs) and carries the certificate that
signed it with the chain up to AWS's root. The checks, in order:

1. the outer message, the payload and every field have the shape AWS documents;
2. the first certificate of the bundle is AWS's root, by the SHA-256 fingerprint AWS publishes (`AWS_ROOT_G1_SHA256`).
   Only the fingerprint is trusted: nothing the document says about its own root is;
3. each certificate is issued by the one before it, is valid now, and may issue (or, for the last one, may sign);
4. that last certificate's key signed exactly this payload;
5. the document is recent, answers our nonce when we gave one, and the enclave does not run in debug mode;
6. the measurements are the ones the caller expects. AWS signs documents for every customer's enclave, so a valid
   signature alone says "some enclave", never "our code". A caller that names no PCR0 or PCR8 is refused.

The CBOR reader below is deliberately small and strict: definite lengths only, no duplicate keys, nothing after the end,
bounded depth. Every failure is a `NitroRefused`; malformed input raises nothing else.
"""
from __future__ import annotations

import datetime
import hashlib
import re
import time
from dataclasses import dataclass, field
from typing import Any

from cryptography import x509
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

# https://docs.aws.amazon.com/enclaves/latest/user/verify-root.html, read 2026-12-26 (commercial partitions).
AWS_ROOT_G1_SHA256 = "641a0321a3e244efe456463195d606317ed7cdcc3c1756e09893f3c68f79bb5b"

MAX_DOCUMENT = 32 * 1024
MAX_PAYLOAD = 16 * 1024
MAX_CERTIFICATE = 1024
MAX_CHAIN = 8
MAX_DEPTH = 8
CLOCK_SKEW_S = 60
_HEX = re.compile(r"[0-9a-f]+")


class NitroRefused(ValueError):
    """The document proves nothing; the text says which check failed."""


@dataclass(frozen=True)
class NitroClaims:
    module_id: str
    timestamp_ms: int
    pcrs: dict[int, str]  # hex
    public_key: bytes | None = None
    user_data: bytes | None = None
    nonce: bytes | None = None
    nonce_checked: bool = False
    matched_pcrs: tuple[int, ...] = field(default=())


# ── CBOR ─────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class _Tag:
    number: int
    value: Any


def _item(raw: bytes, off: int, depth: int) -> tuple[Any, int]:
    if depth > MAX_DEPTH:
        raise NitroRefused("CBOR is nested too deeply")
    if off >= len(raw):
        raise NitroRefused("CBOR ends early")
    major, info = raw[off] >> 5, raw[off] & 0x1F
    off += 1
    if major == 7:
        if info in (20, 21, 22):
            return {20: False, 21: True, 22: None}[info], off
        raise NitroRefused("unsupported CBOR simple value")
    if info < 24:
        n = info
    elif info <= 27:
        size = 1 << (info - 24)
        if off + size > len(raw):
            raise NitroRefused("CBOR ends early")
        n, off = int.from_bytes(raw[off:off + size], "big"), off + size
    else:
        raise NitroRefused("indefinite CBOR lengths are not accepted")
    left = len(raw) - off
    if major == 0:
        return n, off
    if major == 1:
        return -1 - n, off
    if major in (2, 3):
        if n > left:
            raise NitroRefused("CBOR ends early")
        chunk = raw[off:off + n]
        if major == 2:
            return chunk, off + n
        try:
            return chunk.decode("utf-8"), off + n
        except UnicodeDecodeError:
            raise NitroRefused("CBOR text is not UTF-8") from None
    if major == 4:
        if n > left:
            raise NitroRefused("CBOR ends early")
        items = []
        for _ in range(n):
            value, off = _item(raw, off, depth + 1)
            items.append(value)
        return items, off
    if major == 5:
        if 2 * n > left:
            raise NitroRefused("CBOR ends early")
        out: dict[Any, Any] = {}
        for _ in range(n):
            key, off = _item(raw, off, depth + 1)
            if type(key) not in (int, str):
                raise NitroRefused("a CBOR map key must be a number or text")
            if key in out:
                raise NitroRefused("a CBOR map names a key twice")
            out[key], off = _item(raw, off, depth + 1)
        return out, off
    value, off = _item(raw, off, depth + 1)
    return _Tag(n, value), off


def decode_cbor(raw: bytes) -> Any:
    value, end = _item(raw, 0, 0)
    if end != len(raw):
        raise NitroRefused("there is data after the CBOR value")
    return value


def _bstr(value: bytes) -> bytes:
    n = len(value)
    if n < 24:
        return bytes([0x40 | n]) + value
    if n < 0x100:
        return bytes([0x58, n]) + value
    return b"\x59" + n.to_bytes(2, "big") + value  # MAX_PAYLOAD fits in two bytes


def signature_structure(protected: bytes, payload: bytes) -> bytes:
    """What COSE_Sign1 signs: ["Signature1", protected, external_aad (empty), payload]."""
    return b"\x84\x6aSignature1" + _bstr(protected) + _bstr(b"") + _bstr(payload)


# ── the document ─────────────────────────────────────────────────────────────

def _sized(doc: dict[Any, Any], name: str, low: int, high: int) -> bytes | None:
    """An optional byte field. The hypervisor writes null for one the enclave did not set."""
    value = doc.get(name)
    if value is None:
        return None
    if not isinstance(value, bytes) or not low <= len(value) <= high:
        raise NitroRefused(f"{name} is malformed")
    return value


def _parse(raw: bytes) -> tuple[bytes, bytes, bytes, dict[Any, Any]]:
    if not 0 < len(raw) <= MAX_DOCUMENT:
        raise NitroRefused("the attestation document has an impossible size")
    outer = decode_cbor(raw)
    if isinstance(outer, _Tag) and outer.number == 18:
        outer = outer.value
    if not isinstance(outer, list) or len(outer) != 4:
        raise NitroRefused("not a COSE_Sign1 message")
    protected, unprotected, payload, signature = outer
    if not all(isinstance(x, bytes) for x in (protected, payload, signature)) or unprotected != {}:
        raise NitroRefused("not a COSE_Sign1 message")
    if decode_cbor(protected) != {1: -35}:
        raise NitroRefused("the document must be signed with ES384")
    if not 0 < len(payload) <= MAX_PAYLOAD or len(signature) != 96:
        raise NitroRefused("not a Nitro attestation document")
    doc = decode_cbor(payload)
    if not isinstance(doc, dict):
        raise NitroRefused("not a Nitro attestation document")
    return protected, payload, signature, doc


def _pcrs(doc: dict[Any, Any]) -> dict[int, str]:
    pcrs = doc.get("pcrs")
    if not isinstance(pcrs, dict) or not 1 <= len(pcrs) <= 32:
        raise NitroRefused("pcrs is malformed")
    for index, value in pcrs.items():
        if type(index) is not int or not 0 <= index < 32 or not isinstance(value, bytes) \
                or len(value) not in (32, 48, 64):
            raise NitroRefused("pcrs is malformed")
    return {index: value.hex() for index, value in sorted(pcrs.items())}


def read_pcrs(raw: bytes) -> dict[int, str]:
    """The measurements a document states, NOT verified: for the enclave's own side, which presents the document."""
    return _pcrs(_parse(raw)[3])


def _extension(cert: x509.Certificate, kind: Any) -> Any:
    try:
        return cert.extensions.get_extension_for_class(kind).value
    except x509.ExtensionNotFound:
        return None


def _check_chain(ders: list[bytes], root_sha256: str, now: float) -> ec.EllipticCurvePublicKey:
    """`ders` runs from the root to the certificate that signed the document. Returns the last one's key."""
    if hashlib.sha256(ders[0]).hexdigest() != root_sha256:
        raise NitroRefused("the certificate chain does not start at the trusted AWS root")
    at = datetime.datetime.fromtimestamp(now, datetime.timezone.utc)
    try:
        chain = [x509.load_der_x509_certificate(der) for der in ders]
        for i, cert in enumerate(chain):
            last = i == len(chain) - 1
            if not cert.not_valid_before_utc <= at <= cert.not_valid_after_utc:
                raise NitroRefused("a certificate of the chain is not valid at this time")
            if i:
                if not isinstance(cert.signature_hash_algorithm, (hashes.SHA256, hashes.SHA384, hashes.SHA512)):
                    raise NitroRefused("a certificate of the chain is signed with a weak hash")
                cert.verify_directly_issued_by(chain[i - 1])  # names and signature
            limits, usage = _extension(cert, x509.BasicConstraints), _extension(cert, x509.KeyUsage)
            if last:
                if limits is not None and limits.ca:
                    raise NitroRefused("the signing certificate is a certificate authority")
                if usage is None or not usage.digital_signature:
                    raise NitroRefused("the signing certificate may not sign documents")
            else:
                authorities_below = len(chain) - 2 - i
                if limits is None or not limits.ca or usage is None or not usage.key_cert_sign:
                    raise NitroRefused("a certificate of the chain may not issue certificates")
                if limits.path_length is not None and limits.path_length < authorities_below:
                    raise NitroRefused("the certificate chain is longer than its issuer allows")
        key = chain[-1].public_key()
    except NitroRefused:
        raise
    except InvalidSignature:
        raise NitroRefused("the certificate chain does not verify") from None
    except (ValueError, TypeError, UnsupportedAlgorithm, x509.DuplicateExtension, x509.InvalidVersion,
            x509.UnsupportedGeneralNameType):
        raise NitroRefused("the certificate chain is malformed or does not fit together") from None
    if not isinstance(key, ec.EllipticCurvePublicKey) or not isinstance(key.curve, ec.SECP384R1):
        raise NitroRefused("the signing certificate has no P-384 key")
    return key


def expected_measurements(expected_pcrs: dict[int, str] | None) -> dict[int, str]:
    """The caller's side of check 6, normalised to lower-case hex."""
    wanted: dict[int, str] = {}
    for index, value in (expected_pcrs or {}).items():
        text = str(value).strip().lower()
        if type(index) is not int or not 0 <= index < 32 or not _HEX.fullmatch(text) or len(text) not in (64, 96, 128):
            raise NitroRefused(f"the expected PCR{index} is not a hex digest")
        if not text.strip("0"):
            raise NitroRefused(f"the expected PCR{index} is all zeros: that is no measurement")
        wanted[index] = text
    if not {0, 8} & set(wanted):
        raise NitroRefused("no expected PCR0 or PCR8: the document would only prove that some enclave exists")
    return wanted


def verify_document(raw: bytes, *, expected_pcrs: dict[int, str] | None, expected_nonce: bytes | None = None,
                    max_age_s: float = 300, now: float | None = None,
                    root_sha256: str = AWS_ROOT_G1_SHA256) -> NitroClaims:
    """Return the claims of a document that passes every check above, or raise NitroRefused."""
    now = time.time() if now is None else now
    wanted = expected_measurements(expected_pcrs)
    protected, payload, signature, doc = _parse(raw)

    module_id, timestamp = doc.get("module_id"), doc.get("timestamp")
    if not isinstance(module_id, str) or not module_id:
        raise NitroRefused("module_id is missing")
    if doc.get("digest") != "SHA384":
        raise NitroRefused("the measurements must be SHA-384")
    if type(timestamp) is not int or timestamp <= 0:
        raise NitroRefused("timestamp is missing")
    pcrs = _pcrs(doc)
    bundle, leaf = doc.get("cabundle"), doc.get("certificate")
    if not isinstance(bundle, list) or not 1 <= len(bundle) <= MAX_CHAIN:
        raise NitroRefused("cabundle is malformed")
    chain = [*bundle, leaf]
    if not all(isinstance(c, bytes) and 0 < len(c) <= MAX_CERTIFICATE for c in chain):
        raise NitroRefused("a certificate of the chain is malformed")
    public_key, user_data = _sized(doc, "public_key", 1, 1024), _sized(doc, "user_data", 0, 1024)
    nonce = _sized(doc, "nonce", 0, 1024)

    key = _check_chain(chain, root_sha256, now)
    try:
        key.verify(encode_dss_signature(int.from_bytes(signature[:48], "big"), int.from_bytes(signature[48:], "big")),
                   signature_structure(protected, payload), ec.ECDSA(hashes.SHA384()))
    except InvalidSignature:
        raise NitroRefused("the document's signature does not verify") from None

    age = now - timestamp / 1000
    if age > max_age_s:
        raise NitroRefused(f"the document is {age:.0f} s old, the limit is {max_age_s:.0f} s")
    if age < -CLOCK_SKEW_S:
        raise NitroRefused("the document is dated in the future")
    if expected_nonce is not None and nonce != expected_nonce:
        raise NitroRefused("the document does not answer this nonce")
    if not pcrs.get(0, "").strip("0"):
        raise NitroRefused("PCR0 is empty: the enclave runs in debug mode and its host can read it")
    for index, value in wanted.items():
        if pcrs.get(index) != value:
            raise NitroRefused(f"PCR{index} is not the expected measurement")
    return NitroClaims(module_id=module_id, timestamp_ms=timestamp, pcrs=pcrs, public_key=public_key,
                       user_data=user_data, nonce=nonce, nonce_checked=expected_nonce is not None,
                       matched_pcrs=tuple(sorted(wanted)))


def ed25519_public_key(value: bytes | None) -> bytes | None:
    """The raw Ed25519 key an enclave put in `public_key`, given raw (32 bytes) or as DER; None for anything else."""
    if value is None:
        return None
    if len(value) == 32:
        return value
    try:
        key = serialization.load_der_public_key(value)
    except (ValueError, TypeError, UnsupportedAlgorithm):
        return None
    return key.public_bytes_raw() if isinstance(key, Ed25519PublicKey) else None
