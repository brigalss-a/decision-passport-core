from __future__ import annotations

import json
import math
from typing import Any

from .exceptions import CanonicalSerializationError

_MAX_SAFE_INTEGER = 9_007_199_254_740_991


def _expand_exponent(value: str) -> str:
    mantissa, exponent_text = value.lower().split("e", 1)
    exponent = int(exponent_text)
    sign = ""
    if mantissa.startswith("-"):
        sign = "-"
        mantissa = mantissa[1:]
    integer, _, fraction = mantissa.partition(".")
    digits = integer + fraction
    decimal_position = len(integer) + exponent

    if decimal_position <= 0:
        return f"{sign}0.{('0' * -decimal_position)}{digits}"
    if decimal_position >= len(digits):
        return f"{sign}{digits}{'0' * (decimal_position - len(digits))}"
    return f"{sign}{digits[:decimal_position]}.{digits[decimal_position:]}"


def _serialize_string(value: str) -> str:
    serialized = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    return "".join(
        f"\\u{ord(char):04x}" if 0xD800 <= ord(char) <= 0xDFFF else char
        for char in serialized
    )


def _serialize_number(value: int | float) -> str:
    if isinstance(value, int):
        if abs(value) > _MAX_SAFE_INTEGER:
            raise CanonicalSerializationError(f"Unsafe integer: {value}")
        return str(value)
    if not math.isfinite(value):
        raise CanonicalSerializationError(f"Non-finite number: {value}")
    if isinstance(value, float):
        if value == 0.0:
            return "0"
        if value.is_integer():
            if abs(value) > _MAX_SAFE_INTEGER:
                raise CanonicalSerializationError(f"Unsafe integer: {value}")
            return str(int(value))
        serialized = repr(value)
        if abs(value) < 1e-6:
            mantissa, exponent = serialized.lower().split("e", 1)
            return f"{mantissa}e{int(exponent):+d}"
        if "e" in serialized.lower():
            return _expand_exponent(serialized)
        return serialized


def _serialize_value(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return _serialize_number(value)
    if isinstance(value, str):
        return _serialize_string(value)
    if isinstance(value, list):
        return "[" + ",".join(_serialize_value(v) for v in value) + "]"
    if isinstance(value, dict):
        if any(not isinstance(key, str) for key in value):
            raise CanonicalSerializationError("Object keys must be strings")
        keys = sorted(
            value.keys(),
            key=lambda key: key.encode("utf-16-be", errors="surrogatepass"),
        )
        parts = []
        for key in keys:
            parts.append(f"{_serialize_string(key)}:{_serialize_value(value[key])}")
        return "{" + ",".join(parts) + "}"
    raise CanonicalSerializationError(f"Unsupported type: {type(value).__name__}")


def canonical_serialize(input_value: Any) -> str:
    return _serialize_value(input_value)
