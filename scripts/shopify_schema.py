"""Cuts what this project asks for out of the schema that Shopify publishes for its Admin API.

The pipeline runs it and checks that lab/shopify/admin.graphql stays the same. So the stand-in
answers no question that the real API would not understand.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import tarfile
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx2
from graphql import build_client_schema, print_schema

TARGET = Path(__file__).parents[1] / "lab" / "shopify" / "admin.graphql"
VERSION = "2026-10"
PACKAGE = "https://registry.npmjs.org/@shopify/dev-mcp/-/dev-mcp-1.19.8.tgz"
SHA512 = (
    "1b5a254bd47c5da935553fbc8eeb559b717553f3046bb136d028b5526d470deb"
    "5bac7497ec33c22210319242a1867f146610ca85a3fb099a6b9ec4a0b50b2483"
)

KEEP: dict[str, set[str]] = {
    "QueryRoot": {"orders"},
    "OrderConnection": {"nodes", "pageInfo"},
    "PageInfo": {"hasNextPage", "endCursor"},
    "Order": {
        "id",
        "name",
        "createdAt",
        "updatedAt",
        "cancelledAt",
        "test",
        "checkoutToken",
        "subtotalPriceSet",
        "totalShippingPriceSet",
    },
    "MoneyBag": {"shopMoney"},
    "MoneyV2": {"amount", "currencyCode"},
    "CurrencyCode": {"EUR"},
    # The first is what Shopify takes if a query names none.
    "OrderSortKeys": {"PROCESSED_AT", "CREATED_AT", "UPDATED_AT"},
}
KEEP_ARGUMENTS = {"first", "after", "query", "sortKey"}
SCALARS = {"ID", "String", "Int", "Boolean", "DateTime", "Decimal"}


def download() -> dict[str, Any]:
    archive = httpx2.get(PACKAGE, timeout=60).raise_for_status().content
    if hashlib.sha512(archive).hexdigest() != SHA512:
        raise SystemExit(f"{PACKAGE} is not the file that this script was written for")
    with tarfile.open(fileobj=BytesIO(archive)) as package:
        member = package.extractfile(f"package/dist/data/admin_{VERSION}.json.gz")
        if member is None:
            raise SystemExit(f"the package has no Admin API {VERSION}")
        schema: dict[str, Any] = json.loads(gzip.decompress(member.read()))
    return schema.get("data", schema)["__schema"]  # type: ignore[no-any-return]


def cut(schema: dict[str, Any]) -> dict[str, Any]:
    types = []
    for each in schema["types"]:
        name = each["name"]
        if name in SCALARS or name.startswith("__"):
            types.append(each)
        elif name in KEEP:
            types.append(each | _members(each, KEEP[name]))
    return {
        "queryType": {"name": "QueryRoot"},
        "mutationType": None,
        "subscriptionType": None,
        "types": types,
        "directives": [],
    }


def _members(each: dict[str, Any], keep: set[str]) -> dict[str, Any]:
    if each["kind"] == "ENUM":
        return {"enumValues": [value for value in each["enumValues"] if value["name"] in keep]}
    fields = [field for field in each["fields"] if field["name"] in keep]
    missing = keep - {field["name"] for field in fields}
    if missing:
        raise SystemExit(f"{each['name']} has no {', '.join(sorted(missing))} in {VERSION}")
    return {"fields": [field | {"args": _arguments(field)} for field in fields], "interfaces": []}


def _arguments(field: dict[str, Any]) -> list[dict[str, Any]]:
    """Without their descriptions, because the one of `query` is longer than all the rest."""
    return [
        argument | {"description": None}
        for argument in field["args"]
        if argument["name"] in KEEP_ARGUMENTS
    ]


def main() -> None:
    schema = build_client_schema({"__schema": cut(download())})  # type: ignore[typeddict-item]
    head = f"# Shopify's Admin API {VERSION}, cut down by scripts/shopify_schema.py."
    TARGET.write_text(f"{head}\n\n{print_schema(schema)}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
