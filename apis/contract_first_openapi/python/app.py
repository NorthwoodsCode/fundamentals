"""The contract-driven pipeline. Everything the server knows about URLs, parameters, bodies,
responses and errors is read from the OpenAPI document. Nothing in this file knows what an order is.

In a workplace this module is the framework: connexion, openapi-backend and friends do this job.
after.py is the part a team writes: handlers registered against the contract, and nothing else.
"""

import json
import logging
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from .docs import DOCS_HTML, METHODS
from .schema import Validator

log = logging.getLogger(__name__)

SPEC_PATH = Path(__file__).resolve().parent.parent / "openapi.json"
JSON = "application/json"
PROBLEM = "application/problem+json"
HTML = "text/html; charset=utf-8"
TITLES = {422: "Unprocessable Content"}  # RFC 9110 wording; Python 3.12 still says Entity
UTILITY_PATHS = ("/openapi.json", "/docs")


def load_spec() -> dict[str, Any]:
    return json.loads(SPEC_PATH.read_text())


# --- transport-agnostic request and response, so the app is testable without sockets -----


@dataclass(frozen=True)
class Request:
    method: str
    path: str  # with the query string, exactly as it arrived
    headers: dict[str, str] = field(default_factory=dict)  # lower-case names
    body: bytes = b""


@dataclass(frozen=True)
class Response:
    status: int
    body: Any = None
    headers: dict[str, str] = field(default_factory=dict)
    media_type: str = JSON


class Problem(Exception):
    """Any failure, anywhere. Rendered as RFC 9457 problem details: one error shape for the API."""

    def __init__(
        self, status: int, detail: str, errors: Sequence[tuple[str, str]] = (), **headers: str
    ) -> None:
        super().__init__(detail)
        self.status, self.detail, self.errors, self.headers = status, detail, list(errors), headers

    def response(self) -> Response:
        body: dict[str, Any] = {
            "type": "about:blank",
            "title": TITLES.get(self.status) or HTTPStatus(self.status).phrase,
            "status": self.status,
            "detail": self.detail,
        }
        if self.errors:
            body["errors"] = [{"pointer": p, "message": m} for p, m in self.errors]
        return Response(self.status, body, self.headers, PROBLEM)


# --- routing and coercion ------------------------------------------------------------------

Handler = Callable[[dict[str, Any], Any], Response]  # (parameters, parsed body) -> Response


@dataclass(frozen=True)
class Route:
    template: str
    pattern: re.Pattern[str]
    path_item: dict[str, Any]


def route_for(template: str, path_item: dict[str, Any]) -> Route:
    """/orders/{order_id} becomes a regex with the literal parts escaped and both ends anchored."""
    parts = re.split(r"\{(\w+)\}", template)  # literal, name, literal, name, ..., literal
    regex = "".join(
        re.escape(part) if index % 2 == 0 else f"(?P<{part}>[^/]+)"
        for index, part in enumerate(parts)
    )
    return Route(template, re.compile(rf"\A{regex}\Z"), path_item)


def coerce(raw: str, type_name: str) -> Any:
    """Query strings and path segments are text. The schema says what they mean."""
    if type_name == "integer":
        if not re.fullmatch(r"-?[0-9]+", raw):
            raise ValueError(raw)
        return int(raw)
    if type_name == "number":
        if not re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", raw):
            raise ValueError(raw)
        return float(raw)
    if type_name == "boolean":
        if raw not in ("true", "false"):
            raise ValueError(raw)
        return raw == "true"
    return raw


# --- the app -------------------------------------------------------------------------------


class App:
    def __init__(
        self, spec: dict[str, Any], *, mock: bool = False, check_responses: bool = True
    ) -> None:
        self.spec = spec
        self.validator = Validator(spec)
        self.mock = mock  # answer from the contract's examples; no handlers needed
        self.check_responses = check_responses  # hold handlers to the contract as well
        self.log_requests = False
        self.handlers: dict[str, Handler] = {}
        self.routes = [route_for(template, item) for template, item in spec["paths"].items()]
        self._check_support()

    def operation(self, operation_id: str) -> Callable[[Handler], Handler]:
        """Register the implementation of one operationId from the contract."""

        def register(handler: Handler) -> Handler:
            self.handlers[operation_id] = handler
            return handler

        return register

    def handle(self, request: Request) -> Response:
        """Every failure becomes a Problem: no traceback and no dropped connection, ever."""
        try:
            return self._dispatch(request)
        except Problem as problem:
            return problem.response()
        except Exception:
            log.exception("unhandled error on %s %s", request.method, request.path)
            return Problem(500, "internal error").response()

    def _dispatch(self, request: Request) -> Response:
        url = urlsplit(request.path)
        method = request.method.lower()
        lookup = "get" if method == "head" else method  # HEAD is GET without the body
        if url.path in UTILITY_PATHS:
            if lookup != "get":
                detail = f"{request.method} is not allowed on {url.path}"
                raise Problem(405, detail, Allow="GET, HEAD")
            if url.path == "/openapi.json":
                return Response(200, self.spec)
            return Response(200, DOCS_HTML, media_type=HTML)
        route, match = self._route(url.path)
        operation = route.path_item.get(lookup) if lookup in METHODS else None
        if operation is None:
            allow = ", ".join(m.upper() for m in METHODS if m in route.path_item)
            detail = f"{request.method} is not in the contract for {route.template}"
            raise Problem(405, detail, Allow=allow)
        parameters = self._parameters(route, operation, match.groupdict(), url.query)
        body = self._body(operation, request)
        if self.mock:
            return self._example(operation)
        handler = self.handlers.get(operation["operationId"])
        if handler is None:
            raise Problem(501, f"{operation['operationId']} is in the contract but not implemented")
        try:
            response = handler(parameters, body)
        except Problem as problem:
            response = problem.response()  # errors a handler raises are held to the contract too
        if self.check_responses:
            self._check(operation, response)
        return response

    def _route(self, path: str) -> tuple[Route, re.Match[str]]:
        for route in self.routes:
            if match := route.pattern.match(path):
                return route, match
        raise Problem(404, f"{path} is not in the contract")

    def _declared(
        self, path_item: dict[str, Any], operation: dict[str, Any]
    ) -> list[dict[str, Any]]:
        raw = [*path_item.get("parameters", []), *operation.get("parameters", [])]
        return [self.validator.resolve(entry) for entry in raw]

    def _check_support(self) -> None:
        """Fail at startup, not on the first request, for what this small server does not do."""
        for route in self.routes:
            for method in METHODS:
                for param in self._declared(route.path_item, route.path_item.get(method, {})):
                    if param["in"] not in ("path", "query"):
                        raise ValueError(f"{param['in']} parameters are not supported here")

    def _parameters(
        self, route: Route, operation: dict[str, Any], path_values: dict[str, str], query: str
    ) -> dict[str, Any]:
        """Required, defaulted, coerced to the schema type and validated. Unknown names fail."""
        declared = self._declared(route.path_item, operation)
        known = {param["name"] for param in declared if param["in"] == "query"}
        query_values = self._query(query, known)
        found: dict[str, Any] = {}
        for param in declared:
            name, where = param["name"], param["in"]
            schema = self.validator.resolve(param["schema"])
            source = path_values if where == "path" else query_values
            pointer = f"/{where}/{name}"
            if name not in source:
                if param.get("required"):
                    raise Problem(400, "missing parameter", [(pointer, "is required")])
                if "default" in schema:
                    found[name] = schema["default"]
                continue
            type_name = schema.get("type", "string")
            try:
                value = coerce(source[name], type_name)
            except ValueError:
                wrong_type = [(pointer, f"must be {type_name}")]
                raise Problem(400, "invalid parameter", wrong_type) from None
            if errors := self.validator.errors(value, schema, pointer):
                raise Problem(400, "invalid parameter", errors)
            found[name] = value
        return found

    @staticmethod
    def _query(query: str, known: set[str]) -> dict[str, str]:
        """Unknown and repeated query parameters fail loudly, the way unknown body fields do."""
        values: dict[str, str] = {}
        problems: list[tuple[str, str]] = []
        for name, value in parse_qsl(query, keep_blank_values=True):
            if name not in known:
                problems.append((f"/query/{name}", "is not a parameter of this operation"))
            elif name in values:
                problems.append((f"/query/{name}", "is repeated"))
            else:
                values[name] = value
        if problems:
            raise Problem(400, "invalid parameter", problems)
        return values

    def _body(self, operation: dict[str, Any], request: Request) -> Any:
        declared = operation.get("requestBody")
        if declared is None:
            return None
        declared = self.validator.resolve(declared)
        accepted = declared["content"]
        if not request.body and not declared.get("required"):
            return None
        content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if content_type not in accepted:
            raise Problem(415, f"send {' or '.join(accepted)}, not {content_type or 'nothing'}")
        if content_type != JSON and not content_type.endswith("+json"):
            raise Problem(415, f"this server only parses JSON bodies, not {content_type}")
        try:
            body = json.loads(request.body or b"null")
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            why = exc.msg if isinstance(exc, json.JSONDecodeError) else "not UTF-8"
            raise Problem(400, f"body is not valid JSON: {why}") from None
        if errors := self.validator.errors(body, accepted[content_type]["schema"]):
            raise Problem(422, "request body does not match the contract", errors)
        return body

    def _example(self, operation: dict[str, Any]) -> Response:
        """Mock mode: the first example of the lowest 2xx response, with the declared headers."""
        status = min(code for code in operation["responses"] if code.startswith("2"))
        declared = self.validator.resolve(operation["responses"][status])
        media_type, media = next(iter(declared.get("content", {}).items()), (JSON, {}))
        example = next(iter(media.get("examples", {}).values()), {}).get("value")
        headers = {n: str(h.get("example", "")) for n, h in declared.get("headers", {}).items()}
        return Response(int(status), example, headers, media_type)

    def _check(self, operation: dict[str, Any], response: Response) -> None:
        """Dev and test mode: a drifting handler fails here instead of at a consumer."""
        name = operation["operationId"]
        declared = operation["responses"].get(str(response.status))
        if declared is None:
            detail = f"{name} returned {response.status}, which the contract does not list"
            raise Problem(500, detail)
        declared = self.validator.resolve(declared)
        sent = {header.lower() for header in response.headers}
        missing = [h for h in declared.get("headers", {}) if h.lower() not in sent]
        if missing:
            raise Problem(500, f"{name} response is missing the {', '.join(missing)} header")
        content = declared.get("content", {})
        if not content:
            return
        if response.media_type not in content:
            detail = f"{name}: {response.media_type} is not declared for {response.status}"
            raise Problem(500, detail)
        if errors := self.validator.errors(response.body, content[response.media_type]["schema"]):
            raise Problem(500, f"{name} response violates the contract", errors)
