"""After: the OpenAPI document is the contract. The server routes, validates, documents and mocks
itself from it, and consumers build against its examples before any handler exists.

app.py is the contract-driven pipeline, the part a framework would give you. This file is what a
team writes: handlers registered against the contract by operationId, and a walkthrough.

Run it:  python3 -m apis.contract_first_openapi.python.after        # scripted walkthrough
         python3 -m apis.contract_first_openapi.python.serve 8000   # live server, docs at /docs
"""

import json
import re
import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from .app import JSON, PROBLEM, App, Problem, Request, Response, load_spec
from .docs import render_docs

CURSOR = r"[0-9]{1,9}"  # the only cursors this server ever issues; anything else is not ours


@dataclass
class Store:
    """In memory and single process. A real store is a database with its own concurrency control."""

    orders: dict[str, dict[str, Any]] = field(default_factory=dict)


# --- the implementation, registered against the contract by operationId -------------------


def build_app(
    spec: dict[str, Any] | None = None, store: Store | None = None, **options: Any
) -> App:
    """One handler per operationId. Routing, validation, errors and docs come from the pipeline."""
    app = App(spec or load_spec(), **options)
    db = store if store is not None else Store()

    def find(order_id: str) -> dict[str, Any]:
        if order_id not in db.orders:
            raise Problem(404, f"no order {order_id}")
        return db.orders[order_id]

    @app.operation("createOrder")
    def create_order(params: dict[str, Any], body: Any) -> Response:
        total = sum(line["quantity"] * line["unit_price_cents"] for line in body["lines"])
        order = {
            "order_id": f"ord_{secrets.token_hex(3)}",
            "customer_email": body["customer_email"],
            "lines": body["lines"],
            "total_cents": total,
            "status": "pending",
            "created_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        db.orders[order["order_id"]] = order
        return Response(201, order, {"Location": f"/orders/{order['order_id']}"})

    @app.operation("getOrder")
    def get_order(params: dict[str, Any], body: Any) -> Response:
        return Response(200, find(params["order_id"]))

    @app.operation("listOrders")
    def list_orders(params: dict[str, Any], body: Any) -> Response:
        wanted = params.get("status")
        snapshot = list(db.orders.values())  # the server is threaded; never iterate a live dict
        orders = [o for o in reversed(snapshot) if wanted in (None, o["status"])]
        cursor = params.get("cursor", "0")
        if not re.fullmatch(CURSOR, cursor):  # opaque to clients, but the server must distrust it
            raise Problem(400, "unknown cursor", [("/query/cursor", "was not issued by this API")])
        start, limit = int(cursor), params["limit"]
        next_cursor = str(start + limit) if start + limit < len(orders) else None
        page = {"items": orders[start : start + limit], "next_cursor": next_cursor}
        return Response(200, page)

    @app.operation("cancelOrder")
    def cancel_order(params: dict[str, Any], body: Any) -> Response:
        order = find(params["order_id"])
        if order["status"] == "shipped":
            raise Problem(409, f"{order['order_id']} has shipped; start a return instead")
        order["status"] = "cancelled"
        return Response(200, order)

    return app


# --- the walkthrough -----------------------------------------------------------------------


def show(app: App, method: str, path: str, body: Any = None, content_type: str = JSON) -> Response:
    """Print one exchange the way you would read it in a terminal."""
    if body is None:
        request = Request(method, path)
    else:
        raw = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        request = Request(method, path, {"content-type": content_type}, raw)
    response = app.handle(request)
    headers = "".join(f"  {name}: {value}" for name, value in response.headers.items())
    print(f"  {method} {path} -> {response.status}{headers}")
    payload = response.body
    if response.media_type == PROBLEM:
        print(f"    {payload['title']}: {payload['detail']}")
        for error in payload.get("errors", []):
            print(f"      {error['pointer']}  {error['message']}")
    elif isinstance(payload, dict | list):
        print(f"    {json.dumps(payload)[:120]}")
    return response


def main() -> None:
    spec = load_spec()
    new_order = {
        "customer_email": "ada@example.com",
        "lines": [{"sku": "MUG-01", "quantity": 2, "unit_price_cents": 1250}],
    }
    print("1. The contract exists before any code. This is what consumers read and review:\n")
    print(render_docs(spec))

    print("\n2. Mock mode answers from the contract's examples, so the frontend can start today:")
    mock = App(spec, mock=True)
    show(mock, "GET", "/orders/ord_7f3k2a")
    show(mock, "POST", "/orders", new_order)
    show(mock, "POST", "/orders", {"lines": []})

    print("\n3. The real implementation, held to the same document:")
    store = Store()
    app = build_app(spec, store)
    order_id = show(app, "POST", "/orders", new_order).body["order_id"]
    bad_line = {"sku": "MUG-01", "quantity": 0, "unit_price_cents": 1250, "colour": "red"}
    show(app, "POST", "/orders", {"customer_email": "ada@example.com", "lines": [bad_line]})
    show(app, "POST", "/orders", "sku=MUG-01&quantity=2", content_type="text/plain")
    show(app, "GET", "/orders/ord_000000")
    show(app, "GET", "/orders?limit=0")
    show(app, "GET", "/orders?limti=5")
    show(app, "DELETE", "/orders")
    show(app, "POST", f"/orders/{order_id}/cancel")
    show(app, "GET", "/orders?status=cancelled&limit=1")

    print("\n4. A handler drifts and returns the total as a dollar string. The contract objects:")
    drifted = build_app(spec, store)

    @drifted.operation("getOrder")
    def get_order_in_dollars(params: dict[str, Any], body: Any) -> Response:
        return Response(200, {**store.orders[params["order_id"]], "total_cents": "25.00"})

    show(drifted, "GET", f"/orders/{order_id}")
    print("\nOne document drives routing, validation, errors, docs, mocks and contract tests.")


if __name__ == "__main__":
    main()
