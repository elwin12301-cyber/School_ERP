"""The running API must match contracts/openapi.yaml exactly."""

import os
import re
from pathlib import Path

import pytest
import yaml

SPECS = Path(os.environ.get("ERP_SPECS", Path(__file__).parents[3] / "specs"))
FEATURE = SPECS / "001-tenant-identity-access" / "contracts"
METHODS = {"get", "post", "put", "patch", "delete"}


@pytest.fixture(scope="module")
def documents(app):
    contract = yaml.safe_load((FEATURE / "openapi.yaml").read_text("utf-8"))
    return contract, app.openapi()


def operations(document, prefix=""):
    return {
        (method, path.removeprefix(prefix)): op
        for path, item in document["paths"].items()
        for method, op in item.items()
        if method in METHODS
    }


def resolve(document, schema):
    while "$ref" in schema:
        node = document
        for part in schema["$ref"].removeprefix("#/").split("/"):
            node = node[part]
        schema = node
    options = [o for o in schema.get("anyOf", []) if o.get("type") != "null"]
    return resolve(document, options[0]) if len(options) == 1 else schema


def shape(document, schema, depth=0):
    """Property names and nesting, which is what a client depends on."""
    schema = resolve(document, schema)
    if depth > 6:
        return "..."
    if "properties" in schema:
        return {k: shape(document, v, depth + 1) for k, v in sorted(schema["properties"].items())}
    if "items" in schema:
        return [shape(document, schema["items"], depth + 1)]
    kind = schema.get("type")
    if isinstance(kind, list):
        kind = next(k for k in kind if k != "null")
    return kind or ("string" if "enum" in schema else "object")


def body(document, holder):
    content = (holder or {}).get("content", {})
    media = content.get("application/json") or content.get("multipart/form-data")
    return shape(document, media["schema"]) if media and media.get("schema") else None


def test_same_operations_and_permissions(documents):
    contract, actual = documents
    wanted, built = operations(contract), operations(actual, "/api/v1")
    assert wanted.keys() == built.keys()
    assert len(wanted) == 60
    for key, op in wanted.items():
        assert built[key]["operationId"] == op["operationId"], key
        assert built[key]["x-permission"] == op["x-permission"], key


def test_same_requests_and_responses(documents):
    contract, actual = documents
    built = operations(actual, "/api/v1")
    problems = []
    for key, op in operations(contract).items():
        other = built[key]
        success = next(iter(op["responses"]))
        if success not in other["responses"]:
            problems.append((key, "status", success, list(other["responses"])))
            continue
        pairs = {
            "request": (op.get("requestBody"), other.get("requestBody")),
            "response": (op["responses"][success], other["responses"][success]),
        }
        for name, (a, b) in pairs.items():
            left, right = body(contract, a), body(actual, b)
            if left != right:
                problems.append((key, name, left, right))
        names = lambda document, item: {  # noqa: E731
            p["name"] for p in (resolve(document, q) for q in item.get("parameters", []))
        }
        if names(contract, op) != names(actual, other):
            problems.append((key, "parameters", names(contract, op), names(actual, other)))
    assert not problems, "\n".join(map(str, problems))


def test_every_permission_is_documented(documents):
    contract, _ = documents
    table = (FEATURE / "permissions.md").read_text("utf-8")
    documented = set(re.findall(r"^\| `([\w.]+)`", table, re.M))
    used = {op["x-permission"] for op in operations(contract).values()}
    assert used - {"public", "partial", "session"} == documented
