from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
TS_TYPES = ROOT / "frontend" / "src" / "types" / "batch.ts"

OPENAPI_TO_TYPESCRIPT = {
    "AlertaDocumentoAPI": "AlertaDocumento",
    "ChecklistClienteResponse": "ChecklistCliente",
    "ChecklistItemResponse": "ChecklistItem",
    "DocumentoResponse": "DocumentoItem",
    "MensagemWhatsAppResponse": "MensagemWhatsApp",
    "MetricasBatchResponse": "MetricasBatch",
    "ProgressoBatchResponse": "ProgressoBatch",
    "UpdateDocumentoRequest": "UpdateDocumentoPayload",
}

INTERFACES = {
    "AlertaDocumentoAPI",
    "BatchResponse",
    "ChecklistClienteResponse",
    "ChecklistItemResponse",
    "DocumentoResponse",
    "HealthResponse",
    "MensagemWhatsAppResponse",
    "MetricasBatchResponse",
    "PresetChecklist",
    "ProgressoBatchResponse",
    "UpdateDocumentoRequest",
}


def _typescript_types() -> tuple[dict[str, dict[str, tuple[bool, str]]], dict[str, str]]:
    source = TS_TYPES.read_text(encoding="utf-8")
    interfaces: dict[str, dict[str, tuple[bool, str]]] = {}
    interface_pattern = re.compile(
        r"export\s+interface\s+(\w+)\s*\{(.*?)^\}", re.MULTILINE | re.DOTALL
    )
    property_pattern = re.compile(r"^\s*(\w+)(\?)?:\s*(.+?);\s*$", re.MULTILINE)
    for match in interface_pattern.finditer(source):
        fields = {
            field.group(1): (field.group(2) is not None, field.group(3).strip())
            for field in property_pattern.finditer(match.group(2))
        }
        interfaces[match.group(1)] = fields

    aliases = {
        match.group(1): match.group(2).strip()
        for match in re.finditer(
            r"export\s+type\s+(\w+)\s*=\s*(.*?);", source, re.DOTALL
        )
    }
    return interfaces, aliases


def _normalize_type(value: str) -> str:
    value = value.strip()
    if value.startswith("(") and value.endswith(")"):
        return _normalize_type(value[1:-1])
    if value.startswith("Array<") and value.endswith(">"):
        return f"array<{_normalize_type(value[6:-1])}>"
    if value.endswith("[]"):
        return f"array<{_normalize_type(value[:-2])}>"
    parts = [part.strip() for part in value.split("|") if part.strip()]
    if len(parts) > 1:
        return "union<" + ",".join(sorted(_normalize_type(part) for part in parts)) + ">"
    return value


def _schema_type(schema: dict[str, Any]) -> str:
    if "const" in schema:
        return f'"{schema["const"]}"'
    if "anyOf" in schema:
        return " | ".join(_schema_type(item) for item in schema["anyOf"])
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", maxsplit=1)[-1]
        return OPENAPI_TO_TYPESCRIPT.get(name, name)
    if "enum" in schema:
        return " | ".join(f'"{item}"' for item in schema["enum"])
    if schema.get("type") == "array":
        return f"Array<{_schema_type(schema['items'])}>"
    return {
        "boolean": "boolean",
        "integer": "number",
        "number": "number",
        "null": "null",
        "string": "string",
    }.get(schema.get("type"), "unknown")


def _contract_errors(
    openapi: dict[str, Any],
    interfaces: dict[str, dict[str, tuple[bool, str]]],
    aliases: dict[str, str],
) -> list[str]:
    errors: list[str] = []
    schemas = openapi["components"]["schemas"]
    for schema_name in sorted(INTERFACES):
        typescript_name = OPENAPI_TO_TYPESCRIPT.get(schema_name, schema_name)
        schema = schemas.get(schema_name)
        fields = interfaces.get(typescript_name)
        if schema is None or fields is None:
            errors.append(f"{schema_name}: schema ou tipo TypeScript ausente")
            continue

        schema_fields = schema.get("properties", {})
        missing = sorted(schema_fields.keys() - fields.keys())
        extra = sorted(fields.keys() - schema_fields.keys())
        errors.extend(f"{typescript_name}.{name}: campo ausente no TypeScript" for name in missing)
        errors.extend(f"{typescript_name}.{name}: campo ausente no OpenAPI" for name in extra)

        required_fields = set(schema.get("required", []))
        for field_name in schema_fields.keys() & fields.keys():
            is_optional, actual = fields[field_name]
            if field_name in required_fields and is_optional:
                errors.append(
                    f"{typescript_name}.{field_name}: TypeScript=optional, "
                    "OpenAPI=required"
                )
            actual = _expand_typescript_alias(actual, aliases)
            expected = _schema_type(schema_fields[field_name])
            expected = _expand_typescript_alias(expected, aliases)
            if _normalize_type(actual) != _normalize_type(expected):
                errors.append(
                    f"{typescript_name}.{field_name}: TypeScript={actual}, OpenAPI={expected}"
                )

    enum_aliases = {
        "BatchStatus": "BatchStatus",
        "CategoriaDocumento": "CategoriaDocumento",
        "DocumentStatus": "DocumentStatus",
    }
    schema_enum_names = {
        "BatchStatus": "BatchStatus",
        "CategoriaDocumento": "CategoriaDocumento",
        "DocumentStatus": "DocumentStatus",
    }
    for schema_name, alias_name in enum_aliases.items():
        schema = schemas.get(schema_enum_names[schema_name])
        alias = aliases.get(alias_name)
        if schema is None or alias is None:
            errors.append(f"{schema_name}: enum OpenAPI ou alias TypeScript ausente")
            continue
        actual_values = {
            part.strip().strip('"').strip("'")
            for part in alias.split("|")
            if part.strip()
        }
        expected_values = set(schema.get("enum", []))
        if actual_values != expected_values:
            errors.append(
                f"{alias_name}: valores TypeScript={sorted(actual_values)}, "
                f"OpenAPI={sorted(expected_values)}"
            )
    return errors


def _expand_typescript_alias(value: str, aliases: dict[str, str]) -> str:
    value = value.strip()
    if value.endswith("[]"):
        return f"Array<{_expand_typescript_alias(value[:-2], aliases)}>"
    if value.startswith("Array<") and value.endswith(">"):
        inner = value[6:-1].strip()
        return f"Array<{_expand_typescript_alias(inner, aliases)}>"
    if value in aliases:
        return _expand_typescript_alias(aliases[value], aliases)
    return value


def main() -> int:
    sys.path.insert(0, str(BACKEND))
    from fastapi import FastAPI

    from app.api.routes import router

    application = FastAPI()
    application.include_router(router)
    openapi = application.openapi()
    interfaces, aliases = _typescript_types()
    errors = _contract_errors(openapi, interfaces, aliases)
    if errors:
        print("XCT-03 contract mismatch:")
        print("\n".join(f"- {error}" for error in errors))
        return 1
    print("XCT-03 OpenAPI and TypeScript types match.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
