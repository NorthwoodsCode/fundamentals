"""A deliberately small JSON Schema validator: the subset that OpenAPI documents actually use.

In a workplace you would reach for jsonschema, pydantic or openapi-core. This one exists so the
example runs with nothing installed, and so you can see that "validate against the contract" is
not magic: walk the schema and the data together and collect (pointer, message) pairs.

Supported: type (including lists such as ["string", "null"]), enum, const, required, properties,
additionalProperties: false, items, minItems, maxItems, minLength, maxLength, pattern, minimum,
maximum, format email and date-time, and local $ref (keywords beside a $ref are ignored). Nothing
else, on purpose. Patterns are matched as ECMA-262 intends: a trailing $ means end of string,
not "before a final newline" as Python's re would have it.
"""

import re
from typing import Any

Errors = list[tuple[str, str]]  # (JSON pointer, message)

FORMATS = {
    "email": re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+\Z"),
    "date-time": re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})\Z"),
}
PYTHON_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def is_type(value: Any, name: str) -> bool:
    if name == "integer":  # JSON Schema: 25.0 is an integer, True is not
        if isinstance(value, float):
            return value.is_integer()
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, int | float) and not isinstance(value, bool)
    return isinstance(value, PYTHON_TYPES[name])


def anchored(pattern: str) -> str:
    """A trailing $ in a contract pattern means end of string, so compile it as \\Z."""
    if pattern.endswith("$") and not pattern.endswith("\\$"):
        return pattern[:-1] + r"\Z"
    return pattern


def escape(name: str) -> str:
    """RFC 6901: ~ and / inside a property name are escaped in a JSON pointer."""
    return name.replace("~", "~0").replace("/", "~1")


class Validator:
    """Validates values against schemas inside one document, resolving "#/..." references."""

    def __init__(self, document: dict[str, Any]) -> None:
        self.document = document

    def resolve(self, node: dict[str, Any]) -> dict[str, Any]:
        for _hop in range(32):  # a $ref chain this long is a cycle
            if "$ref" not in node:
                return node
            target: Any = self.document
            for part in node["$ref"].removeprefix("#/").split("/"):
                target = target[part.replace("~1", "/").replace("~0", "~")]
            node = target
        raise ValueError(f"$ref chain too deep at {node.get('$ref')}")

    def errors(self, value: Any, schema: dict[str, Any], pointer: str = "") -> Errors:
        schema = self.resolve(schema)
        declared = schema.get("type")
        if declared is not None:
            allowed = [declared] if isinstance(declared, str) else declared
            if not any(is_type(value, name) for name in allowed):
                return [(pointer, f"must be {' or '.join(allowed)}")]
        if "enum" in schema and value not in schema["enum"]:
            return [(pointer, f"must be one of {schema['enum']}")]
        if "const" in schema and value != schema["const"]:
            return [(pointer, f"must be {schema['const']!r}")]
        if isinstance(value, str):
            return self._string(value, schema, pointer)
        if isinstance(value, int | float) and not isinstance(value, bool):
            return self._number(value, schema, pointer)
        if isinstance(value, list):
            return self._array(value, schema, pointer)
        if isinstance(value, dict):
            return self._object(value, schema, pointer)
        return []

    def _string(self, value: str, schema: dict[str, Any], pointer: str) -> Errors:
        found: Errors = []
        if "minLength" in schema and len(value) < schema["minLength"]:
            found.append((pointer, f"must be at least {schema['minLength']} characters"))
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            found.append((pointer, f"must be at most {schema['maxLength']} characters"))
        if "pattern" in schema and not re.search(anchored(schema["pattern"]), value):
            found.append((pointer, f"must match {schema['pattern']}"))
        known_format = FORMATS.get(schema.get("format", ""))
        if known_format and not known_format.match(value):
            found.append((pointer, f"must be a valid {schema['format']}"))
        return found

    def _number(self, value: float, schema: dict[str, Any], pointer: str) -> Errors:
        found: Errors = []
        if "minimum" in schema and value < schema["minimum"]:
            found.append((pointer, f"must be >= {schema['minimum']}"))
        if "maximum" in schema and value > schema["maximum"]:
            found.append((pointer, f"must be <= {schema['maximum']}"))
        return found

    def _array(self, value: list[Any], schema: dict[str, Any], pointer: str) -> Errors:
        found: Errors = []
        if "minItems" in schema and len(value) < schema["minItems"]:
            found.append((pointer, f"must have at least {schema['minItems']} items"))
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            found.append((pointer, f"must have at most {schema['maxItems']} items"))
        if "items" in schema:
            for index, item in enumerate(value):
                found += self.errors(item, schema["items"], f"{pointer}/{index}")
        return found

    def _object(self, value: dict[str, Any], schema: dict[str, Any], pointer: str) -> Errors:
        found: Errors = []
        properties = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                found.append((f"{pointer}/{escape(name)}", "is required"))
        for name, item in value.items():
            if name in properties:
                found += self.errors(item, properties[name], f"{pointer}/{escape(name)}")
            elif schema.get("additionalProperties") is False:
                found.append((f"{pointer}/{escape(name)}", "is not allowed"))
        return found
