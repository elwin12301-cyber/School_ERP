"""The running API must match the contract files of all features exactly."""

import os
import re
from pathlib import Path

import pytest
import yaml

from erp.core.request_context import OPEN_ACCESS

SPECS = Path(os.environ.get("ERP_SPECS", Path(__file__).parents[3] / "specs"))
CONTRACTS = sorted(SPECS.glob("*/contracts/openapi.yaml"))
METHODS = {"get", "post", "put", "patch", "delete"}
# These widen what other operations show or allow. No operation asks for them by themselves.
DETAIL_PERMISSIONS = {"student.view_all", "student.view_contacts", "attendance.correct"}
# Operations in a contract that are not built yet. This list may only shrink.
UNBUILT: set[str] = {
    "addApplicantDocument",
    "addEnquiry",
    "addMyDocument",
    "admitApplicant",
    "answerOffer",
    "askApplicantRefund",
    "checkApplicantDocument",
    "closeApplication",
    "createAdmissionRound",
    "decideApplicantRefund",
    "decideApplications",
    "deleteAdmissionRound",
    "downloadApplicantDocument",
    "downloadApplications",
    "enterApplication",
    "getAdmissionNotice",
    "getAdmissionReport",
    "getAdmissionSettings",
    "getApplicantPayment",
    "getApplicantReceipt",
    "getApplication",
    "getMyApplication",
    "getMyReceipt",
    "getRoundSeats",
    "getWaitingList",
    "givePlaces",
    "holdDraw",
    "listAdmissionRounds",
    "listApplicantFees",
    "listApplicantRefunds",
    "listApplications",
    "listApplySchools",
    "listDraws",
    "listEnquiries",
    "listResults",
    "listSteps",
    "newApplicationCode",
    "openApplication",
    "orderWaitingList",
    "overrideCheck",
    "proposeAdmission",
    "recordOfferAnswer",
    "removeRoundClass",
    "requestDocument",
    "saveAdmissionNotice",
    "saveAdmissionSettings",
    "saveResult",
    "saveRoundClass",
    "saveStep",
    "sendApplication",
    "sendEnquiry",
    "startApplicantPayment",
    "takeApplicantFee",
    "updateAdmissionRound",
    "updateApplication",
    "updateEnquiry",
    "withdrawMyApplication",
}


@pytest.fixture(scope="module")
def documents(app):
    return [yaml.safe_load(p.read_text("utf-8")) for p in CONTRACTS], app.openapi()


def operations(document, prefix=""):
    return {
        (method, path.removeprefix(prefix)): op
        for path, item in document["paths"].items()
        for method, op in item.items()
        if method in METHODS
    }


def wanted_operations(contracts):
    """Each operation with the contract that describes it. No operation may appear twice."""
    result, ids = {}, []
    for contract in contracts:
        for key, op in operations(contract).items():
            assert key not in result, f"{key} is in two contracts"
            ids.append(op["operationId"])
            if op["operationId"] not in UNBUILT:
                result[key] = (contract, op)
    assert len(ids) == len(set(ids))
    assert set(ids) >= UNBUILT
    return result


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
    contracts, actual = documents
    wanted, built = wanted_operations(contracts), operations(actual, "/api/v1")
    assert wanted.keys() == built.keys()
    for key, (_, op) in wanted.items():
        assert built[key]["operationId"] == op["operationId"], key
        assert built[key]["x-permission"] == op["x-permission"], key


def test_same_requests_and_responses(documents):
    contracts, actual = documents
    built = operations(actual, "/api/v1")
    problems = []
    for key, (contract, op) in wanted_operations(contracts).items():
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
    contracts, _ = documents
    tables = "\n".join((p.parent / "permissions.md").read_text("utf-8") for p in CONTRACTS)
    documented = set(re.findall(r"^\| `([a-z]+\.[a-z_]+)`", tables, re.M))
    used = {op["x-permission"] for c in contracts for op in operations(c).values()}
    assert not used & DETAIL_PERMISSIONS
    assert used - OPEN_ACCESS == documented - DETAIL_PERMISSIONS
    assert documented >= DETAIL_PERMISSIONS
