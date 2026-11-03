"""Tests for both versions.

The code-first API can only be tested after reading its source. The contract-first API is
tested against the document, and so is the document itself.
"""

import contextlib
import http.client
import io
import json
import threading
import unittest
from collections.abc import Iterator
from typing import Any

from . import after, before, serve
from .app import HTML, JSON, METHODS, PROBLEM, App, Request, Response, load_spec
from .schema import Validator

SPEC = load_spec()
VALIDATOR = Validator(SPEC)
NEW_ORDER = {
    "customer_email": "ada@example.com",
    "lines": [{"sku": "MUG-01", "quantity": 2, "unit_price_cents": 1250}],
}
ORDER_SCHEMA = {"$ref": "#/components/schemas/Order"}
PROBLEM_SCHEMA = {"$ref": "#/components/schemas/Problem"}


def call(
    app: App, method: str, path: str, body: Any = None, content_type: str = JSON
) -> Response:
    if body is None:
        return app.handle(Request(method, path))
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    if isinstance(body, str):
        raw = body.encode()
    return app.handle(Request(method, path, {"content-type": content_type}, raw))


def operations() -> list[tuple[str, dict[str, Any], dict[str, Any]]]:
    """(template, path item, operation) for every operation in the contract."""
    return [
        (template, item, item[method])
        for template, item in SPEC["paths"].items()
        for method in METHODS
        if method in item
    ]


def property_schemas(node: Any, where: str) -> Iterator[tuple[str, dict[str, Any]]]:
    """Every property schema under a schema node, with a readable location."""
    if not isinstance(node, dict):
        return
    for name, schema in node.get("properties", {}).items():
        yield f"{where}.{name}", schema
        yield from property_schemas(schema, f"{where}.{name}")
    yield from property_schemas(node.get("items"), f"{where}[]")


class CodeFirstApiTests(unittest.TestCase):
    """Everything asserted here was learned by reading before.py. The wiki page is wrong."""

    def setUp(self) -> None:
        self.api = before.OrdersApi()

    def post(self, body: Any) -> before.Response:
        return self.api.handle(before.Request("POST", "/orders", {}, json.dumps(body).encode()))

    def test_following_the_wiki_fails_one_field_at_a_time(self) -> None:
        wiki_shape = {
            "email": "ada@example.com",
            "lines": [{"sku": "MUG-01", "qty": 2, "price": 12.5}],
        }
        response = self.post(wiki_shape)
        self.assertEqual(response.status, 400)
        self.assertEqual(response.body, {"error": "missing customer_email"})

    def test_a_client_typo_is_a_server_error_with_a_different_shape(self) -> None:
        typo = {"customer_email": "ada@example.com", "lines": [{"sku": "MUG-01", "qty": 2}]}
        response = self.post(typo)
        self.assertEqual(response.status, 500)
        self.assertEqual(list(response.body), ["message"])

    def test_a_missing_order_is_200_null(self) -> None:
        response = self.api.handle(before.Request("GET", "/orders/999"))
        self.assertEqual((response.status, response.body), (200, None))

    def test_three_endpoints_three_error_shapes(self) -> None:
        self.post(NEW_ORDER)
        self.api.orders["1"]["status"] = "shipped"
        shapes = {
            tuple(self.post({}).body),
            tuple(self.api.handle(before.Request("POST", "/orders/999/cancel")).body),
            tuple(self.api.handle(before.Request("POST", "/orders/1/cancel")).body),
        }
        self.assertEqual(shapes, {("error",), ("detail",), ("code", "msg")})


class ContractTests(unittest.TestCase):
    """The document is tested too. These run in CI whenever openapi.json changes."""

    def test_every_example_matches_its_schema(self) -> None:
        checked = 0
        for template, _item, op in operations():
            places = [VALIDATOR.resolve(raw) for raw in op["responses"].values()]
            if "requestBody" in op:
                places.append(VALIDATOR.resolve(op["requestBody"]))
            for place in places:
                for media in place.get("content", {}).values():
                    for name, example in media.get("examples", {}).items():
                        errors = VALIDATOR.errors(example["value"], media["schema"])
                        self.assertEqual(errors, [], f"{template} example {name}")
                        checked += 1
        self.assertGreaterEqual(checked, 10)

    def test_every_operation_parameter_and_property_is_described(self) -> None:
        for template, item, op in operations():
            for key in ("operationId", "summary", "description"):
                self.assertIn(key, op, template)
            for raw in [*item.get("parameters", []), *op.get("parameters", [])]:
                self.assertIn("description", VALIDATOR.resolve(raw), template)
        for name, schema in SPEC["components"]["schemas"].items():
            self.assertIn("description", schema, name)
            for where, prop in property_schemas(schema, name):
                self.assertTrue("description" in prop or "$ref" in prop, where)

    def test_every_error_response_is_a_problem(self) -> None:
        for template, _item, op in operations():
            for code, raw in op["responses"].items():
                if code.startswith("4"):
                    content = VALIDATOR.resolve(raw)["content"]
                    self.assertEqual(list(content), [PROBLEM], f"{template} {code}")

    def test_every_operation_has_a_handler(self) -> None:
        declared = {op["operationId"] for _template, _item, op in operations()}
        self.assertEqual(set(after.build_app(SPEC).handlers), declared)


class ValidatorTests(unittest.TestCase):
    DOCUMENT = {
        "paths": {"/x": {"type": "integer"}},
        "components": {"schemas": {"Id": {"type": "string", "pattern": "^ord_[a-z]+$"}}},
    }

    def errors(self, value: Any, schema: dict[str, Any]) -> list[tuple[str, str]]:
        return Validator(self.DOCUMENT).errors(value, schema)

    def test_booleans_are_not_integers_but_integral_floats_are(self) -> None:
        self.assertEqual(self.errors(True, {"type": "integer"}), [("", "must be integer")])
        self.assertEqual(self.errors(25.0, {"type": "integer"}), [])
        self.assertEqual(self.errors(25.5, {"type": "integer"}), [("", "must be integer")])

    def test_type_lists_allow_null(self) -> None:
        self.assertEqual(self.errors(None, {"type": ["string", "null"]}), [])

    def test_required_and_unknown_properties_get_escaped_pointers(self) -> None:
        schema = {
            "type": "object",
            "required": ["a"],
            "properties": {"a": {"type": "integer"}},
            "additionalProperties": False,
        }
        expected = [("/a", "is required"), ("/b~1c", "is not allowed")]
        self.assertEqual(self.errors({"b/c": 1}, schema), expected)

    def test_nested_items_get_indexed_pointers(self) -> None:
        schema = {"type": "array", "items": {"type": "integer", "minimum": 1}}
        self.assertEqual(self.errors([1, 0], schema), [("/1", "must be >= 1")])

    def test_local_refs_resolve_with_json_pointer_escapes(self) -> None:
        self.assertEqual(self.errors("nope", {"$ref": "#/components/schemas/Id"})[0][0], "")
        self.assertEqual(self.errors("x", {"$ref": "#/paths/~1x"}), [("", "must be integer")])

    def test_a_trailing_dollar_means_end_of_string(self) -> None:
        self.assertEqual(self.errors("ord_abc", {"$ref": "#/components/schemas/Id"}), [])
        self.assertEqual(len(self.errors("ord_abc\n", {"$ref": "#/components/schemas/Id"})), 1)
        email = {"type": "string", "format": "email"}
        self.assertEqual(len(self.errors("ada@example.com\n", email)), 1)

    def test_formats(self) -> None:
        schema = {"type": "string", "format": "email"}
        self.assertEqual(self.errors("not-an-email", schema), [("", "must be a valid email")])


class ContractFirstApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = after.Store()
        self.app = after.build_app(SPEC, self.store)

    def create(self, body: Any = NEW_ORDER, content_type: str = JSON) -> Response:
        return call(self.app, "POST", "/orders", body, content_type)

    def test_valid_request_is_created_with_a_location_and_matches_the_schema(self) -> None:
        response = self.create()
        self.assertEqual(response.status, 201)
        self.assertEqual(response.headers["Location"], f"/orders/{response.body['order_id']}")
        self.assertEqual(response.body["total_cents"], 2500)
        self.assertEqual(VALIDATOR.errors(response.body, ORDER_SCHEMA), [])

    def test_invalid_body_is_422_with_a_pointer_per_problem(self) -> None:
        bad_line = {"sku": "MUG-01", "quantity": 0, "unit_price_cents": 1250, "colour": "red"}
        response = self.create({"customer_email": "ada@example.com", "lines": [bad_line]})
        self.assertEqual((response.status, response.media_type), (422, PROBLEM))
        pointers = [error["pointer"] for error in response.body["errors"]]
        self.assertEqual(pointers, ["/lines/0/quantity", "/lines/0/colour"])
        self.assertEqual(VALIDATOR.errors(response.body, PROBLEM_SCHEMA), [])

    def test_a_trailing_newline_does_not_sneak_past_a_pattern(self) -> None:
        line = {"sku": "MUG-01\n", "quantity": 1, "unit_price_cents": 1}
        response = self.create({"customer_email": "ada@example.com", "lines": [line]})
        self.assertEqual(response.status, 422)
        self.assertEqual(response.body["errors"][0]["pointer"], "/lines/0/sku")

    def test_media_types_are_matched_case_insensitively_and_others_are_415(self) -> None:
        self.assertEqual(self.create(content_type="Application/JSON; charset=utf-8").status, 201)
        self.assertEqual(self.create("sku=MUG-01", content_type="text/plain").status, 415)

    def test_malformed_json_and_bad_utf8_are_400(self) -> None:
        self.assertEqual(self.create("{not json").status, 400)
        self.assertEqual(self.create(b'{"a": "\xff"}').status, 400)

    def test_unknown_order_is_a_404_problem(self) -> None:
        response = call(self.app, "GET", "/orders/ord_000000")
        self.assertEqual((response.status, response.media_type), (404, PROBLEM))
        self.assertEqual(response.body["title"], "Not Found")

    def test_malformed_id_is_rejected_by_the_path_schema(self) -> None:
        response = call(self.app, "GET", "/orders/999")
        self.assertEqual(response.status, 400)
        self.assertEqual(response.body["errors"][0]["pointer"], "/path/order_id")

    def test_query_parameters_are_defaulted_coerced_and_validated(self) -> None:
        self.assertEqual(call(self.app, "GET", "/orders").body, {"items": [], "next_cursor": None})
        for query in ("limit=abc", "limit=0", "status=bogus", "limti=5", "limit=1&limit=100"):
            self.assertEqual(call(self.app, "GET", f"/orders?{query}").status, 400, query)

    def test_cursors_the_server_did_not_issue_are_400_not_500(self) -> None:
        for cursor in ("evil", "²", "9" * 5000, "-1"):
            response = call(self.app, "GET", f"/orders?cursor={cursor}")
            self.assertEqual(response.status, 400, cursor)
            self.assertEqual(response.body["errors"][0]["pointer"], "/query/cursor")

    def test_pagination_follows_the_cursor_to_the_end(self) -> None:
        ids = [self.create().body["order_id"] for _ in range(3)]
        first = call(self.app, "GET", "/orders?limit=2").body
        self.assertEqual([o["order_id"] for o in first["items"]], [ids[2], ids[1]])
        last = call(self.app, "GET", f"/orders?limit=2&cursor={first['next_cursor']}").body
        self.assertEqual([o["order_id"] for o in last["items"]], [ids[0]])
        self.assertIsNone(last["next_cursor"])

    def test_methods_outside_the_contract_are_405_with_allow(self) -> None:
        response = call(self.app, "DELETE", "/orders")
        self.assertEqual((response.status, response.headers["Allow"]), (405, "GET, POST"))
        self.assertEqual(call(self.app, "POST", "/docs").status, 405)
        self.assertEqual(call(self.app, "HEAD", "/orders").status, 200)  # HEAD rides on GET

    def test_path_outside_the_contract_is_404(self) -> None:
        self.assertEqual(call(self.app, "GET", "/customers").status, 404)
        self.assertEqual(call(self.app, "GET", "/ordersX").status, 404)

    def test_cancelling_a_shipped_order_is_409(self) -> None:
        shipped = self.create().body["order_id"]
        self.store.orders[shipped]["status"] = "shipped"
        self.assertEqual(call(self.app, "POST", f"/orders/{shipped}/cancel").status, 409)
        pending = self.create().body["order_id"]
        response = call(self.app, "POST", f"/orders/{pending}/cancel")
        self.assertEqual((response.status, response.body["status"]), (200, "cancelled"))

    def test_the_contract_and_docs_are_served(self) -> None:
        self.assertEqual(call(self.app, "GET", "/openapi.json").body, SPEC)
        self.assertEqual(call(self.app, "GET", "/docs").media_type, HTML)

    def test_an_unexpected_exception_is_a_500_problem_without_internals(self) -> None:
        @self.app.operation("getOrder")
        def explode(params: dict[str, Any], body: Any) -> Response:
            raise RuntimeError("database password is hunter2")

        with self.assertLogs(App.__module__, level="ERROR"):
            response = call(self.app, "GET", "/orders/ord_7f3k2a")
        self.assertEqual((response.status, response.media_type), (500, PROBLEM))
        self.assertNotIn("hunter2", json.dumps(response.body))
        self.assertEqual(VALIDATOR.errors(response.body, PROBLEM_SCHEMA), [])

    def test_any_status_gets_a_title(self) -> None:
        self.assertEqual(after.Problem(403, "no").response().body["title"], "Forbidden")
        self.assertEqual(after.Problem(422, "no").response().body["title"], "Unprocessable Content")


class ContractDrivenToolingTests(unittest.TestCase):
    """What you get from the document before, and independently of, the implementation."""

    def test_mock_mode_serves_the_examples_before_any_handler_exists(self) -> None:
        mock = App(SPEC, mock=True)
        self.assertEqual(call(mock, "GET", "/orders/ord_7f3k2a").body["order_id"], "ord_7f3k2a")
        created = call(mock, "POST", "/orders", NEW_ORDER)
        self.assertEqual((created.status, created.headers["Location"]), (201, "/orders/ord_7f3k2a"))
        self.assertEqual(call(mock, "POST", "/orders", {"lines": []}).status, 422)

    def test_an_unimplemented_operation_is_501_not_404(self) -> None:
        self.assertEqual(call(App(SPEC), "GET", "/orders").status, 501)

    def drifted(self, handler: Any) -> Response:
        app = after.build_app(SPEC)
        app.operation("getOrder")(handler)
        return call(app, "GET", "/orders/ord_7f3k2a")

    def test_a_body_that_drifts_from_the_contract_is_caught(self) -> None:
        response = self.drifted(lambda params, body: Response(200, {"total": "25.00"}))
        self.assertEqual(response.status, 500)
        self.assertIn("/total_cents", {e["pointer"] for e in response.body["errors"]})

    def test_a_status_the_contract_does_not_list_is_caught(self) -> None:
        self.assertEqual(self.drifted(lambda params, body: Response(418, {})).status, 500)

    def test_a_raised_problem_the_contract_does_not_list_is_caught(self) -> None:
        def conflict(params: dict[str, Any], body: Any) -> Response:
            raise after.Problem(409, "getOrder does not declare 409")

        self.assertEqual(self.drifted(conflict).status, 500)

    def test_an_undeclared_media_type_is_caught(self) -> None:
        self.assertEqual(self.drifted(lambda params, body: Response(404, {"oops": 1})).status, 500)

    def test_a_missing_declared_header_is_caught(self) -> None:
        app = after.build_app(SPEC)

        @app.operation("createOrder")
        def no_location(params: dict[str, Any], body: Any) -> Response:
            created = call(after.build_app(SPEC), "POST", "/orders", NEW_ORDER)
            return Response(201, created.body)  # same body, Location forgotten

        response = call(app, "POST", "/orders", NEW_ORDER)
        self.assertEqual(response.status, 500)
        self.assertIn("Location", response.body["detail"])

    def test_response_checks_can_be_switched_off_for_production(self) -> None:
        app = after.build_app(SPEC, check_responses=False)
        app.operation("getOrder")(lambda params, body: Response(200, {"total": 25.0}))
        self.assertEqual(call(app, "GET", "/orders/ord_7f3k2a").status, 200)


def over_http(
    port: int,
    method: str,
    path: str,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    """One request on a fresh connection, with no proxy and a timeout."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


class OverHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = serve.make_server(after.build_app(SPEC), 0)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.port = cls.server.server_port

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_the_same_app_runs_on_a_real_socket(self) -> None:
        json_headers = {"Content-Type": JSON}
        status, headers, body = over_http(
            self.port, "POST", "/orders", json.dumps(NEW_ORDER).encode(), json_headers
        )
        self.assertEqual((status, json.loads(body)["total_cents"]), (201, 2500))
        self.assertTrue(headers["Location"].startswith("/orders/ord_"))
        status, _headers, body = over_http(self.port, "GET", "/openapi.json")
        self.assertEqual((status, json.loads(body)["info"]), (200, SPEC["info"]))
        status, headers, _body = over_http(self.port, "GET", "/docs")
        self.assertEqual((status, headers["Content-Type"]), (200, HTML))
        status, headers, _body = over_http(self.port, "GET", "/orders/ord_000000")
        self.assertEqual((status, headers["Content-Type"]), (404, PROBLEM))

    def test_bad_framing_is_a_problem_not_a_dropped_connection(self) -> None:
        for declared in ("abc", "-1", "99999999999999"):
            headers = {"Content-Type": JSON, "Content-Length": declared}
            status, sent, body = over_http(self.port, "POST", "/orders", None, headers)
            self.assertIn(status, (400, 413), declared)
            self.assertEqual(sent["Content-Type"], PROBLEM)
            self.assertEqual(json.loads(body)["status"], status)

    def test_head_and_options_are_answered_from_the_contract(self) -> None:
        status, headers, body = over_http(self.port, "HEAD", "/openapi.json")
        self.assertEqual((status, body), (200, b""))
        self.assertGreater(int(headers["Content-Length"]), 100)
        status, headers, _body = over_http(self.port, "OPTIONS", "/orders")
        self.assertEqual((status, headers["Allow"]), (405, "GET, POST"))


class SmokeTests(unittest.TestCase):
    """Both demos run end to end."""

    def test_before_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            before.main()

    def test_after_demo_runs(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            after.main()
