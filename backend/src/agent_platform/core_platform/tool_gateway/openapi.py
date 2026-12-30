"""Offline, bounded OpenAPI import. No remote references or upstream requests."""

import json
import re

import yaml

from agent_platform.core_platform.platform_services.i18n import Locale
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.tool_gateway.translations import messages


def preview(content: str, *, locale: Locale = "zh-CN") -> dict:
    if len(content.encode()) > 1_000_000:
        raise DomainError("openapi_file_too_large", 422)
    try:
        doc = yaml.safe_load(content)
        # Bound expanded YAML aliases before serialization allocates their expansion.
        remaining = 20000
        active = set()

        def inspect(value, depth=0):
            nonlocal remaining
            remaining -= 1
            if remaining < 0 or depth > 32:
                raise ValueError()
            if isinstance(value, (dict, list)):
                identity = id(value)
                if identity in active:
                    raise ValueError()
                active.add(identity)
                for child in value.values() if isinstance(value, dict) else value:
                    inspect(child, depth + 1)
                active.remove(identity)

        inspect(doc)
        encoded = json.dumps(doc)
        if (
            len(encoded) > 2_000_000
            or not isinstance(doc, dict)
            or not str(doc.get("openapi", "")).startswith("3.")
        ):
            raise ValueError()
    except (ValueError, TypeError, RecursionError, yaml.YAMLError):
        raise DomainError("invalid_openapi_document", 422) from None

    def dereference(value):
        seen = set()
        while isinstance(value, dict) and "$ref" in value:
            ref = value["$ref"]
            if (
                not isinstance(ref, str)
                or not ref.startswith("#/")
                or ref in seen
                or len(seen) > 15
            ):
                raise ValueError(
                    messages.text("external_or_circular_references_are_unsupported", locale)
                )
            seen.add(ref)
            value = doc
            for part in ref[2:].split("/"):
                value = value[part.replace("~1", "/").replace("~0", "~")]
        return value

    def expand_schema(value, refs=(), depth=0):
        if depth > 24:
            raise ValueError(messages.text("schema_nesting_exceeds_the_limit", locale))
        if isinstance(value, dict):
            if "$ref" in value:
                ref = value["$ref"]
                if ref in refs:
                    raise ValueError(
                        messages.text("circular_schema_references_are_unsupported", locale)
                    )
                return expand_schema(dereference(value), (*refs, ref), depth + 1)
            return {k: expand_schema(v, refs, depth + 1) for k, v in value.items()}
        if isinstance(value, list):
            return [expand_schema(v, refs, depth + 1) for v in value]
        return value

    paths = doc.get("paths", {})
    if not isinstance(paths, dict) or len(paths) > 500:
        raise DomainError("invalid_openapi_paths", 422)
    items, skipped, names = [], [], set()
    for path, raw in paths.items():
        try:
            item = dereference(raw)
            if not isinstance(item, dict):
                raise TypeError(messages.text("invalid_path_definition", locale))
            for method, operation in item.items():
                if method not in {
                    "get",
                    "post",
                    "put",
                    "patch",
                    "delete",
                    "head",
                    "options",
                    "trace",
                }:
                    continue
                reason = None
                if method not in {"get", "post"}:
                    reason = messages.text("only_get_and_post_are_supported", locale)
                elif "{" in path or "}" in path:
                    reason = messages.text("dynamic_path_parameters_are_unsupported", locale)
                if reason:
                    skipped.append({"path": path, "method": method.upper(), "reason": reason})
                    continue
                try:
                    operation = dereference(operation)
                    properties, required = {}, []
                    if method == "get" and operation.get("requestBody"):
                        raise ValueError(
                            messages.text("get_request_bodies_are_unsupported", locale)
                        )
                    if operation.get("servers") or item.get("servers"):
                        raise ValueError(
                            messages.text("configure_operation_servers_manually", locale)
                        )
                    for param in item.get("parameters", []) + operation.get("parameters", []):
                        if method == "post":
                            raise ValueError(
                                messages.text(
                                    "use_a_json_body_for_post_without_query_parameters", locale
                                )
                            )
                        param = dereference(param)
                        if param.get("in") != "query":
                            raise ValueError(
                                messages.text(
                                    "only_query_parameters_are_supported_configure_other_parameters_manually",
                                    locale,
                                )
                            )
                        schema = dereference(param.get("schema", {}))
                        if schema.get("type") not in {"string", "integer", "number", "boolean"}:
                            raise ValueError(
                                messages.text("only_scalar_query_parameters_are_supported", locale)
                            )
                        if "$ref" in json.dumps(schema):
                            raise ValueError(
                                messages.text("expand_nested_schema_references_manually", locale)
                            )
                        name = param["name"]
                        properties[name] = {
                            **schema,
                            **(
                                {"description": param["description"]}
                                if param.get("description")
                                else {}
                            ),
                        }
                        if param.get("required"):
                            required.append(name)
                    parameters = {
                        "type": "object",
                        "properties": properties,
                        "required": list(dict.fromkeys(required)),
                        "additionalProperties": False,
                    }
                    if method == "post" and operation.get("requestBody"):
                        request_body = dereference(operation["requestBody"])
                        media = request_body.get("content", {}).get("application/json")
                        if not media:
                            raise ValueError(
                                messages.text("post_requires_an_application_json_body", locale)
                            )
                        parameters = expand_schema(media.get("schema", {}))
                        if parameters.get("type") != "object":
                            raise ValueError(
                                messages.text("post_body_must_be_a_json_object", locale)
                            )
                        parameters.setdefault("additionalProperties", False)
                    name = re.sub(
                        r"[^a-zA-Z0-9_]",
                        "_",
                        operation.get("operationId") or method + "_" + path.strip("/"),
                    )[:55]
                    if not name or not name[0].isalpha():
                        name = "api_" + name
                    original = name
                    n = 2
                    while name in names:
                        name = original + "_" + str(n)
                        n += 1
                    names.add(name)
                    items.append(
                        {
                            "name": name,
                            "display_name": str(operation.get("summary") or name)[:64],
                            "description": str(
                                operation.get("description") or operation.get("summary") or name
                            )[:1000],
                            "relative_path": path,
                            "method": method.upper(),
                            "parameters": parameters,
                        }
                    )
                except (ValueError, KeyError, TypeError, AttributeError) as exc:
                    skipped.append(
                        {"path": path, "method": method.upper(), "reason": str(exc)[:150]}
                    )
        except (ValueError, KeyError, TypeError, AttributeError):
            skipped.append(
                {
                    "path": str(path),
                    "method": "—",
                    "reason": messages.text("could_not_parse_the_path_definition", locale),
                }
            )
    servers = doc.get("servers") or []
    if not isinstance(servers, list):
        raise DomainError("invalid_openapi_document", 422)
    base = servers[0].get("url", "") if servers and isinstance(servers[0], dict) else ""
    if not isinstance(base, str):
        raise DomainError("invalid_openapi_document", 422)
    info = doc.get("info") if isinstance(doc.get("info"), dict) else {}
    return {
        "name": str(info.get("title") or messages.text("imported_tools", locale))[:64],
        "description": str(info.get("description") or "")[:200],
        "base_url": base,
        "items": items[:100],
        "skipped": skipped,
        "truncated": len(items) > 100,
    }


def export_document(group, rows):
    paths = {}
    for row in rows:
        spec = row["spec"]
        schema = spec.get("parameters", {})
        path = row["relative_path"]
        method = spec.get("method", "GET").lower()
        operations = paths.setdefault(path, {})
        if method in operations:
            raise DomainError("duplicate_paths_cannot_export_openapi", 409)
        operation = {
            "operationId": row["name"],
            "summary": row["display_name"],
            "description": spec["description"],
            "responses": {
                "200": {
                    "description": "Successful JSON response",
                    "content": {"application/json": {"schema": spec.get("response_schema") or {}}},
                }
            },
        }
        if method == "post":
            operation["requestBody"] = {
                "required": True,
                "content": {"application/json": {"schema": schema}},
            }
        else:
            operation["parameters"] = [
                {
                    "name": name,
                    "in": "query",
                    "required": name in schema.get("required", []),
                    "schema": value,
                }
                for name, value in schema.get("properties", {}).items()
            ]
        operations[method] = operation
    return {
        "openapi": "3.0.3",
        "info": {"title": group["name"], "description": group["description"], "version": "1.0.0"},
        "servers": [{"url": group["spec"]["url"]}],
        "paths": paths,
    }
