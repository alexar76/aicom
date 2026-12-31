"""RFC 8785 (JSON Canonicalization Scheme) bytes of any I-JSON value, fractions included.

The hub's signed documents (catalogue, agent card, mandates) are canonicalized by `awr.jcs`,
which refuses every non-integer number on purpose: those documents are ours, and a price is
better written as the decimal string the seller meant. An invoke answer is not ours to
reshape. It carries whatever the capability returned (`21.0`, `0.002`, `1e-07`), so a digest
of it needs the whole of RFC 8785, with numbers serialized the way ECMAScript does
(section 3.2.2.3). The receipt binding uses this from version 3 on (spec §7.3.9).

A value outside I-JSON raises `NotIJson` instead of being narrowed: an integer beyond
±(2^53 − 1) is not the same number after a JavaScript client has parsed it, and a digest
that both sides can compute over two different numbers proves nothing.

Checked against the samples of RFC 8785 Appendix B and against V8's `String(number)` on
random IEEE 754 bit patterns (tests/test_rfc8785.py).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

MAX_SAFE_INTEGER = 2 ** 53 - 1

_ESCAPES = {0x08: "\\b", 0x09: "\\t", 0x0A: "\\n", 0x0C: "\\f", 0x0D: "\\r", 0x22: '\\"', 0x5C: "\\\\"}


class NotIJson(ValueError):
    """The value has no RFC 8785 form: say where, so the caller can name it."""


def es_number(value: float) -> str:
    """`value` as ECMAScript's Number::toString writes it (ECMA-262, 6.1.6.1.20).

    Python's `repr` already yields the shortest digits that read back as the same double,
    the closest ones when several are that short, which is what ECMAScript asks for; only
    the layout differs (`1e-07` here, `1e-7` there; `21.0` here, `21` there).
    """
    if value != value or value in (float("inf"), float("-inf")):
        raise NotIJson("%r is not a JSON number" % (value,))
    if value == 0:
        return "0"  # minus zero too
    sign = "-" if value < 0 else ""
    _, digit_tuple, exponent = Decimal(repr(abs(value))).as_tuple()
    digits = "".join(map(str, digit_tuple)).rstrip("0")
    exponent += len(digit_tuple) - len(digits)
    k = len(digits)
    n = k + exponent  # the value is 0.<digits> × 10^n
    if k <= n <= 21:
        return sign + digits + "0" * (n - k)
    if 0 < n <= 21:
        return sign + digits[:n] + "." + digits[n:]
    if -6 < n <= 0:
        return sign + "0." + "0" * -n + digits
    e = n - 1
    mantissa = digits[0] + ("." + digits[1:] if k > 1 else "")
    return "%s%se%s%d" % (sign, mantissa, "+" if e > 0 else "-", abs(e))


def _string(text: str, path: str) -> str:
    out = ['"']
    for char in text:
        cp = ord(char)
        if 0xD800 <= cp <= 0xDFFF:
            raise NotIJson("lone surrogate U+%04X at %s" % (cp, path or "$"))
        escape = _ESCAPES.get(cp)
        out.append(escape if escape is not None else "\\u%04x" % cp if cp < 0x20 else char)
    out.append('"')
    return "".join(out)


def _utf16_units(key: str) -> bytes:
    # Property names sort as arrays of UTF-16 code units (section 3.2.3); big-endian bytes of
    # those units compare the same way. An astral character sorts below U+E000 here and above
    # it by code point.
    return key.encode("utf-16-be", "surrogatepass")


def _serialize(value: Any, out: list[str], path: str) -> None:
    if value is None:
        out.append("null")
    elif value is True:
        out.append("true")
    elif value is False:
        out.append("false")
    elif isinstance(value, int):
        if not -MAX_SAFE_INTEGER <= value <= MAX_SAFE_INTEGER:
            raise NotIJson("integer %d at %s is outside ±(2^53 − 1)" % (value, path or "$"))
        out.append(str(value))
    elif isinstance(value, float):
        try:
            out.append(es_number(value))
        except NotIJson as exc:
            raise NotIJson("%s at %s" % (exc, path or "$")) from None
    elif isinstance(value, str):
        out.append(_string(value, path))
    elif isinstance(value, (list, tuple)):
        out.append("[")
        for index, item in enumerate(value):
            if index:
                out.append(",")
            _serialize(item, out, "%s[%d]" % (path, index))
        out.append("]")
    elif isinstance(value, dict):
        for key in value:
            if not isinstance(key, str):
                raise NotIJson("property name %r at %s is not a string" % (key, path or "$"))
        out.append("{")
        for index, key in enumerate(sorted(value, key=_utf16_units)):
            if index:
                out.append(",")
            out.append(_string(key, "a property name at %s" % (path or "$")))
            out.append(":")
            _serialize(value[key], out, "%s.%s" % (path, key))
        out.append("}")
    else:
        raise NotIJson("a %s at %s is not a JSON value" % (type(value).__name__, path or "$"))


def canonicalize(value: Any) -> bytes:
    """The RFC 8785 bytes of `value` (UTF-8, no trailing newline), or `NotIJson`."""
    out: list[str] = []
    try:
        _serialize(value, out, "")
    except RecursionError:
        raise NotIJson("the value is nested too deeply") from None
    return "".join(out).encode("utf-8")
