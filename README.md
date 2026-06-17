# Code Test Stub

A lightweight Python test stub project for HTTP integration testing.

It provides two tools in one local app:

- Caller simulator: build GET/POST requests like a small Postman, save profiles, switch profiles, and add optional signatures.
- Callee simulator: define mock routes and return custom JSON/text responses for incoming GET/POST requests.

The project uses only the Python standard library.

## Project Layout

```text
app.py              # shared startup, static files, and HTTP routing
caller.py           # caller simulator module: archives, outbound HTTP, signatures
mock_server.py      # callee simulator module: mock rules and /mock/* responses
signature_methods.py # pluggable signature methods and common signing helpers
stub_core.py        # shared storage, constants, JSON parsing, and responses
static/             # unified web UI
data/               # local archive and mock-rule storage
```

## Quick Start

```powershell
cd code-test-stub
python app.py
```

Then open:

```text
http://127.0.0.1:8765
```

Mock endpoints are served under:

```text
http://127.0.0.1:8765/mock/<your-path>
```

For example, create a mock rule for:

```text
GET /mock/users
```

Then request:

```text
http://127.0.0.1:8765/mock/users
```

## Signature Modes

The caller supports optional HMAC-SHA256 signatures.

Signature string:

```text
METHOD + "\n" + PATH_WITH_QUERY + "\n" + BODY
```

The result is attached to the configured signature header, defaulting to:

```text
X-Signature
```

## JSON Formatting

The web UI includes `Format JSON` buttons for request headers, request body, mock response
headers, and mock response body. Formatting requires strict JSON; mock templates that contain
raw placeholders such as `{{query}}` may need to be formatted before adding the placeholder.

## Mock Pipeline

Mock rules can call downstream interfaces before returning a response. Add calls in the
`Pipeline` area of a mock rule.

- Steps with a smaller `stage` run first.
- Steps with the same `stage` run in parallel.
- Later stages can use earlier responses in URL, headers, body, and signature JSON templates.
- Use the step `name` as a stable reference key.

Useful template variables:

```text
{{mock.method}}
{{mock.path}}
{{mock.query.id.0}}
{{mock.headers.X-Trace-Id}}
{{mock.body}}
{{mock.body_json.userId}}
{{steps.login.response.body.value.token}}
{{steps.createOrder.response.status}}
{{last.response.body.raw}}
{{results.0.response.status}}
```

Prefer `steps.<name>...` for parallel calls, because `results.<index>` follows completion order.

## Data Files

Runtime data is stored in:

```text
data/profiles.json
data/mock_rules.json
```

These files are created automatically on first run.
