import json
import re


def finding(check_id, severity, hint):
    return {"id": check_id, "severity": severity, "hint": hint}


def check_schema(node, path, issues):
    if "type" not in node and "enum" not in node and "$ref" not in node:
        issues.append(finding("missing-param-type", "error", f"Set a type for {path}."))
    if node.get("type") == "object":
        if not node.get("properties"):
            issues.append(finding("untyped-object", "warning", f"Define properties for {path}."))
        for child, value in node.get("properties", {}).items():
            if not value.get("description"):
                issues.append(finding("missing-param-description", "warning", f"Describe {path}.{child}."))
            check_schema(value, f"{path}.{child}", issues)
    if node.get("type") == "array" and isinstance(node.get("items"), dict):
        check_schema(node["items"], f"{path}[]", issues)


def lint_tools(tools):
    results = {tool.name: [] for tool in tools}
    names = set()
    for tool in tools:
        issues = results[tool.name]
        if tool.name in names:
            issues.append(finding("duplicate-tool-name", "error", "Give each tool a unique name."))
        names.add(tool.name)
        if not re.fullmatch(r"[a-z][a-z0-9]*(?:[_-][a-z0-9]+)*", tool.name):
            issues.append(finding("name-style", "warning", "Use snake_case or kebab-case."))
        description = tool.description or ""
        if not description:
            issues.append(finding("missing-description", "error", "Describe what this tool does."))
        elif len(description) < 20:
            issues.append(finding("short-description", "warning", "Describe the tool in at least 20 characters."))
        elif len(description) > 1500:
            issues.append(finding("long-description", "warning", "Keep the description to 1,500 characters or fewer."))
        if tool.annotations is None:
            issues.append(finding("no-annotations", "info", "Mark whether this tool reads or writes data."))
        schema = tool.inputSchema or {}
        properties = schema.get("properties", {})
        # No "required" list is fine when every parameter has a default. It's
        # ambiguous when some don't: the client can't tell what it must send.
        if "required" not in schema and any(
            isinstance(p, dict) and "default" not in p for p in properties.values()
        ):
            issues.append(finding("no-required-list", "warning",
                                  "List required parameters, or give the optional ones defaults."))
        for name in schema.get("required", []):
            if name not in properties:
                issues.append(finding("required-param-not-in-properties", "error", f"Add {name} to properties or remove it from required."))

        for name, value in properties.items():
            if not value.get("description"):
                issues.append(finding("missing-param-description", "warning", f"Describe {name}."))
            check_schema(value, name, issues)
    size = sum(len(json.dumps(tool.model_dump(mode="json"))) for tool in tools) // 4
    if size > 8000:
        results.setdefault("__all__", []).append(
            finding("tool-list-size", "warning", "Shorten tool descriptions or split the server.")
        )
    return results, size
