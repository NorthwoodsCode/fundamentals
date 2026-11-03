"""Documentation is a projection of the contract, never a separate artifact.

Swagger UI reads /openapi.json in the browser; render_docs prints the same document in the
terminal. Neither can drift from the API, because both are generated from the file it runs on.
"""

from typing import Any

from .schema import Validator

METHODS = ("get", "post", "put", "patch", "delete")


def render_docs(spec: dict[str, Any]) -> str:
    """A terminal rendering of the contract. /docs serves the same document through Swagger UI."""
    resolve = Validator(spec).resolve
    info = spec["info"]
    out = [f"{info['title']} {info['version']}: {info['summary']}", ""]
    for template, item in spec["paths"].items():
        for method in METHODS:
            if method not in item:
                continue
            op = item[method]
            out.append(f"{method.upper():6} {template:26} {op['summary']}")
            for raw in [*item.get("parameters", []), *op.get("parameters", [])]:
                param = resolve(raw)
                out.append(f"       {param['in']:5} {param['name']:10} {param['description']}")
            if "requestBody" in op:
                content = resolve(op["requestBody"])["content"]
                schema = next(iter(content.values()))["schema"]
                out.append(f"       body  {schema.get('$ref', 'inline').split('/')[-1]}")
            out.append(f"       responses: {', '.join(op['responses'])}")
    return "\n".join(out)


# Pinned to one version, but with no integrity hash: vendor the two files, or add
# integrity="sha384-..." and crossorigin="anonymous", before this page leaves loopback.
DOCS_HTML = """<!doctype html>
<html><head><meta charset="utf-8"><title>Shop Orders API</title>
<link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5.17.14/swagger-ui.css"></head>
<body><div id="swagger-ui"></div>
<script src="https://unpkg.com/swagger-ui-dist@5.17.14/swagger-ui-bundle.js"></script>
<script>SwaggerUIBundle({url: "/openapi.json", dom_id: "#swagger-ui"});</script>
</body></html>
"""
