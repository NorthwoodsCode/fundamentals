<!-- status: done -->
# Contract-first APIs with OpenAPI

> Write the OpenAPI document first and make it the only source of truth: the server routes, validates, documents and mocks itself from it, consumers build against its examples, and CI holds both sides to it.

## The problem

Most internal APIs start as code. Someone writes a handler, someone else writes a wiki page about it, and from that moment there are two descriptions of the API that nothing keeps in sync. Six months later:

- The wiki says `qty` and `price` in dollars. The handler wants `quantity` and `unit_price_cents`. A new teammate finds out by trial, one 400 at a time, and then by reading the source.
- A client typo is a 500, because the handler never checked the shape and blew up on a `KeyError`. The error body contains a Python repr.
- Three endpoints return three error shapes, so no client can write one error handler.
- A missing order is a 200 with `null` in it, because that is what `dict.get` returned.
- The list endpoint returns a bare array, so pagination cannot be added without breaking every consumer.
- The frontend team cannot start until the backend is deployed somewhere, because there is nothing to build against.

Every one of those is a decision that was made by accident, by whoever typed the handler, and recorded nowhere.

## Before

[python/before.py](python/before.py) is that API. `OrdersApi.handle` routes by hand, each method validates whatever its author thought of, and the documentation is the `WIKI_PAGE` string at the top, which was right once. The demo follows the wiki and shows what a new consumer goes through.

`CodeFirstApiTests` could only be written after reading the source. That is the point: the source is the contract, and every consumer has to read it.

## After

The contract is [openapi.json](openapi.json), an OpenAPI 3.1 document. It is the centerpiece, and everything else is derived from it:

| Piece | How it comes from the contract |
|---|---|
| Routing | `paths` and their templates become the route table. A method that is not in the document is a 405 with an `Allow` header. A path that is not is a 404. |
| Parameters | Each `parameters` entry says where it lives, whether it is required, its default and its schema. Query strings are coerced to the schema type and validated. `?limit=0` is a 400 with a pointer to `/query/limit`, and so is a parameter the contract does not know or one sent twice, so a typo in a name fails as loudly as one in a body. |
| Request bodies | `requestBody` names the accepted media types, whether a body is required, and the schema. A media type the contract does not accept is a 415, malformed JSON or bytes that are not UTF-8 a 400, and a body that does not match a 422 listing every problem with a JSON pointer. |
| Error shape | Every 4xx response references the `Problem` schema from RFC 9457, so there is one error shape and one `Content-Type` for errors, and a test enforces it. Anything unexpected inside a handler becomes a 500 Problem with nothing internal in it, never a traceback or a dropped connection. |
| Descriptions | `summary` and `description` on every operation, parameter and property. `/docs` renders them through Swagger UI and `render_docs` prints them in the terminal. There is no second document to drift. |
| Examples | Every request and response carries `examples`. A test proves each example validates against its schema. Mock mode serves them. |
| Mocks | `App(spec, mock=True)` answers every operation with its example response and still validates requests, so a frontend can build against the real contract on day one. |
| Contract tests | With `check_responses` on, every response a handler returns or raises is checked against the contract: the status must be listed, the media type must be declared for that status, declared headers such as `Location` must be present, and the body must match the schema. A violation is a 500 in test instead of a surprise for a consumer in production. |
| Drift detection | `test_every_operation_has_a_handler` fails when an operation is added to the document and not to the code. An operation without a handler is a 501, not a 404, because the contract says it exists. |

[python/app.py](python/app.py) is the contract-driven pipeline: routing, parameters, bodies, response checks and the error shape, all read from the document. It is the part a framework such as connexion would give you, and it knows nothing about orders. [python/after.py](python/after.py) is what a team writes: handlers registered against the contract by `operationId`, plus the walkthrough. [python/schema.py](python/schema.py) is a small JSON Schema validator covering the subset OpenAPI uses, so the example runs with nothing installed. [python/serve.py](python/serve.py) is transport only: the same app on a real socket, with `/docs` and `/openapi.json`. [python/docs.py](python/docs.py) renders the document, as Swagger UI at `/docs` and as text for the walkthrough.

```
                         openapi.json
                              |
      +-------------+---------+---------+---------------+-------------+
      |             |                   |               |             |
  route table   parameters         request body     response      examples
  404 / 405     coerce, default    415 / 400 / 422   validation    -> mock server
                validate (400)                       (contract     -> example tests
                                                      tests)       -> /docs
```

### How a team works with it

1. **Change the document first.** A new field, endpoint or status code is a pull request against `openapi.json`, reviewed by the consumers who will depend on it. Code comes after agreement, not before.
2. **Consumers start immediately.** They run the mock, or generate a client from the document, and build against the examples while the handlers are being written.
3. **CI checks both sides.** The examples validate against the schemas. Every operation has a handler. Handler responses match their declared schemas. A diff tool such as oasdiff can fail the build on a breaking change to the document unless the version is bumped; that last step is not in this repo, the first three are.
4. **Docs are a build artifact.** `/docs` is generated from the same file the server validates with. Nobody updates a wiki.

### The same thing in a real stack

The scripted pieces here map one to one onto tools a workplace would use. Contract-first frameworks such as connexion for Python or openapi-backend for Node route and validate from the document the way `App` does. Code-first frameworks such as FastAPI or ASP.NET generate the document from annotated handlers instead, which still gives one source of truth as long as the generated document is what consumers review. Prism serves mocks from the document, Spectral lints it, Schemathesis fuzzes the implementation against it, openapi-generator produces clients, and Swagger UI or Redoc render it. The discipline is the same with any of them: one document, everything else derived.

## When to use it

- Any API with more than one consumer, or a consumer on another team. The contract is where the negotiation happens, and the mock is how they stop waiting on you.
- Public and partner APIs, where a breaking change is a support incident. A diff of the document is a diff of the promise.
- Teams that generate clients or SDKs. Generation needs a document anyway, so make it the source rather than an afterthought.
- Anywhere you are tired of writing the same validation by hand and getting it slightly different in every handler.

## When not to use it

- A single service talking to itself, or a prototype you will throw away this week. The document costs more than it returns until there is a second consumer.
- Interfaces that are not resource shaped. Streaming, binary protocols and event feeds fit OpenAPI poorly. AsyncAPI, gRPC and protobuf schemas are the contract-first tools there.
- When the team will not review the document. A contract nobody reads is a wiki page with extra steps, and docs generated from an unreviewed document describe the wrong thing precisely.
- Internal admin endpoints that change daily. Put those behind a code-first framework that generates the document, and spend the review effort on the APIs that matter.

## Tradeoffs

- **Two things to change for every change.** The document and the code. Contract tests make drift loud, but the second edit is still there. Code-first generation removes it at the cost of the document being written by the implementer, in implementation order.
- **The document becomes a dependency.** Everything derives from it, so a bad schema breaks routing, validation and docs at once. Lint it, version it and review it like code, because it is code.
- **Validation at the edge is not domain logic.** The schema can say `quantity` is at least 1. It cannot say the item is in stock. Keep the second kind of rule in the handler, and give it the same error shape.
- **Response validation costs time.** Checking every response against its schema is right in test and useful in staging. Most teams turn it off or sample it in production, which is why `check_responses` is a switch.
- **The small validator is small.** It supports the subset this contract uses and nothing else. A real one handles `oneOf`, `allOf`, references across files and dozens of formats. Swap it for jsonschema or openapi-core before the contract outgrows it.
- **A schema catches shape, not meaning.** To JSON Schema, `25.0` is a valid integer and 2500 dollars looks exactly like 2500 cents. The drift demo returns a string total because that is what a schema can see. Dollars-versus-cents drift is caught by the examples and the handler tests, which is why the contract carries both.
- **Cursors are the server's problem.** The contract says `cursor` is a string. Only the server knows which strings it issued, so it checks, because consumers will send what they like. This demo's cursor is an offset, which repeats or skips an item when an order arrives between two pages; a production cursor encodes the last item seen.

## Run it

```bash
python3 -m apis.contract_first_openapi.python.before
python3 -m apis.contract_first_openapi.python.after
python3 -m apis.contract_first_openapi.python.serve 8000     # then open http://127.0.0.1:8000/docs
python3 -m unittest apis.contract_first_openapi.python.test_contract_first_openapi -v
```

With the server running:

```bash
curl -s localhost:8000/openapi.json | head
curl -s -X POST localhost:8000/orders -H 'content-type: application/json' \
  -d '{"customer_email":"ada@example.com","lines":[{"sku":"MUG-01","quantity":2,"unit_price_cents":1250}]}'
curl -s -X POST localhost:8000/orders -H 'content-type: application/json' \
  -d '{"customer_email":"ada@example.com","lines":[{"sku":"MUG-01","quantity":0}]}'
curl -s 'localhost:8000/orders?limit=0'
curl -s -i -X DELETE localhost:8000/orders
```

The `/docs` page loads Swagger UI from a CDN at a pinned version, so it needs internet access. Vendor the two files or add integrity hashes before that page leaves your machine. Everything else runs offline.

## Related

- [Learning How to Learn: API exercise](../../learning/learning_how_to_learn/README.md#contract-first-apis) traces an optional field from its contract through storage and retrieval.
- [4-agent AI coding workflow](../../workflows/four_agent_coding/) rests on the same idea: a written contract and acceptance criteria agreed before the build, with gates that hold the implementation to them.
- [Event-driven architecture](../../architecture/event_driven/) carries the same lesson for events: a published schema is a public API and is versioned like one.
- Error handling and problem details (planned, `apis/error_responses/`) will go deeper on RFC 9457 and on designing errors across an API.
- Versioning and compatible evolution (planned, `apis/versioning/`) will cover which document changes are safe and how to catch the ones that are not.
