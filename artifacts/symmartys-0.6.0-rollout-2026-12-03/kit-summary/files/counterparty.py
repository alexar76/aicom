"""One card about a counterparty, from whatever names it: an LEI, a VAT number, a register
number, a name, a domain.

An agent about to pay or sign has one of these in hand, rarely all, and rarely the country a
national register wants first. The five lookups SYMMARTYS already has answer one question each;
this asks the ones the input allows, in the order that lets one answer feed the next, and puts
what came back side by side:

    LEI        the GLEIF record, by LEI, or the candidates by name (never taken as a match
               unless one name agrees and no other does)
    VAT        VIES validity, with the name where the member state publishes it
    register   the national register (NO, FR, CZ, FI; GB with the operator's key), by the number
               given, or by the one the LEI record or the VAT number carries, or by name in the
               country given
    sanctions  every name found, against OFAC SDN, the EU and the UK lists
    domain     who registered it and when (RDAP)

and says where the sources agree and where they do not: two names that are not the same
company, an entity that is no longer active, a VAT number that is not valid, a domain
registered last month.

The verdict is about the record, not about the counterparty: `confirmed` means a public
register holds this entity under the identifier given and nothing found speaks against it;
it is not a statement that the party in front of you IS that entity, nor a compliance
determination. A source that does not answer is named as unavailable and the card is built
from the rest. Each part keeps the evidence of its own source and says when it came from the
cache (symmartys.cache).
"""

from __future__ import annotations

import re
from typing import Any

from symmartys import lei as lei_source
from symmartys import rdap, registries
from symmartys import vat as vat_source
from symmartys.names import similarity
from symmartys.net import UpstreamError

#: Two names below this are read as two companies; from AGREE up, as one.
DIFFER_BELOW = 0.6
AGREE_FROM = 0.8
#: A name search gives candidates. One is taken as the entity only at this score or above,
#: and only when no other candidate reaches it.
NAME_MATCH_FROM = 0.95
#: A domain younger than this is said to be new.
NEW_DOMAIN_DAYS = 90
MAX_SCREENED_NAMES = 3

_VAT_LIKE = re.compile(r"^[A-Za-z]{2}[0-9A-Za-z+*]{2,14}$")
_DOMAIN_LIKE = re.compile(r"^(?:[a-z][a-z0-9+.-]*://)?(?:[a-z0-9-]{1,63}\.)+[a-z]{2,24}(?:[:/].*)?$", re.I)


def _text(value: Any, limit: int) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text[:limit] if text else None


def classify(query: str) -> tuple[str, str]:
    """What a bare string names: ("lei" | "vat" | "domain" | "name", the string)."""
    text = query.strip()
    compact = re.sub(r"[\s.\-]", "", text).upper()
    if lei_source.lei_checksum_ok(compact):
        return "lei", compact
    if " " not in text and _VAT_LIKE.match(compact) and any(c.isdigit() for c in compact):
        prefix = "EL" if compact[:2] == "GR" else compact[:2]
        if prefix in vat_source.MEMBER_STATES:
            return "vat", compact
    if " " not in text and _DOMAIN_LIKE.match(text):
        return "domain", text
    return "name", text


def _register_number_from_vat(cc: str, number: str) -> str | None:
    """The national register number an EU VAT number carries, for the registers asked here."""
    if cc == "FR" and len(number) == 11 and number[2:].isdigit():
        return number[2:]                    # two key characters, then the SIREN
    if cc == "FI" and len(number) == 8 and number.isdigit():
        return f"{number[:7]}-{number[7]}"   # the Business ID with its check digit set apart
    if cc == "CZ" and len(number) == 8 and number.isdigit():
        return number                        # a legal entity's DIČ is CZ + its IČO
    return None


def _run(check: dict[str, Any], fn) -> Any:
    """`fn()` or None, with why not written into `check`."""
    try:
        return fn()
    except UpstreamError as exc:
        check.update(status="unavailable", detail=str(exc)[:300])
    except ValueError as exc:
        check.update(status="invalid_input", detail=str(exc)[:300])
    return None


def _lei_view(record: dict[str, Any]) -> dict[str, Any]:
    keys = ("lei", "legal_name", "other_names", "jurisdiction", "legal_form", "entity_status",
            "registration_status", "registered_as", "initial_registration", "next_renewal",
            "legal_address", "direct_parent", "ultimate_parent", "match_score")
    out = {k: record[k] for k in keys if k in record}
    if isinstance(out.get("other_names"), list):
        out["other_names"] = out["other_names"][:5]
    return out


def _address_line(address: Any) -> str | None:
    if isinstance(address, str):
        return address or None
    if isinstance(address, dict):
        parts = [*(address.get("lines") or []), address.get("postal_code"), address.get("city"),
                 address.get("region"), address.get("country")]
        return ", ".join(str(p) for p in parts if p) or None
    return None


def verify(*, sanctions: Any, query: str | None = None, lei: str | None = None,
           vat: str | None = None, company_number: str | None = None,
           country: str | None = None, name: str | None = None,
           domain: str | None = None) -> dict[str, Any]:
    given = {"lei": _text(lei, 40), "vat": _text(vat, 40),
             "company_number": _text(company_number, 40), "country": _text(country, 2),
             "name": _text(name, 120), "domain": _text(domain, 253)}
    free = _text(query, 253)
    if free:
        kind, value = classify(free)
        if not given[kind]:
            given[kind] = value
    if given["country"]:
        given["country"] = given["country"].upper()
    if not any(given[k] for k in ("lei", "vat", "company_number", "name", "domain")):
        raise ValueError("name the counterparty: lei, vat, company_number with country, name, "
                         "domain — or query, any one of these as a plain string")
    if given["company_number"] and not given["country"]:
        raise ValueError("company_number needs country: a register number means something "
                         "only in its own register (known: " + ", ".join(registries.available())
                         + ")")

    checks: dict[str, dict[str, Any]] = {}
    warnings: list[dict[str, str]] = []
    names: dict[str, str] = {}        # source -> the name it gave
    if given["name"]:
        names["given"] = given["name"]

    def warn(code: str, level: str, detail: str) -> None:
        warnings.append({"code": code, "level": level, "detail": detail})

    # ── LEI by its code ──────────────────────────────────────────────────────
    lei_record: dict[str, Any] | None = None
    if given["lei"]:
        check = checks["lei"] = {"asked": "by lei", "status": "not_found"}
        got = _run(check, lambda: lei_source.lookup(lei=given["lei"], parents=True))
        if got is not None:
            check.update(cached=got.get("cached", False))
            if got.get("cache_age_s") is not None:
                check["cache_age_s"] = got["cache_age_s"]
            if got.get("found"):
                lei_record = got["record"]
                check.update(status="found", record=_lei_view(lei_record), evidence=got["evidence"])
            else:
                check["detail"] = got.get("note")
        if check["status"] == "invalid_input":
            warn("lei_malformed", "attention", check["detail"])

    # ── VAT ──────────────────────────────────────────────────────────────────
    vat_answer: dict[str, Any] | None = None
    vat_parts: tuple[str, str] | None = None
    if given["vat"]:
        check = checks["vat"] = {"asked": "VIES", "status": "not_found"}
        vat_answer = _run(check, lambda: vat_source.check(given["vat"]))
        if vat_answer is not None:
            check.update(status="valid" if vat_answer["valid"] else "invalid",
                         vat=vat_answer["vat"], name=vat_answer.get("name"),
                         address=vat_answer.get("address"), checked_at=vat_answer.get("checked_at"),
                         cached=vat_answer.get("cached", False), evidence=vat_answer["evidence"])
            if vat_answer.get("cache_age_s") is not None:
                check["cache_age_s"] = vat_answer["cache_age_s"]
            if not vat_answer["valid"]:
                warn("vat_invalid", "attention", vat_answer["vat"] + " is not a valid VAT number at VIES")
            elif vat_answer.get("name"):
                names["vat"] = vat_answer["name"]
        elif check["status"] == "invalid_input":
            warn("vat_malformed", "attention", check["detail"])
        try:
            vat_parts = vat_source.split_vat(given["vat"])
        except ValueError:
            vat_parts = None

    # ── LEI by name, when no LEI was given ───────────────────────────────────
    if not given["lei"] and given["name"]:
        check = checks["lei"] = {"asked": "by name", "status": "not_found"}
        got = _run(check, lambda: lei_source.lookup(name=given["name"], limit=3, parents=False))
        if got is not None:
            check.update(cached=got.get("cached", False))
            if got.get("cache_age_s") is not None:
                check["cache_age_s"] = got["cache_age_s"]
            candidates = got.get("candidates") or []
            wanted = given["country"]
            if wanted:
                same = [c for c in candidates if str(c.get("jurisdiction") or "")[:2] == wanted]
                candidates = same or candidates
            strong = [c for c in candidates if (c.get("match_score") or 0) >= NAME_MATCH_FROM]
            if candidates:
                check["evidence"] = got.get("evidence")
            if len(strong) == 1:
                lei_record = strong[0]
                check.update(status="found_by_name", record=_lei_view(lei_record),
                             detail="one LEI holder has this name; confirm by its LEI before "
                                    "relying on it")
            elif candidates:
                check.update(status="candidates", candidates=[_lei_view(c) for c in candidates],
                             detail="several LEI holders are near this name: none is taken as "
                                    "the match")
    if lei_record is not None:
        if lei_record.get("legal_name"):
            names["lei"] = lei_record["legal_name"]
        if lei_record.get("entity_status") and lei_record["entity_status"] != "ACTIVE":
            warn("entity_inactive", "attention",
                 "GLEIF records the entity as " + str(lei_record["entity_status"]))
        if lei_record.get("registration_status") and lei_record["registration_status"] != "ISSUED":
            warn("lei_not_current", "note", "the LEI registration is "
                 + str(lei_record["registration_status"]) + ": the record may be out of date")

    # ── the national register ────────────────────────────────────────────────
    reg_country = given["country"]
    reg_number = given["company_number"]
    number_from = "given" if reg_number else None
    if not reg_number and lei_record is not None and lei_record.get("registered_as"):
        jurisdiction = str(lei_record.get("jurisdiction") or "")[:2]
        if jurisdiction and (not reg_country or reg_country == jurisdiction):
            reg_country, reg_number, number_from = jurisdiction, str(lei_record["registered_as"]), "lei"
    if not reg_number and vat_parts is not None and (not reg_country or reg_country == vat_parts[0]):
        derived = _register_number_from_vat(*vat_parts)
        if derived:
            reg_country, reg_number, number_from = vat_parts[0], derived, "vat"
    company: dict[str, Any] | None = None
    if reg_country and (reg_number or given["name"]):
        check = checks["register"] = {"country": reg_country, "status": "not_found"}
        if reg_country not in registries.available():
            check.update(status="no_register",
                         detail="no open company register for " + reg_country + " is asked here; "
                                "known: " + ", ".join(registries.available()))
        else:
            check["asked"] = ("by number from the " + number_from if number_from in ("lei", "vat")
                              else "by number") if reg_number else "by name"
            got = _run(check, lambda: registries.lookup(reg_country, number=reg_number,
                                                        name=None if reg_number else given["name"],
                                                        limit=3))
            if got is not None:
                check.update(cached=got.get("cached", False), evidence=got["evidence"])
                if got.get("cache_age_s") is not None:
                    check["cache_age_s"] = got["cache_age_s"]
                companies = [{k: v for k, v in c.items() if k != "register"}
                             for c in got.get("companies") or []]
                if reg_number and companies:
                    company = companies[0]
                    check.update(status="found", record=company)
                elif companies:
                    scored = sorted(((similarity(given["name"], str(c.get("name") or "")), c)
                                     for c in companies), key=lambda pair: -pair[0])
                    strong = [c for s, c in scored if s >= NAME_MATCH_FROM]
                    if len(strong) == 1:
                        company = strong[0]
                        check.update(status="found_by_name", record=company,
                                     detail="one company in the register has this name; confirm "
                                            "by its number before relying on it")
                    else:
                        check.update(status="candidates", candidates=[c for _, c in scored],
                                     detail="several companies are near this name: none is taken "
                                            "as the match")
                else:
                    check["detail"] = got.get("note") or "the register has no such company"
    if company is not None:
        if company.get("name"):
            names["register"] = str(company["name"])
        if company.get("status") and company["status"] != "active":
            warn("entity_inactive", "attention",
                 "the " + str(reg_country) + " register records the company as " + str(company["status"]))

    # ── do the sources name one company ──────────────────────────────────────
    agreement = []
    sources = list(names)
    for i, a in enumerate(sources):
        for b in sources[i + 1:]:
            score = similarity(names[a], names[b])
            agreement.append({"field": "name", "between": [a, b], "similarity": score,
                              "agree": score >= AGREE_FROM})
            if score < DIFFER_BELOW:
                warn("names_differ", "attention",
                     "the " + a + " name and the " + b + " name do not read as one company ("
                     + str(score) + ")")
    if company is not None and lei_record is not None and lei_record.get("registered_as") \
            and str(lei_record.get("jurisdiction") or "")[:2] == reg_country:
        same = re.sub(r"\W", "", str(lei_record["registered_as"])).upper() == \
            re.sub(r"\W", "", str(company.get("company_number") or "")).upper()
        agreement.append({"field": "company_number", "between": ["lei", "register"], "agree": same})
        if not same:
            warn("numbers_differ", "attention", "GLEIF's registered_as and the register's "
                 "number are not the same")

    # ── sanctions lists, every name found ────────────────────────────────────
    screened = list(dict.fromkeys(names.values()))[:MAX_SCREENED_NAMES]
    if screened:
        check = checks["sanctions"] = {"status": "clear", "screened": screened}
        hits: dict[tuple[str, str], dict[str, Any]] = {}
        lists = None
        for one in screened:
            got = _run(check, lambda one=one: sanctions.screen(name=one, limit=5))
            if got is None:
                if check["status"] == "invalid_input":     # a name with no searchable words
                    check["status"] = "clear"
                    check.pop("detail", None)
                    continue
                break
            lists = got.get("lists") or lists
            for hit in got.get("hits") or []:
                entry = hit.get("entry") or {}
                key = (str(entry.get("list")), str(entry.get("ref")))
                if key not in hits or hit.get("score", 0) > hits[key]["score"]:
                    hits[key] = {"score": hit.get("score"), "matched": hit.get("matched"),
                                 "screened_as": one, "list": entry.get("list"),
                                 "ref": entry.get("ref"), "name": entry.get("name"),
                                 "kind": entry.get("kind"), "un_ref": entry.get("un_ref"),
                                 "programs": (entry.get("programs") or [])[:6],
                                 "listed_on": entry.get("listed_on")}
        if check["status"] != "unavailable":
            ranked = sorted(hits.values(), key=lambda h: -(h["score"] or 0))[:10]
            check.update(status="listed" if ranked else "clear", hits=ranked, lists=lists,
                         note="a lookup in public sanctions lists, not a compliance "
                              "determination: a hit is a reason to look closer, a miss is not a "
                              "clearance")
            if ranked:
                warn("sanctions_hit", "attention", str(len(ranked)) + " entr"
                     + ("y" if len(ranked) == 1 else "ies") + " on a sanctions list match a name "
                     "found; best score " + str(ranked[0]["score"]))

    # ── the domain ───────────────────────────────────────────────────────────
    if given["domain"]:
        check = checks["domain"] = {"status": "not_registered"}
        got = _run(check, lambda: rdap.lookup(given["domain"]))
        if got is not None:
            check.update(domain=got.get("domain"), cached=got.get("cached", False),
                         evidence=got.get("evidence"))
            if got.get("cache_age_s") is not None:
                check["cache_age_s"] = got["cache_age_s"]
            if got.get("registered"):
                check.update(status="registered", created=got.get("created"),
                             age_days=got.get("age_days"), expires=got.get("expires"),
                             registrar=(got.get("registrar") or {}).get("name"),
                             note="RDAP says who registered a domain, rarely for whom: the "
                                  "registrant is usually withheld, so a domain does not prove a "
                                  "company")
                age = got.get("age_days")
                if isinstance(age, int) and age < NEW_DOMAIN_DAYS:
                    warn("domain_new", "attention",
                         str(got.get("domain")) + " was registered " + str(age) + " days ago")
            else:
                warn("domain_unregistered", "attention",
                     str(got.get("domain")) + " is not a registered domain")

    # Every identifier given was malformed and nothing else was asked: that is a refused input (no
    # charge), not a card that found nothing.
    asked = [c for src, c in checks.items() if src != "sanctions"]
    if asked and all(c["status"] == "invalid_input" for c in asked):
        raise ValueError("; ".join(str(c.get("detail")) for c in asked))

    for source, check in checks.items():
        if check["status"] == "unavailable":
            warn("source_unavailable", "note", source + ": " + str(check.get("detail")))

    # ── the entity, the verdict, what to do ──────────────────────────────────
    entity: dict[str, Any] = {}
    if company is not None or lei_record is not None or (vat_answer and vat_answer.get("valid")):
        record = lei_record or {}
        entity = {
            "name": (company or {}).get("name") or record.get("legal_name")
            or (vat_answer or {}).get("name"),
            "country": reg_country if company is not None else
            (str(record.get("jurisdiction") or "")[:2] or (vat_parts[0] if vat_parts else None)),
            "status": (company or {}).get("status") or
            ({"ACTIVE": "active"}.get(str(record.get("entity_status")), record.get("entity_status"))
             if record else None),
            "legal_form": (company or {}).get("legal_form") or record.get("legal_form"),
            "founded": (company or {}).get("founded"),
            "address": _address_line((company or {}).get("address"))
            or _address_line(record.get("legal_address")) or (vat_answer or {}).get("address"),
            "lei": record.get("lei"),
            "company_number": (company or {}).get("company_number")
            or (record.get("registered_as") if record else None),
            "vat": (vat_answer["vat"] if vat_answer and vat_answer.get("valid") else None)
            or (company or {}).get("vat"),
        }
    statuses = {source: check["status"] for source, check in checks.items()}
    by_identifier = (statuses.get("lei") == "found" or statuses.get("vat") == "valid"
                     or (statuses.get("register") == "found"))
    by_name_only = any(statuses.get(s) in ("found_by_name", "candidates") for s in ("lei", "register"))
    answered_any = any(s not in ("unavailable", "invalid_input", "no_register")
                       for src, s in statuses.items() if src != "sanctions")
    attention = [w for w in warnings if w["level"] == "attention"]
    if attention and (by_identifier or by_name_only or statuses.get("domain") or statuses.get("vat")):
        verdict = "attention"
        nxt = "Do not rely on this counterparty before you have looked at each warning."
    elif by_identifier:
        verdict = "confirmed"
        nxt = ("A public register holds this entity under the identifier given. That the party "
               "you deal with IS this entity is not shown here: have it prove control of "
               "something the record names.")
    elif by_name_only:
        verdict = "candidates"
        nxt = ("A name is not an identifier. Ask the counterparty for its LEI, VAT number or "
               "register number and country, and ask again with it.")
    elif answered_any:
        verdict = "not_found"
        nxt = ("No public register asked holds what you gave. Check the spelling and the "
               "identifier, or ask the counterparty for another one.")
    else:
        verdict = "inconclusive"
        nxt = "The sources that could answer did not. Nothing was learned: ask again later."
    found_in = [s for s, st in statuses.items()
                if st in ("found", "found_by_name", "valid", "registered")]
    # VIES gives no name for some member states (Germany, Spain): the card is then named by its identifier.
    label = (entity.get("name") or entity.get("lei") or entity.get("vat") or entity.get("company_number")
             or "no entity identified")
    summary = (str(label) + ": " + verdict
               + (" (in " + ", ".join(found_in) + ")" if found_in else "")
               + ("; " + str(len(attention)) + " warning" + ("" if len(attention) == 1 else "s")
                  if attention else ""))
    out: dict[str, Any] = {
        "verdict": verdict, "summary": summary, "next": nxt,
        "query": {k: v for k, v in given.items() if v},
        "entity": entity or None,
        "checks": checks, "agreement": agreement, "warnings": warnings,
        "thresholds": {"names_agree_from": AGREE_FROM, "names_differ_below": DIFFER_BELOW,
                       "name_match_from": NAME_MATCH_FROM, "new_domain_days": NEW_DOMAIN_DAYS},
        "scope": "what public registers and lists recorded at the times in each evidence; "
                 "not a compliance determination, and not proof that the party you deal with "
                 "is the entity found",
    }
    if "register" in checks and statuses.get("register") not in ("no_register", "unavailable"):
        out["personal_data"] = registries.PERSONAL_DATA
    return out


__all__ = ["AGREE_FROM", "DIFFER_BELOW", "NAME_MATCH_FROM", "NEW_DOMAIN_DAYS", "classify", "verify"]
