"""TEE attestations and receipts: what an enclave can prove to a caller, and how it is checked.

Hardware mode is AWS Nitro Enclaves, and nothing else yet. The enclave asks the Nitro hypervisor for an attestation
document that carries the enclave's own Ed25519 public key (`public_key`). `nitro_attestation.py` checks the document
against AWS's root and the measurements the caller expects; that key then signs the attestation and every receipt, so
both are tied to the measured code. Intel TDX, AMD SEV-SNP and Azure are names in the data model: there is no verifier
for them here, and an attestation that names one is refused.

Software mode (AIMARKET_TEE_SOFTWARE_OK=1, ignored in production) signs the same shapes with an ordinary key, for
development without the hardware. It proves nothing about where the code ran, and its results say so.

What an attestation does not prove, in either mode: `code_hash` is the SHA-256 of the identifier the service gives its
code. It is the enclave's word, tied to the measurements by the signature; the measurements are what identifies code.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import logging
import os
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from aimarket_hub import nitro_attestation as nitro
from aimarket_hub import rfc8785

logger = logging.getLogger(__name__)


def _tee_production_mode() -> bool:
    """True in production (mirrors the hub's other prod gates, with env fallback)."""
    try:
        from security.prod_startup_guard import is_production_mode

        return is_production_mode()
    except Exception:
        return os.environ.get("AIFACTORY_PROD", "").strip() == "1"


def _software_mode() -> bool:
    """The development switch. Never honored in production (mirrors the payment-stub and ZK-simulated gates): a
    software-signed attestation carries no hardware guarantee."""
    if os.environ.get("AIMARKET_TEE_SOFTWARE_OK", "").strip() != "1":
        return False
    if _tee_production_mode():
        logger.error(
            "AIMARKET_TEE_SOFTWARE_OK=1 ignored in production (AIFACTORY_PROD=1): "
            "software-mode TEE attestation is disabled — a real hardware attestation "
            "document is required."
        )
        return False
    return True


class EnclavePlatform(str):
    AWS_NITRO = "aws_nitro"
    INTEL_TDX = "intel_tdx"
    AMD_SEV = "amd_sev"
    AZURE_CC = "azure_confidential_computing"


# ---------------------------------------------------------------------------
# AWS Nitro attestation document verification
# ---------------------------------------------------------------------------

def _nitro_root_sha256() -> str:
    """The fingerprint of the root to trust: AWS's published one, or that of the operator's own certificate (another
    AWS partition). A configured root that cannot be read is an error, not a reason to use another."""
    path = os.environ.get("AIMARKET_TEE_NITRO_ROOT_CERT_PATH", "").strip()
    pem = os.environ.get("AIMARKET_TEE_NITRO_ROOT_CERT", "").strip()
    if not path and not pem:
        return nitro.AWS_ROOT_G1_SHA256
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes

    try:
        if path:
            with open(path, encoding="ascii") as fh:
                pem = fh.read()
        return x509.load_pem_x509_certificate(pem.encode()).fingerprint(hashes.SHA256()).hex()
    except (OSError, ValueError) as exc:
        raise nitro.NitroRefused("the configured Nitro root certificate cannot be read") from exc


def _document_bytes(document_b64: str) -> bytes:
    if not isinstance(document_b64, str) or len(document_b64) > 2 * nitro.MAX_DOCUMENT:
        raise nitro.NitroRefused("the attestation document must be base64 text of a possible size")
    try:
        return base64.b64decode(document_b64, validate=True)
    except (binascii.Error, ValueError):
        raise nitro.NitroRefused("the attestation document is not base64") from None


def verify_nitro_attestation(
    document_b64: str,
    expected_pcr0: str | None = None,
    expected_pcr1: str | None = None,
    expected_pcr2: str | None = None,
    max_age_s: int = 300,
    *,
    expected_pcrs: dict[int, str] | None = None,
    expected_nonce: bytes | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    """Verify an AWS Nitro attestation document (base64 of the COSE_Sign1 message the hypervisor returned).

    Args:
        expected_pcr0-2, expected_pcrs: the measurements of the image you trust, as hex. PCR0 (the whole image) or PCR8
            (its signing certificate) is required: AWS signs documents for every customer's enclave, and without one of
            them a valid document only proves that some enclave exists.
        expected_nonce: the challenge you gave the enclave. Without it a document can be replayed for `max_age_s`.
        max_age_s: maximum age of the document in seconds.
        now: the moment to verify at (tests and archives).

    Returns:
        {"valid": bool, "reason": str}, and for a valid document "module_id", "pcrs", "timestamp" (ms), "public_key",
        "user_data" (base64 or None) and "nonce_checked".
    """
    wanted = dict(expected_pcrs or {})
    wanted.update({i: v for i, v in enumerate((expected_pcr0, expected_pcr1, expected_pcr2)) if v is not None})
    try:
        claims = nitro.verify_document(
            _document_bytes(document_b64), expected_pcrs=wanted, expected_nonce=expected_nonce,
            max_age_s=max_age_s, now=now, root_sha256=_nitro_root_sha256())
    except nitro.NitroRefused as exc:
        return {"valid": False, "reason": str(exc)}
    return {
        "valid": True,
        "reason": "Attestation verified",
        "module_id": claims.module_id,
        "pcrs": {str(i): v for i, v in claims.pcrs.items()},
        "timestamp": claims.timestamp_ms,
        "public_key": base64.b64encode(claims.public_key).decode() if claims.public_key is not None else None,
        "user_data": base64.b64encode(claims.user_data).decode() if claims.user_data is not None else None,
        "nonce_checked": claims.nonce_checked,
    }


# ---------------------------------------------------------------------------
# TEE Attestation data classes
# ---------------------------------------------------------------------------

def _joined(fields: list[tuple[str, Any]]) -> str:
    """`name:value|name:value`, the text a signature covers. A value with a `|` could be cut into other fields."""
    for name, value in fields:
        if "|" in str(value):
            raise ValueError(f"{name} must not contain '|'")
    return "|".join(f"{name}:{value}" for name, value in fields)


def value_digest(value: Any) -> str:
    """The digest a receipt carries for an input or an output: SHA-256 over its RFC 8785 bytes, in hex. A client in any
    language can recompute it from the value it parsed. A value outside I-JSON raises ValueError."""
    return hashlib.sha256(rfc8785.canonicalize(value)).hexdigest()


SIGNATURE_PREFIX = "ed25519:"  # the form the SDKs read


@dataclass
class TEEAttestation:
    """An enclave's statement about itself. `verify` says whether to believe it."""

    platform: str  # aws_nitro, intel_tdx, amd_sev
    enclave_id: str
    code_hash: str  # SHA-256 of the identifier the service gives its code
    pcr_values: dict[str, str]  # Platform Configuration Registers
    instance_id: str
    region: str
    timestamp: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    ttl_s: int = 300
    attestation_document_b64: str = ""  # Raw Nitro attestation doc
    signature: str = ""  # "ed25519:" and the base64 signature of canonical() by the enclave key

    def canonical(self) -> str:
        return _joined([
            ("platform", self.platform),
            ("enclave_id", self.enclave_id),
            ("code_hash", self.code_hash),
            ("pcr0", self.pcr_values.get("pcr0", "")),
            ("pcr1", self.pcr_values.get("pcr1", "")),
            ("pcr2", self.pcr_values.get("pcr2", "")),
            ("instance", self.instance_id),
            ("region", self.region),
            ("timestamp", self.timestamp),
            ("ttl", self.ttl_s),
        ])

    def is_expired(self) -> bool:
        try:
            from calendar import timegm
            ts = timegm(time.strptime(self.timestamp, "%Y-%m-%dT%H:%M:%SZ"))
            return (time.time() - ts) > self.ttl_s
        except (ValueError, OSError):
            return True

    def verify(
        self,
        expected_code_hash: str,
        enclave_public_key_b64: str = "",
        *,
        expected_pcrs: dict[int, str] | None = None,
        expected_nonce: bytes | None = None,
    ) -> bool:
        """True when the attestation is fresh, names the expected code and is signed by the enclave's key.

        Hardware mode takes that key from the Nitro document, after checking the document against `expected_pcrs` (yours,
        not the ones in the attestation). `enclave_public_key_b64` is then optional and must agree.

        Without a document there is no hardware proof. Such an attestation passes only in software mode, against the key
        you name.
        """
        if self.is_expired() or self.code_hash != expected_code_hash:
            return False
        key_b64 = enclave_public_key_b64
        if self.attestation_document_b64:
            if self.platform != EnclavePlatform.AWS_NITRO:
                return False
            result = verify_nitro_attestation(
                self.attestation_document_b64, expected_pcrs=expected_pcrs, expected_nonce=expected_nonce,
                max_age_s=self.ttl_s)
            if not result["valid"]:
                return False
            if any(self.pcr_values.get(f"pcr{i}", "") != result["pcrs"].get(str(i), "") for i in range(3)):
                return False
            key = nitro.ed25519_public_key(base64.b64decode(result["public_key"] or ""))
            if key is None:  # nothing ties this attestation to the enclave in the document
                return False
            key_b64 = base64.b64encode(key).decode()
            if enclave_public_key_b64 and enclave_public_key_b64 != key_b64:
                return False
        elif not _software_mode():
            return False
        if not key_b64 or not self.signature:
            return False
        try:
            from aimarket_hub.signing import Signer
            return Signer.verify(key_b64, self.signature.removeprefix(SIGNATURE_PREFIX), self.canonical())
        except ValueError:
            return False


@dataclass
class TEEReceipt:
    """What went into one call and what came out, signed by the key of the attestation it names."""

    receipt_id: str
    attestation: TEEAttestation
    capability_id: str
    product_id: str
    input_hash: str  # value_digest(input)
    output_hash: str  # value_digest(output)
    price_usd: float
    latency_ms: int
    timestamp: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    signature: str = ""

    @property
    def price_micro_usd(self) -> int:
        """The signed price is a whole number of millionths: languages print fractions differently."""
        return round(self.price_usd * 1_000_000)

    def canonical(self) -> str:
        return _joined([
            ("receipt_id", self.receipt_id),
            ("attestation_id", self.attestation.enclave_id),
            ("capability_id", self.capability_id),
            ("input_hash", self.input_hash),
            ("output_hash", self.output_hash),
            ("price_micro_usd", self.price_micro_usd),
            ("timestamp", self.timestamp),
        ])

    def to_dict(self) -> dict[str, Any]:
        """The fields a client needs to check the signature (`verifyReceipt` in the SDKs)."""
        return {
            "receipt_id": self.receipt_id,
            "attestation_id": self.attestation.enclave_id,
            "capability_id": self.capability_id,
            "input_hash": self.input_hash,
            "output_hash": self.output_hash,
            "price_micro_usd": self.price_micro_usd,
            "timestamp": self.timestamp,
            "signature": self.signature,
        }


# ---------------------------------------------------------------------------
# TEE Attestation Service
# ---------------------------------------------------------------------------

class TEEAttestationService:
    """Runs a call and signs what happened, inside an enclave (hardware mode) or for development (software mode).

    In hardware mode this object lives in the enclave. Its signing key must be the one the enclave put in the `public_key`
    of the Nitro document; `execute_with_attestation` refuses to run otherwise. The hub does not start enclaves and does
    not attach attestations to calls: the service that owns the enclave uses this class.
    """

    def __init__(
        self,
        signer: Any | None = None,
        platform: str = EnclavePlatform.AWS_NITRO,
    ):
        from aimarket_hub.signing import Signer
        self._signer = signer or Signer()
        self.platform = platform
        self._software_mode = _software_mode()

    @property
    def security(self) -> str:
        return "software" if self._software_mode else "hardware"

    def generate_attestation(
        self,
        code_identifier: str,
        instance_id: str = "i-00000000000000000",
        region: str = "us-east-1",
        attestation_doc_b64: str = "",
    ) -> TEEAttestation:
        """Sign an attestation. Hardware mode takes the measurements from `attestation_doc_b64`; the document itself is
        for the other side to verify. Software mode fills the measurements with values derived from the identifier: they
        have the right shape and measure nothing."""
        code_hash = hashlib.sha256(code_identifier.encode()).hexdigest()
        enclave_id = f"enclave_{hashlib.sha256(f'{instance_id}:{code_hash}'.encode()).hexdigest()[:16]}"

        if self._software_mode:
            pcr_values = {
                name: hashlib.sha256(f"{code_hash}:{part}".encode()).hexdigest()
                for name, part in (("pcr0", "boot"), ("pcr1", "kernel"), ("pcr2", "application"))
            }
            attestation_doc_b64 = ""  # a software signature must not travel with somebody's hardware document
        elif self.platform != EnclavePlatform.AWS_NITRO:
            raise RuntimeError(f"There is no attestation for {self.platform} here: only AWS Nitro is implemented.")
        elif not attestation_doc_b64:
            raise RuntimeError(
                "Nitro attestation requires attestation_doc_b64, the document the enclave got from "
                "the NSM device. Set AIMARKET_TEE_SOFTWARE_OK=1 only for development without Nitro."
            )
        else:
            measured = nitro.read_pcrs(_document_bytes(attestation_doc_b64))
            pcr_values = {f"pcr{i}": measured[i] for i in range(3) if i in measured}

        att = TEEAttestation(
            platform=self.platform,
            enclave_id=enclave_id,
            code_hash=code_hash,
            pcr_values=pcr_values,
            instance_id=instance_id,
            region=region,
            attestation_document_b64=attestation_doc_b64,
        )
        att.signature = SIGNATURE_PREFIX + self._signer.sign_canonical(att.canonical())
        return att

    def execute_with_attestation(
        self,
        capability_id: str,
        product_id: str,
        input_payload: dict[str, Any],
        code_identifier: str,
        price_usd: float,
        attestation_doc_b64: str = "",
        *,
        run: Callable[[dict[str, Any]], Any],
        expected_pcrs: dict[int, str] | None = None,
        expected_nonce: bytes | None = None,
    ) -> dict[str, Any]:
        """Call `run(input_payload)` and return its result with a signed attestation and receipt.

        In hardware mode the document is verified first, against `expected_pcrs` and this service's own key. If that
        fails, `run` is not called and the answer is {"success": False, "error": "attestation_failed", "reason": ...}.
        An input or a result that JSON cannot carry exactly (RFC 8785) raises ValueError.
        """
        if not self._software_mode:
            reason = self._document_problem(attestation_doc_b64, expected_pcrs, expected_nonce)
            if reason:
                return {"success": False, "error": "attestation_failed", "reason": reason}

        input_hash = value_digest(input_payload)  # before the call, which may change its argument
        attestation = self.generate_attestation(code_identifier, attestation_doc_b64=attestation_doc_b64)

        t0 = time.monotonic()
        output = run(input_payload)
        latency = int((time.monotonic() - t0) * 1000)

        receipt = TEEReceipt(
            receipt_id=f"tee_rcpt_{uuid.uuid4().hex}",
            attestation=attestation,
            capability_id=capability_id,
            product_id=product_id,
            input_hash=input_hash,
            output_hash=value_digest(output),
            price_usd=price_usd,
            latency_ms=latency,
        )
        receipt.signature = SIGNATURE_PREFIX + self._signer.sign_canonical(receipt.canonical())

        answer = {
            "success": True,
            "security": self.security,
            "result": output,
            "attestation": {
                "platform": attestation.platform,
                "enclave_id": attestation.enclave_id,
                "code_hash": attestation.code_hash,
                "pcr_values": attestation.pcr_values,
                "instance_id": attestation.instance_id,
                "region": attestation.region,
                "timestamp": attestation.timestamp,
                "ttl_s": attestation.ttl_s,
                "signature": attestation.signature,
                "attestation_document_b64": attestation.attestation_document_b64,
            },
            "receipt": {**receipt.to_dict(), "product_id": product_id, "latency_ms": latency},
            "enclave_public_key": self.enclave_public_key_b64,
        }
        if self._software_mode:
            answer["warning"] = (
                "SOFTWARE — SIMULATED: no enclave was involved. The signature shows which key answered, "
                "not where the code ran, and whoever runs this host can read the input. Development only."
            )
        return answer

    def _document_problem(self, document_b64: str, expected_pcrs: dict[int, str] | None,
                          expected_nonce: bytes | None) -> str:
        if self.platform != EnclavePlatform.AWS_NITRO:
            return f"there is no verifier for {self.platform}: only AWS Nitro is implemented"
        if not document_b64:
            return "no Nitro attestation document was given"
        result = verify_nitro_attestation(document_b64, expected_pcrs=expected_pcrs, expected_nonce=expected_nonce)
        if not result["valid"]:
            return result["reason"]
        key = nitro.ed25519_public_key(base64.b64decode(result["public_key"] or ""))
        if key is None or base64.b64encode(key).decode() != self.enclave_public_key_b64:
            return "the document does not carry this service's signing key"
        return ""

    @property
    def enclave_public_key_b64(self) -> str:
        return self._signer.public_key_b64
