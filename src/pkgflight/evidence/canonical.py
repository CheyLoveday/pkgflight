"""Encode and read the closed pkgflight-json-v1 transport."""

import json
import unicodedata


MAX_JSON_BYTES = 4 * 1024 * 1024
_MAX_DEPTH = 64


class EvidenceError(ValueError):
    def __init__(self, code: str, location: str = "$") -> None:
        super().__init__(f"{code} at {location}")
        self.code = code
        self.location = location


def _check(value, depth: int = 0) -> None:
    if depth > _MAX_DEPTH:
        raise EvidenceError("json_depth")
    kind = type(value)
    if kind is dict:
        for key, member in value.items():
            if type(key) is not str:
                raise EvidenceError("non_string_key")
            _check(key, depth + 1)
            _check(member, depth + 1)
    elif kind is list:
        for member in value:
            _check(member, depth + 1)
    elif kind is str:
        if not unicodedata.is_normalized("NFC", value):
            raise EvidenceError("non_nfc_string")
        if any(0xD800 <= ord(character) <= 0xDFFF for character in value):
            raise EvidenceError("invalid_unicode_scalar")
    elif kind not in (int, bool, type(None)):
        raise EvidenceError("unsupported_json_value")


def canonical_bytes(document: dict) -> bytes:
    if type(document) is not dict:
        raise EvidenceError("expected_object")
    _check(document)
    try:
        output = json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                            allow_nan=False).encode("utf-8")
    except (ValueError, OverflowError) as error:
        raise EvidenceError("invalid_json_value") from error
    if len(output) > MAX_JSON_BYTES:
        raise EvidenceError("json_size")
    return output


def _pairs(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise EvidenceError("duplicate_key")
        result[name] = value
    return result


def _numeric_literal(_):
    raise EvidenceError("unsupported_json_number")


def read_json(payload: bytes, *, require_canonical: bool = False) -> dict:
    if len(payload) > MAX_JSON_BYTES:
        raise EvidenceError("json_size")
    if payload.startswith(b"\xef\xbb\xbf"):
        raise EvidenceError("utf8_bom")
    try:
        document = json.loads(payload.decode("utf-8"), object_pairs_hook=_pairs,
                              parse_float=_numeric_literal, parse_constant=_numeric_literal)
    except EvidenceError:
        raise
    except (ValueError, RecursionError) as error:
        raise EvidenceError("invalid_json") from error
    encoded = canonical_bytes(document)
    if require_canonical and payload != encoded:
        raise EvidenceError("noncanonical_encoding")
    return document
