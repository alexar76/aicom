#!/usr/bin/env python3
"""HISTOR after the labelsAt roll: the public answers of the vet402 release still hold, and ?at= answers labelsAt."""

import hashlib
import json
import sys
import urllib.request

LABEL = "/api/v1/labels/urn:uuid:4f5dea99-f853-47f9-81ac-77585365fab9"
PROOF = LABEL + "/proof?tree_size=4340550"
BEFORE = {
    LABEL: "2f79023593af4ceff4df3762c2f9c67f42431cba727b4e8ea43a819e6e37cc8b",
    PROOF: "3d8b2c25711779d8467af44f9eef034a9a46755b58736768f8b8c89669f4425c",
}
# Staford's worked example (AMEP binding draft.5): geoproje-mcp, a call at 2026-12-06T12:00:00Z.
SERVER, AT = "ccbc458711f6a91d", "2026-12-06T12:00:00Z"


def fetch(base, path):
    with urllib.request.urlopen(base + path, timeout=15) as response:
        return response.read()


def histor(base):
    for path, digest in BEFORE.items():
        assert hashlib.sha256(fetch(base, path)).hexdigest() == digest, path
    change = json.loads(fetch(base, "/api/v1/changes/266802"))
    assert change["id"] == 266802 and change.get("deliveryLinks"), "vet402 delivery link lost"
    answer = json.loads(fetch(base, f"/api/v1/servers/{SERVER}?at={AT}"))
    assert {"server", "timelineAt", "timeline", "labelsAt"} <= set(answer), sorted(answer)
    before = answer["labelsAt"]["atOrBefore"]
    assert before, "no label at or before the time"
    methods = {"urn:awr:mtl:1:method:tool-set-observation", "urn:awr:mtl:1:method:tool-set-continuity"}
    assert all(lbl["method"] in methods for lbl in before), [lbl["method"] for lbl in before]
    assert all(lbl["observed_at"] <= AT for lbl in before), [lbl["observed_at"] for lbl in before]
    assert all(lbl["observed_at"] > AT for lbl in answer["labelsAt"]["after"])
    print(f"labelsAt for {SERVER} at {AT}: {len(before)} at or before ({before[0]['observed_at']}), "
          f"{len(answer['labelsAt']['after'])} after; label + pinned proof bytes unchanged; change 266802 link kept")


def installed():
    from histor import __version__, digest_xcheck, sarif_export  # noqa: F401
    from histor.store import Store
    assert __version__ == "0.14.2", __version__
    assert hasattr(Store, "labels_around") and hasattr(digest_xcheck, "reads_in_revision")
    print(f"installed histor {__version__}: labels_around, reads_in_revision, sarif_export present")


if __name__ == "__main__":
    mode, *args = sys.argv[1:]
    {"histor": histor, "installed": installed}[mode](*args)
