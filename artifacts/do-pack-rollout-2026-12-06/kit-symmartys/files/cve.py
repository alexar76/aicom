"""NIST NVD CVE lookup — vuln.cve.lookup@v1.

U.S. Government public domain + NVD terms of use notice. Requires ``NVD_API_KEY``
(fail-closed: UpstreamError → ok:false / no debit). A CVE id that NVD does not hold
is also ok:false / no debit (miss).
"""

from __future__ import annotations

import os
import re
from typing import Any
from urllib.parse import quote

from symmartys.net import UpstreamError, fetch

_CVE = re.compile(r"^CVE-([0-9]{4})-([0-9]{4,})$", re.I)
_BASE = "https://services.nvd.nist.gov/rest/json/cves/2.0"
_NVD_NOTICE = (
    "This product uses the NVD API but is not endorsed or certified by the NVD."
)


def _api_key() -> str:
    return (os.environ.get("NVD_API_KEY") or os.environ.get("SYMMARTYS_NVD_API_KEY") or "").strip()


def lookup(cve_id: str | None = None) -> dict[str, Any]:
    """Return the NVD CVE record, or raise UpstreamError (ok:false, no debit)."""
    key = _api_key()
    if not key:
        raise UpstreamError("NVD_API_KEY is not set; nothing charged")
    raw = str(cve_id or "").strip().upper()
    match = _CVE.fullmatch(raw)
    if not match:
        raise ValueError("cve_id must look like CVE-2024-1234")
    year, serial = match.group(1), match.group(2)
    code = f"CVE-{year}-{serial}"
    url = f"{_BASE}?cveId={quote(code, safe='')}"
    try:
        got = fetch(
            url,
            source_id="nvd",
            headers={"apiKey": key, "Accept": "application/json"},
            timeout=25.0,
            max_bytes=2 << 20,
        )
    except UpstreamError:
        raise
    data = got.json()
    total = int(data.get("totalResults") or 0) if isinstance(data, dict) else 0
    vulns = data.get("vulnerabilities") if isinstance(data, dict) else None
    if total <= 0 or not isinstance(vulns, list) or not vulns:
        raise UpstreamError(f"{code} not found in NVD; nothing charged")
    entry = vulns[0].get("cve") if isinstance(vulns[0], dict) else None
    if not isinstance(entry, dict) or str(entry.get("id", "")).upper() != code:
        raise UpstreamError(f"{code} not found in NVD; nothing charged")
    descriptions = entry.get("descriptions") if isinstance(entry.get("descriptions"), list) else []
    english = next(
        (str(d.get("value") or "") for d in descriptions
         if isinstance(d, dict) and str(d.get("lang") or "").lower() == "en" and d.get("value")),
        None,
    )
    metrics = entry.get("metrics") if isinstance(entry.get("metrics"), dict) else {}
    score = None
    severity = None
    for key_name in ("cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
        rows = metrics.get(key_name)
        if not isinstance(rows, list) or not rows:
            continue
        cvss = rows[0].get("cvssData") if isinstance(rows[0], dict) else None
        if isinstance(cvss, dict):
            score = cvss.get("baseScore")
            severity = cvss.get("baseSeverity") or rows[0].get("baseSeverity")
            break
    return {
        "found": True,
        "cve_id": code,
        "published": entry.get("published"),
        "last_modified": entry.get("lastModified"),
        "vuln_status": entry.get("vulnStatus"),
        "description": english,
        "cvss_base_score": score,
        "cvss_severity": severity,
        "nvd_notice": _NVD_NOTICE,
        "evidence": got.evidence("nvd"),
    }


__all__ = ["lookup"]
