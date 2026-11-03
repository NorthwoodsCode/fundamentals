"""Before: a code-first API. The handlers are the only truth, and the docs are a wiki page.

Run it:  python3 -m apis.contract_first_openapi.python.before
"""

import json
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, urlsplit

WIKI_PAGE = """\
# Orders API  (team wiki, last edited: a while ago)

POST /orders              body: {"email": ..., "lines": [{"sku": ..., "qty": ..., "price": ...}]}
GET  /orders/<id>         the order, or null if there is no such order
GET  /orders              optional ?status=paid
POST /orders/<id>/cancel
Errors come back as {"error": "..."}.
"""
# The page was right once. Since then: email -> customer_email, qty -> quantity, price in dollars
# -> unit_price_cents, and three endpoints grew three error shapes. Nothing checks the page.


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b""


@dataclass(frozen=True)
class Response:
    status: int
    body: Any = None
    media_type: str = "application/json"


class OrdersApi:
    """Routing by hand, validation by accident, errors by whoever wrote that endpoint."""

    def __init__(self) -> None:
        self.orders: dict[str, dict[str, Any]] = {}
        self.counter = 0

    def handle(self, request: Request) -> Response:
        url = urlsplit(request.path)
        parts = url.path.strip("/").split("/")
        if request.method == "POST" and parts == ["orders"]:
            return self.create(request.body)
        if request.method == "GET" and parts == ["orders"]:
            return self.list(dict(parse_qsl(url.query)))
        if request.method == "GET" and len(parts) == 2 and parts[0] == "orders":
            return Response(200, self.orders.get(parts[1]))  # unknown id: a 200 with null in it
        if request.method == "POST" and len(parts) == 3 and parts[2] == "cancel":
            return self.cancel(parts[1])
        return Response(404, "not found", media_type="text/plain")

    def create(self, raw: bytes) -> Response:
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            return Response(400, {"error": "bad json"})
        if "customer_email" not in body:  # the wiki still says "email"
            return Response(400, {"error": "missing customer_email"})
        lines = body.get("lines") or []
        if not lines:
            return Response(400, {"error": "lines required"})
        try:
            total = sum(line["quantity"] * line["unit_price_cents"] for line in lines)
        except (KeyError, TypeError) as exc:  # a client typo becomes a 500 with a Python repr in it
            return Response(500, {"message": f"server error: {exc!r}"})
        self.counter += 1
        order = {
            "id": str(self.counter),
            "customer_email": body["customer_email"],
            "lines": lines,
            "total": total,
            "status": "pending",
        }
        self.orders[order["id"]] = order
        return Response(200, order)  # 200, not 201, and no Location header

    def list(self, query: dict[str, str]) -> Response:
        wanted = query.get("status")
        items = [o for o in self.orders.values() if wanted is None or o["status"] == wanted]
        return Response(200, items)  # a bare array: no room for paging without breaking clients

    def cancel(self, order_id: str) -> Response:
        order = self.orders.get(order_id)
        if order is None:
            return Response(404, {"detail": "no such order"})  # a second error shape
        if order["status"] == "shipped":
            # a third error shape, and a 400 for what is really a state conflict
            return Response(400, {"code": "SHIPPED", "msg": "cannot cancel a shipped order"})
        order["status"] = "cancelled"
        return Response(200, order)


def show(api: OrdersApi, method: str, path: str, body: Any = None) -> Response:
    raw = b"" if body is None else json.dumps(body).encode()
    response = api.handle(Request(method, path, {}, raw))
    print(f"  {method} {path} -> {response.status} {json.dumps(response.body)}")
    return response


def main() -> None:
    print(WIKI_PAGE)
    api = OrdersApi()
    wiki_shape = {"email": "ada@example.com", "lines": [{"sku": "MUG-01", "qty": 2, "price": 12.5}]}
    half_fixed = {**wiki_shape, "customer_email": wiki_shape.pop("email")}
    correct = {
        "customer_email": "ada@example.com",
        "lines": [{"sku": "MUG-01", "quantity": 2, "unit_price_cents": 1250}],
    }
    print("a new teammate follows the wiki:")
    show(api, "POST", "/orders", {"email": "ada@example.com", **wiki_shape})
    print("...renames email after grepping the handler:")
    show(api, "POST", "/orders", half_fixed)
    print("...gets a 500 with a Python repr for a typo. third try, after reading the handler:")
    show(api, "POST", "/orders", correct)
    show(api, "GET", "/orders/999")
    show(api, "POST", "/orders/999/cancel")
    api.orders["1"]["status"] = "shipped"
    show(api, "POST", "/orders/1/cancel")
    print("\nthree error shapes, a 200 for a missing order, a 500 for a client typo, and a wiki")
    print("nobody trusts. the real contract is the source code, and every consumer has to read it.")


if __name__ == "__main__":
    main()
