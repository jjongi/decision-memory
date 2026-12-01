"""JSON Schema(draft-07)의 필요한 부분만 구현한 검사기.

외부 패키지(jsonschema) 없이 clone 직후 바로 돌도록 표준 라이브러리만 쓴다.
지원 키워드: type, required, properties, additionalProperties(false), enum, const,
pattern, minLength, maxLength, minimum, maximum, items, minItems.
"""
import json
import re
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema" / "decision.schema.json"

_TYPES = {
    "object": dict,
    "array": list,
    "string": str,
    "boolean": bool,
    "null": type(None),
}


def load_schema(path=SCHEMA_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _is_type(value, name):
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, _TYPES[name])


def _check(value, schema, path, errors, skip_required):
    if "const" in schema and value != schema["const"]:
        errors.append("%s: %r 이어야 함 (받은 값 %r)" % (path, schema["const"], value))
    if "enum" in schema and value not in schema["enum"]:
        errors.append("%s: %s 가운데 하나여야 함 (받은 값 %r)" % (path, schema["enum"], value))
    t = schema.get("type")
    if t and not _is_type(value, t):
        errors.append("%s: %s 형이어야 함" % (path, t))
        return
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append("%s: %d자 이상이어야 함" % (path, schema["minLength"]))
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append("%s: %d자 이하여야 함" % (path, schema["maxLength"]))
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append("%s: 형식이 맞지 않음 (%s)" % (path, schema["pattern"]))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append("%s: %s 이상이어야 함" % (path, schema["minimum"]))
        if "maximum" in schema and value > schema["maximum"]:
            errors.append("%s: %s 이하여야 함" % (path, schema["maximum"]))
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append("%s: 항목이 %d개 이상이어야 함" % (path, schema["minItems"]))
        if "items" in schema:
            for i, item in enumerate(value):
                _check(item, schema["items"], "%s[%d]" % (path, i), errors, ())
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value and name not in skip_required:
                errors.append("%s: 필수 필드 '%s' 없음" % (path, name))
        if schema.get("additionalProperties") is False:
            for name in value:
                if name not in props:
                    errors.append("%s: 스키마에 없는 필드 '%s'" % (path, name))
        for name, sub in props.items():
            if name in value:
                _check(value[name], sub, "%s.%s" % (path, name), errors, ())


def validate(doc, schema=None, skip_required=()):
    """오류 문장 목록을 돌려준다. 빈 목록이면 통과.

    skip_required: 결정 후보(아직 ID가 없음)를 검사할 때 ("id",)를 넘긴다.
    """
    errors = []
    _check(doc, schema or load_schema(), "$", errors, tuple(skip_required))
    return errors
