"""Canonical JSON: one byte sequence per value, so that equal values hash equally.

The form is the JSON Canonicalization Scheme (RFC 8785) restricted to the values the contract allows:
objects with string keys, arrays, strings, integers, booleans and null. Floating-point numbers are
rejected, because their text form is where implementations disagree.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TypeAlias

# RFC 8785 treats every number as an IEEE 754 double. Integers beyond this range are not exact there.
MAX_SAFE_INTEGER = 2**53 - 1

CanonicalValue: TypeAlias = "None | bool | int | str | Sequence[CanonicalValue] | Mapping[str, CanonicalValue]"

_SHORT_ESCAPES = {
    '"': '\\"',
    "\\": "\\\\",
    "\b": "\\b",
    "\f": "\\f",
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
}


class CanonicalEncodingError(ValueError):
    """A value has no canonical form under the contract."""


def canonical_bytes(value: CanonicalValue) -> bytes:
    """Return the canonical UTF-8 encoding of ``value``.

    Object members are ordered by the UTF-16 code units of their keys, there is no insignificant
    whitespace, and strings escape only the quotation mark, the backslash and the control characters
    below U+0020.

    Raises:
        CanonicalEncodingError: if the value contains a float, an integer outside the range that a
            double represents exactly, a key that is not a string, a string with a lone surrogate, or
            a type the contract does not allow. The message names the path to the offending value.
    """
    return _encode(value, "$").encode("utf-8")


def _encode(value: object, path: str) -> str:
    if value is None:
        return "null"

    if isinstance(value, bool):
        return "true" if value else "false"

    if isinstance(value, int):
        return _encode_integer(value, path)

    if isinstance(value, str):
        return _encode_string(value, path)

    if isinstance(value, Mapping):
        return _encode_object(value, path)

    if isinstance(value, Sequence) and not isinstance(value, bytes | bytearray | memoryview):
        return _encode_array(value, path)

    raise CanonicalEncodingError(f"{path}: a value of type {type(value).__name__} has no canonical form")


def _encode_integer(value: int, path: str) -> str:
    if abs(value) > MAX_SAFE_INTEGER:
        raise CanonicalEncodingError(f"{path}: the integer {value} is outside the exactly representable range")

    return str(value)


def _encode_string(value: str, path: str) -> str:
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise CanonicalEncodingError(f"{path}: the string contains a lone surrogate") from error

    return '"' + "".join(_escape(character) for character in value) + '"'


def _escape(character: str) -> str:
    if character in _SHORT_ESCAPES:
        return _SHORT_ESCAPES[character]

    if character < " ":
        return f"\\u{ord(character):04x}"

    return character


def _encode_object(value: Mapping[object, object], path: str) -> str:
    keys = [_require_string_key(key, path) for key in value]

    members = [
        _encode_string(key, path) + ":" + _encode(value[key], f"{path}.{key}")
        for key in sorted(keys, key=_utf16_code_units)
    ]

    return "{" + ",".join(members) + "}"


def _require_string_key(key: object, path: str) -> str:
    if not isinstance(key, str):
        raise CanonicalEncodingError(f"{path}: the key {key!r} is not a string")

    return key


def _utf16_code_units(key: str) -> bytes:
    # Big-endian UTF-16 compares bytewise in the same order as its code units.
    return key.encode("utf-16-be", "surrogatepass")


def _encode_array(value: Sequence[object], path: str) -> str:
    items = [_encode(item, f"{path}[{index}]") for index, item in enumerate(value)]

    return "[" + ",".join(items) + "]"
